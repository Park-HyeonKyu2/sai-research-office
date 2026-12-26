"""정답 자료로 수치 검사기의 코드 판정을 잰다. AI를 부르지 않는다.

주장 추출은 저장된 결과를 쓰고(바꾼 문장은 주장의 수도 같이 바꾼다) 지금의 검사 경로를 그대로 다시 돌린다.
따라서 '추출이 그 수를 제대로 읽었을 때 코드가 어떻게 판정하는가'만 잰다. 계정 자료는 다시 조회한다.

    .venv/Scripts/python.exe evaluation/gold/measure.py --name main
    .venv/Scripts/python.exe evaluation/gold/measure.py --name rules --code <다른 버전의 저장소 폴더>
    .venv/Scripts/python.exe evaluation/gold/measure.py --compare main rules
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import importlib
import json
import math
import os
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'data' / 'office' / 'gold'


def load_checker(code: Path):
    """검사기를 code 폴더의 것으로 불러온 뒤, 1단계 재현 도구를 그 위에 얹는다."""
    for name in ('OPENAI_API_KEY', 'ANTHROPIC_API_KEY', 'GOOGLE_API_KEY', 'GEMINI_API_KEY',
                 'DEEPSEEK_API_KEY', 'VLLM_API_KEY'):
        os.environ[name] = 'blocked-for-replay'
    sys.path[:0] = [str(code / 'src'), str(code / 'ai_world'), str(code)]
    for package in ('fin_research', 'sai_research_office'):
        module = importlib.import_module(package)
        if not Path(module.__file__).resolve().is_relative_to(code.resolve()):
            raise RuntimeError(f'{package}를 {code}에서 불러오지 못했습니다: {module.__file__}')
    sys.path += [str(Path(__file__).parent), str(ROOT / 'evaluation' / 'guard_repro')]
    return importlib.import_module('build'), importlib.import_module('reproduce')


def compact(text: str) -> str:
    return ''.join(text.split())


def token(value: str, unit: str) -> str:
    return value[:-len(unit)]


def mutated_claims(build, claims: list[dict], item: dict) -> list[dict]:
    """바꾼 단위에 속한 주장은 글과 수를 함께 바꾼다."""
    if item['kind'] != 'injected':
        return claims
    unit = item['claim']['unit']
    old, new = token(item['expected'], unit), token(item['wrong'], unit)
    result = []
    for claim in claims:
        if not any(claim['text'].strip() in e['before'] or e['before'] in claim['text'] for e in item['edits']):
            result.append(claim)
            continue
        changed = {**claim, 'text': build.replace_number(claim['text'], old, new)}
        if claim.get('value_text') == old and claim.get('unit') == unit:
            size = abs(item['claim']['value'])
            sign = item['claim']['value'] if claim['id'] == item['claim']['id'] else claim['value']
            changed.update(value_text=new, value=math.copysign(size, sign))
        result.append(changed)
    return result


def target_of(claims: list[dict], item: dict) -> dict | None:
    """이 사례가 가리키는 (바꾸기 전) 주장."""
    wanted = item['claim']
    value_text = token(item['expected'], wanted['unit']) if item['kind'] != 'looks_wrong' else wanted.get('value_text')
    same = [c for c in claims if c.get('value_text') == value_text and c['item'] == wanted['item']]
    return (next((c for c in same if c['id'] == wanted['id']), None)
            or next((c for c in same if compact(c['text']) in compact(item['sentence'])
                     or compact(item['sentence']) in compact(c['text'])), None))


def verdict_of(detail: dict, claim: dict) -> tuple[dict | None, dict | None]:
    """다시 검사한 결과에서 그 주장을 찾는다. 후처리가 지웠으면 (None, None)."""
    verdicts = {v['claim_id']: v for v in detail.get('verdicts') or []}
    found = [c for c in detail.get('claims') or []
             if c['item'] == claim['item'] and compact(c['text']) == compact(claim['text'])]
    if not found:
        return None, None
    best = min(found, key=lambda c: abs((c.get('value') or 0) - claim['value']))
    return best, verdicts.get(best['id'])


def row(item: dict, claim: dict | None, verdict: dict | None, note: str = '') -> dict:
    altered = claim is not None and verdict is not None and item['kind'] == 'injected' and not math.isclose(
        abs(claim.get('value') or 0), abs(item['claim']['value']), rel_tol=1e-9)
    return {'id': item['id'], 'split': item['split'], 'kind': item['kind'], 'mutation': item['mutation'],
            'label': 'dropped' if not verdict else 'altered' if altered else verdict['label'],
            'reason_code': (verdict or {}).get('reason_code'), 'explanation': (verdict or {}).get('explanation'),
            'note': note}


async def measure(code: Path, name: str, limit: int | None = None, only: str = '') -> None:
    build, reproduce = load_checker(code)
    cases = [json.loads(line) for line in (OUT / 'cases.jsonl').read_text(encoding='utf-8').splitlines()]
    cases = [c for c in cases if c['id'].startswith(only)][:limit]
    drafts = json.loads((OUT / 'drafts.json').read_text(encoding='utf-8'))
    states = {s['run_id']: s for s in build.load_states()}
    cache: dict[tuple, dict] = {}

    async def run_check(run_id: str, draft: str, claims: list[dict]) -> dict:
        key = (run_id, hashlib.sha256((draft + json.dumps(claims, ensure_ascii=False)).encode()).hexdigest())
        if key not in cache:
            state = states[run_id]
            run_key = reproduce.load_run(state).request.targets[0].key
            _, result, _ = await reproduce.replay(state, {'artifact': {run_key: draft}},
                                                  {run_key: {'claims': claims}})
            cache[key] = result.details[run_key]
        return cache[key]

    rows = []
    for number, item in enumerate(cases, start=1):
        try:
            state = states[item['run_id']]
            original = drafts[item['draft_id']]
            claims = next(d['claims'] for text, d in build.checks(state)
                          if hashlib.sha256(text.encode()).hexdigest()[:16] == item['draft_id'])
            before = target_of(claims, item)
            if before is None:
                rows.append(row(item, None, None, '원래 주장을 찾지 못함'))
                continue
            changed = mutated_claims(build, claims, item)
            wanted = changed[claims.index(before)]
            detail = await run_check(item['run_id'], build.draft_of(item, drafts) if item['edits'] else original,
                                     changed)
            rows.append(row(item, *verdict_of(detail, wanted)))
        except Exception as error:   # 한 건의 실패가 나머지를 멈추지 않게 하고 그대로 센다
            rows.append({**row(item, None, None), 'label': 'error',
                         'note': f'{type(error).__name__}: {str(error)[:200]}'})
        if number % 25 == 0 or number == len(cases):
            print(f'{number}/{len(cases)}', dict(Counter(r['label'] for r in rows)), flush=True)
    (OUT / f'result_{name}.jsonl').write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows),
                                              encoding='utf-8')


async def saved_blocks(code: Path, name: str) -> None:
    """규칙을 만들 때 안 본 회사의 저장된 보고서를 그대로 다시 검사해, 지금 차단하는 주장을 모은다.

    정답은 붙이지 않는다. 두 버전이 다르게 막는 것이 있는지, 사람이 볼 것이 무엇인지 보는 용도다.
    """
    build, reproduce = load_checker(code)
    replayed = json.loads((ROOT / 'data' / 'office' / 'step1' / 'replay.json').read_text(encoding='utf-8'))
    dev = {c['company'] for c in replayed['checks']}
    seen, rows, count = set(), [], Counter()
    for state in build.load_states():
        company = state['request']['targets'][0]['company']
        if company in dev or state['request'].get('mode') != 'live':
            continue
        for draft, detail in build.checks(state):
            claims = [c for c in detail.get('claims') or [] if c.get('value') is not None]
            key = (company, hashlib.sha256((draft + json.dumps(claims, ensure_ascii=False)).encode()).hexdigest())
            if not claims or key in seen:
                continue
            seen.add(key)
            try:
                run_key = reproduce.load_run(state).request.targets[0].key
                _, result, _ = await reproduce.replay(state, {'artifact': {run_key: draft}},
                                                      {run_key: {'claims': claims}})
                checked = result.details[run_key]
            except Exception as error:
                count[f'실패 {type(error).__name__}'] += 1
                continue
            count['보고서'] += 1
            count.update(v['label'] for v in checked.get('verdicts') or [])
            by_id = {c['id']: c for c in checked.get('claims') or []}
            rows += [{'company': company, 'sentence': by_id[v['claim_id']]['text'],
                      'item': by_id[v['claim_id']]['item'], 'value': by_id[v['claim_id']].get('value'),
                      'explanation': v.get('explanation')}
                     for v in checked.get('verdicts') or [] if v['label'] == 'mismatch']
    unique = {(r['company'], compact(r['sentence']), r['item'], r['value']): r for r in rows}
    (OUT / f'blocks_{name}.jsonl').write_text(
        ''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in unique.values()), encoding='utf-8')
    print(dict(count), '중복 뺀 차단', len(unique), dict(Counter(r['company'] for r in unique.values())))


def read(name: str) -> dict[str, dict]:
    lines = (OUT / f'result_{name}.jsonl').read_text(encoding='utf-8').splitlines()
    return {r['id']: r for r in map(json.loads, lines)}


def compare(names: list[str]) -> None:
    """차단은 mismatch뿐이다. 경고(unverifiable·not_found)는 보고서를 멈추지 않는다."""
    results = {name: read(name) for name in names}
    groups = [('clean', None), ('looks_wrong', None)] + [('injected', m) for m in (
        'typo', 'scale', 'other_value', 'other_item', 'combined', 'near_typo', 'near_scale', 'near_source')]

    def bucket(label: str) -> str:
        return {'mismatch': '차단', 'match': '일치', 'unverifiable': '경고', 'not_found': '경고'}.get(label, '못 잼')

    for split in ('dev', 'holdout'):
        print(f'\n[{split}]')
        for kind, mutation in groups:
            ids = [i for i, r in results[names[0]].items()
                   if r['split'] == split and r['kind'] == kind and r['mutation'] == mutation]
            if not ids:
                continue
            line = f"{mutation or kind:12} {len(ids):4}건"
            for name in names:
                count = Counter(bucket(results[name][i]['label']) for i in ids)
                line += f"  | {name}: " + ' '.join(f'{k} {count[k]}' for k in ('차단', '경고', '일치', '못 잼'))
            print(line)
        injected = [i for i, r in results[names[0]].items() if r['split'] == split and r['kind'] == 'injected']
        for name in names:
            measured = [i for i in injected if bucket(results[name][i]['label']) != '못 잼']
            caught = sum(results[name][i]['label'] == 'mismatch' for i in measured)
            print(f'  {name}: 틀린 값 차단 {caught}/{len(measured)}')


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--name')
    parser.add_argument('--code', type=Path, default=ROOT, help='검사기를 가져올 저장소 폴더')
    parser.add_argument('--limit', type=int)
    parser.add_argument('--only', default='', help='이 말로 시작하는 사례만')
    parser.add_argument('--compare', nargs='+')
    parser.add_argument('--saved', action='store_true', help='안 본 회사의 저장 보고서에서 차단만 모은다')
    args = parser.parse_args()
    if args.compare:
        compare(args.compare)
    elif args.saved:
        asyncio.run(saved_blocks(args.code, args.name))
    else:
        asyncio.run(measure(args.code, args.name, args.limit, args.only))


if __name__ == '__main__':
    main()
