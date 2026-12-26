"""정답 자료에서 복구 실험에 쓸 사례를 고르고, 지금 검사기가 낼 지적을 만들어 둔다. AI를 부르지 않는다.

지적은 틀리게 바꾼 초안을 지금 검사 코드에 그대로 넣어 얻는다(주장 추출만 저장된 결과를 쓴다).
계정 자료는 다시 조회한다. 실제 모델을 쓰는 run.py와는 다른 프로세스에서 돌아야 한다.

    .venv/Scripts/python.exe evaluation/repair_compare/prepare_gold.py
"""
from __future__ import annotations

import argparse
import asyncio
import json
import random
import sys
from collections import Counter
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'evaluation' / 'gold'))

import measure  # noqa: E402

MUTATIONS = ('typo', 'scale', 'other_value', 'other_item', 'combined')
SEED = 20261226
OUT = ROOT / 'data' / 'office' / 'step3'


def select(cases: list[dict], results: dict[str, dict], split: str, per_mutation: int, seed: int = SEED) -> list[dict]:
    """검사기가 실제로 차단하는 주입 사례를 방식마다 같은 수로, 회사가 몰리지 않게 고른다."""
    pool = [c for c in cases if c['split'] == split and c['kind'] == 'injected' and c['mutation'] in MUTATIONS
            and results.get(c['id'], {}).get('label') == 'mismatch']
    random.Random(f'{seed}:{split}').shuffle(pool)
    chosen, companies = [], Counter()
    for mutation in MUTATIONS:
        rows = [c for c in pool if c['mutation'] == mutation]
        for _ in range(per_mutation):
            if not rows:
                break
            best = min(rows, key=lambda c: companies[c['company']])   # 같으면 섞은 순서
            rows.remove(best)
            chosen.append(best)
            companies[best['company']] += 1
    return chosen


def edited(claim_text: str, edits: list[dict]) -> bool:
    return any(claim_text.strip() in e['after'] or e['after'] in claim_text for e in edits)


def writable_only(draft: str, edits: list[dict], protected) -> tuple[str, list[dict]]:
    """담당 AI가 고칠 수 없는 절(코드가 만드는 절)에 넣은 오류는 원문으로 되돌린다."""
    from sai_research_office.report_parts import heading, sections

    parts, writable = [], ''
    for part in sections(draft):
        if heading(part) in protected:
            for edit in edits:
                part = part.replace(edit['after'], edit['before'])
        else:
            writable += part
        parts.append(part)
    return ''.join(parts), [e for e in edits if e['after'] in writable]


async def prepare(split: str, per_mutation: int, name: str) -> None:
    build, reproduce = measure.load_checker(ROOT)
    from sai_research_office.guard_adapter import PROTECTED_TITLES, to_finding

    cases = [json.loads(line) for line in (build.OUT / 'cases.jsonl').read_text(encoding='utf-8').splitlines()]
    drafts = json.loads((build.OUT / 'drafts.json').read_text(encoding='utf-8'))
    states = {s['run_id']: s for s in build.load_states()}
    prepared = []
    cases = [c for c in cases if c['kind'] != 'injected'
             or writable_only(build.draft_of(c, drafts), c['edits'], PROTECTED_TITLES)[1]]
    for item in select(cases, measure.read('main'), split, per_mutation):
        state = states[item['run_id']]
        claims = next(d['claims'] for text, d in build.checks(state)
                      if measure.hashlib.sha256(text.encode()).hexdigest()[:16] == item['draft_id'])
        draft, edits = writable_only(build.draft_of(item, drafts), item['edits'], PROTECTED_TITLES)
        item = {**item, 'edits': edits}
        key = reproduce.load_run(state).request.targets[0].key
        _, result, errors = await reproduce.replay(state, {'artifact': {key: draft}},
                                                   {key: {'claims': measure.mutated_claims(build, claims, item)}})
        detail = result.details[key]
        by_id = {c['id']: c for c in detail['claims']}
        # 바꾼 문장에서 나온 지적만 쓴다. 다른 문장의 지적은 정답을 모른다.
        wrong = [(by_id[v['claim_id']], v) for v in detail['verdicts']
                 if v['label'] == 'mismatch' and edited(by_id[v['claim_id']]['text'], item['edits'])]
        findings = list({(f.quote, f.wrong): f for f in (to_finding(c, v) for c, v in wrong)}.values())
        quotes = {f.quote for f in findings}
        if not findings:
            print('지적을 다시 얻지 못해 뺍니다:', item['id'])
            continue
        prepared.append({
            'id': item['id'], 'company': item['company'], 'run_id': item['run_id'], 'mutation': item['mutation'],
            'draft': draft, 'original': drafts[item['draft_id']], 'edits': item['edits'],
            'wrong': item['wrong'], 'expected': item['expected'],
            'findings': [asdict(f) for f in findings],
            'issues': [e for e in errors if e['code'] == 'verdict_mismatch' and e.get('location') in quotes]})
    path = OUT / name / 'cases.json'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(prepared, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'{len(prepared)}건', dict(Counter(c['mutation'] for c in prepared)),
          '회사', len({c['company'] for c in prepared}), '지적', sum(len(c['findings']) for c in prepared),
          '->', path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--split', default='dev', choices=('dev', 'holdout'))
    parser.add_argument('--per-mutation', type=int, default=4)
    parser.add_argument('--name', default='gold20')
    args = parser.parse_args()
    asyncio.run(prepare(args.split, args.per_mutation, args.name))


if __name__ == '__main__':
    main()
