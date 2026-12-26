"""run.py 결과를 채점한다. 모델을 부르지 않는다.

자동 지표를 출력하고, 사람이 '맞게 고쳤는지' 표시할 grade.csv를 만든다. 표를 채우고 다시 실행하면
사람 판정을 넣은 성공률을 함께 보여준다. 라벨 표(data/office/step1/still_blocking.csv)를 채워 두면
검사기 오탐인 지적을 '고친' 비율도 센다.

    .venv/Scripts/python.exe evaluation/repair_compare/score.py [--name main]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))

from agent_guard import Document  # noqa: E402
from agent_guard.numbers import numbers, one, same  # noqa: E402
from sai_research_office.guard_adapter import PROTECTED_TITLES  # noqa: E402
from sai_research_office.report_parts import heading, sections  # noqa: E402

OUT = ROOT / 'data' / 'office' / 'step3'
LABELS = ROOT / 'data' / 'office' / 'step1' / 'still_blocking.csv'
GOOD, BAD = '맞음', '틀림'


def plain(text: str) -> str:
    return ' '.join(text.split())


def same_value(a: str | None, b: str | None) -> bool:
    x, y = (one(a) if a else None), (one(b) if b else None)
    return bool(x and y and same(x, y, signed=False))


def score(baseline: dict, record: dict) -> dict:
    """한 보고서·한 방식·한 번의 자동 지표."""
    original, output = baseline['draft'], record['output']
    targets, after = baseline['targets'], record['check']['findings']
    before_quotes = {plain(f['quote']) for f in baseline['check']['findings']}
    flagged = {plain(t['quote']) for t in targets}
    document = Document.parse(original)
    touched = set(baseline['in_scope'])   # 지적된 곳과 같은 값이 있는 곳. 바뀌는 것이 정상이다
    kept_units = {u.text for u in Document.parse(output).units}

    remaining = [t for t in targets
                 if any(same_value(f['wrong'], t['wrong']) for f in after)
                 or plain(t['quote']) in plain(output)]
    new = [f for f in after
           if plain(f['quote']) not in before_quotes | flagged and plain(f['quote']) not in plain(original)
           and not any(same_value(f['wrong'], t['wrong']) for t in targets)]
    others = [u for u in document.units if u.id not in touched]
    new_blocking = set(record['check']['other_blocking']) - set(baseline['check']['other_blocking'])
    return {'targets': len(targets), 'resolved': len(targets) - len(remaining), 'new': len(new),
            # 보존율의 대상은 고칠 범위 밖의 문장·표 행이다.
            'passed': not remaining and not new and not new_blocking,
            'preserved': sum(u.text in kept_units for u in others) / len(others) if others else 1.0}


def _count(found: list, wanted) -> int:
    return sum(same(n, wanted, signed=False) for n in found)


def body(text: str) -> str:
    """담당 AI가 쓰는 절만. 코드가 만드는 절(표, 이전 지적을 옮겨 적는 검토 메모)은 채점하지 않는다."""
    return ''.join(part for part in sections(text) if heading(part) not in PROTECTED_TITLES)


def score_gold(baseline: dict, record: dict) -> dict:
    """틀리게 바꾸기 전 원문이 정답이다. 검사기도 사람 판정도 쓰지 않는다."""
    gold = baseline['gold']
    reference, output = body(gold['original']), body(record['output'])
    original = Document.parse(reference)
    units = {u.text for u in Document.parse(output).units}
    truth, wrong = one(gold['expected']), one(gold['wrong'])
    before, after = numbers(reference), numbers(output)
    fixed = _count(after, truth) > 0 and _count(after, wrong) <= _count(before, wrong)
    # 원문에 없던 수(남은 틀린 값은 해결 실패로 이미 센다)와 원문에서 사라진 수
    added = sum(not _count(before, n) and not same(n, wrong, signed=False) for n in after)
    lost = sum(not _count(after, n) and not same(n, truth, signed=False) for n in before)
    edited = {e['before'] for e in gold['edits']}
    others = [u for u in original.units if u.text not in edited]
    return {'fixed': fixed, 'added': added, 'lost': lost, 'exact': sum(t in units for t in edited) / len(edited),
            # 문장을 합치거나 지워 맞는 값이 덜 쓰였는지
            'fewer': _count(after, truth) < _count(before, truth),
            'preserved': sum(u.text in units for u in others) / len(others) if others else 1.0,
            'success': fixed and not added and not lost}


def answers(output: str, target: dict) -> str:
    """사람이 볼 '고친 뒤' 글: 확인된 값이 들어간 단위. 없으면 그렇게 적는다."""
    expected = one(target['expected']) if target['expected'] else None
    units = [u.text for u in Document.parse(output).units
             if expected and any(same(n, expected, signed=False) for n in numbers(u.text))]
    return ' || '.join(units[:4]) or '(확인된 값이 들어간 문장 없음)'


def grade_key(run_id: str, quote: str, after: str) -> str:
    return hashlib.sha256(f'{run_id}|{quote}|{after}'.encode('utf-8')).hexdigest()[:10]


def read_csv(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    with path.open(encoding='utf-8-sig', newline='') as handle:
        return list(csv.DictReader(handle))


def rate(part: float, whole: float) -> str:
    return f'{part / whole:.0%} ({part:g}/{whole:g})' if whole else '-'


def report_gold(out: Path) -> None:
    totals: dict[str, defaultdict] = defaultdict(lambda: defaultdict(float))
    for folder in sorted(p for p in out.iterdir() if (p / 'baseline.json').is_file()):
        baseline = json.loads((folder / 'baseline.json').read_text(encoding='utf-8'))
        for path in sorted(folder.glob('[A-D]_*.json')):
            record = json.loads(path.read_text(encoding='utf-8'))
            total = totals[record['method']]
            if record.get('error'):
                total['errors'] += 1
                continue
            result = score_gold(baseline, record)
            total['runs'] += 1
            for name in ('fixed', 'exact', 'preserved', 'success', 'fewer'):
                total[name] += result[name]
            total['added_runs'] += result['added'] > 0
            total['lost_runs'] += result['lost'] > 0
            total['tokens'] += sum(record['repair_usage'].get(k, 0) for k in ('input_tokens', 'output_tokens'))
            total['seconds'] += record['seconds']
            total['needs_human'] += bool(record.get('needs_human'))
            total['held'] += record.get('decision') == 'hold' and not record.get('needs_human')
            total['retried'] += record.get('attempts', 1) > 1
            applied = record.get('decision') != 'hold'
            total['applied_fixed'] += applied and result['fixed']
    for method in sorted(totals):
        t = totals[method]
        runs = t['runs']
        print(f'[{method}] 실행 {runs:g}, 실패 {t["errors"]:g}')
        if not runs:
            continue
        print(f"  넣은 오류 해결률 {rate(t['fixed'], runs)}")
        print(f"  고치고 원문에 없던 수·사라진 수가 모두 없는 비율 {rate(t['success'], runs)}")
        print(f"  새 수가 생긴 비율 {rate(t['added_runs'], runs)}, 있던 수가 사라진 비율 {rate(t['lost_runs'], runs)}")
        print(f"  고친 문장이 원문 그대로 돌아온 비율 {t['exact'] / runs:.1%}")
        print(f"  맞는 값이 원문보다 덜 쓰인 비율 {rate(t['fewer'], runs)}")
        print(f"  그 밖의 문장 보존율(평균) {t['preserved'] / runs:.1%}")
        print(f"  보고서당 수정 토큰 {t['tokens'] / runs:,.0f}, {t['seconds'] / runs:.0f}초")
        if method == 'D':
            print(f"  사람 확인 없이 적용해 해결 {rate(t['applied_fixed'], runs)}")
            print(f"  재시도 {rate(t['retried'], runs)}, 사람 확인 필요 {rate(t['needs_human'], runs)}, "
                  f"원문 유지(보류) {rate(t['held'], runs)}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--name', default='main')
    args = parser.parse_args()
    out = OUT / args.name
    grades = {row['번호']: row for row in read_csv(out / 'grade.csv')}
    false_positive = {plain(row['주장 문장']) for row in read_csv(LABELS) if '오탐' in row.get('판정(진짜 오류/검사기 오탐/판단 불가)', '')}

    if any(json.loads((p / 'baseline.json').read_text(encoding='utf-8')).get('gold')
           for p in out.iterdir() if (p / 'baseline.json').is_file()):
        report_gold(out)
        return

    totals: dict[str, defaultdict] = defaultdict(lambda: defaultdict(float))
    rows: dict[str, dict] = {}
    for folder in sorted(p for p in out.iterdir() if p.is_dir()):
        baseline = json.loads((folder / 'baseline.json').read_text(encoding='utf-8'))
        for path in sorted(folder.glob('[A-D]_*.json')):
            record = json.loads(path.read_text(encoding='utf-8'))
            total = totals[record['method']]
            if record.get('error'):
                total['errors'] += 1
                continue
            result = score(baseline, record)
            total['runs'] += 1
            for name in ('targets', 'resolved', 'passed', 'preserved'):
                total[name] += result[name]
            total['new_runs'] += result['new'] > 0
            for kind in ('repair_usage', 'check_usage'):
                for name, value in record[kind].items():
                    total[f'{kind}.{name}'] += value
            total['seconds'] += record['seconds']
            total['needs_human'] += bool(record.get('needs_human'))
            total['held'] += record.get('decision') == 'hold' and not record.get('needs_human')
            total['retried'] += record.get('attempts', 1) > 1

            graded = []
            for target in baseline['targets']:
                after = answers(record['output'], target)
                key = grade_key(baseline['run_id'], target['quote'], after)
                if plain(target['quote']) in false_positive:
                    total['false_targets'] += 1
                    total['false_changed'] += plain(target['quote']) not in plain(record['output'])
                    continue
                graded.append(grades.get(key, {}).get(f'판정({GOOD}/{BAD})', '').strip())
                if record['rep'] == 1:
                    rows[key] = {'번호': key, '회사': baseline['company'], '고치기 전': target['quote'],
                                 '확인된 값': target['expected'], '고친 뒤': after,
                                 f'판정({GOOD}/{BAD})': grades.get(key, {}).get(f'판정({GOOD}/{BAD})', ''),
                                 '메모': grades.get(key, {}).get('메모', '')}
            if graded and all(g in (GOOD, BAD) for g in graded):
                total['graded'] += 1
                total['success'] += result['passed'] and all(g == GOOD for g in graded)

    if rows:
        with (out / 'grade.csv').open('w', encoding='utf-8-sig', newline='') as handle:
            writer = csv.DictWriter(handle, fieldnames=list(next(iter(rows.values()))))
            writer.writeheader()
            writer.writerows(sorted(rows.values(), key=lambda r: (r['회사'], r['고치기 전'])))

    for method in sorted(totals):
        t = totals[method]
        runs = t['runs']
        print(f'[{method}] 실행 {runs:g}, 실패 {t["errors"]:g}')
        if not runs:
            continue
        print(f"  기존 오류 해결률 {rate(t['resolved'], t['targets'])}")
        print(f"  신규 오류 발생률 {rate(t['new_runs'], runs)}")
        print(f"  다시 검사 통과율 {rate(t['passed'], runs)}")
        print(f"  최종 작업 성공률(사람 판정 포함) {rate(t['success'], t['graded'])}")
        print(f"  지적 밖 문장 보존율(평균) {t['preserved'] / runs:.1%}")
        print(f"  검사기 오탐 지적을 바꾼 비율 {rate(t['false_changed'], t['false_targets'])}")
        print(f"  보고서당 수정 토큰 {(t['repair_usage.input_tokens'] + t['repair_usage.output_tokens']) / runs:,.0f}, "
              f"다시 검사 토큰 {(t['check_usage.input_tokens'] + t['check_usage.output_tokens']) / runs:,.0f}, "
              f"{t['seconds'] / runs:.0f}초")
        if method == 'D':
            print(f"  재시도 {rate(t['retried'], runs)}, 사람 확인 필요 {rate(t['needs_human'], runs)}, "
                  f"원문 유지(보류) {rate(t['held'], runs)}")
    print(f'사람 판정 표: {out / "grade.csv"} ({len(rows)}행)')


if __name__ == '__main__':
    main()
