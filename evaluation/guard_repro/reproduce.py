"""예전 실행에서 보고서 Guard가 재실패한 건을 지금 검사 코드로 다시 판정한다.

AI를 부르지 않는다. 주장 추출만 저장된 결과로 바꾸고, 인용 확인·값 비교·Issue 생성·차단 판정은
지금 코드를 그대로 쓴다. 실행 기록 DB는 읽기 전용으로 열고, 결과는 data/office/step1/ 에 쓴다(Git 제외).

    .venv/Scripts/python.exe evaluation/guard_repro/reproduce.py
"""
from __future__ import annotations

import asyncio
import json
import os
import sqlite3
import sys
import tempfile
from collections import Counter
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'ai_world'), str(ROOT)]

# 실수로도 모델 호출·외부 추적이 나가지 않게, .env를 읽기 전에 가짜 값을 먼저 넣는다.
for name in ('OPENAI_API_KEY', 'ANTHROPIC_API_KEY', 'GOOGLE_API_KEY', 'GEMINI_API_KEY',
             'DEEPSEEK_API_KEY', 'VLLM_API_KEY'):
    os.environ[name] = 'blocked-for-replay'
os.environ['LANGSMITH_TRACING'] = os.environ['LANGCHAIN_TRACING_V2'] = 'false'

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / '.env')

from fin_research.verify.nodes import claim_extract  # noqa: E402
from fin_research.verify.state import ClaimDraft, ClaimExtraction  # noqa: E402
from sai_research_office.backends import LiveBackend, resolved  # noqa: E402
from sai_research_office.guard import blocks, record  # noqa: E402
from sai_research_office.models import OfficeRun  # noqa: E402
from sai_research_office.research_budget import deferred_issues  # noqa: E402
from sai_research_office.service import audit_links  # noqa: E402

DB = ROOT / 'data' / 'office' / 'office_old.sqlite3'
OUT = ROOT / 'data' / 'office' / 'step1'

# 지금 다시 뽑을 수 없으므로, 그때 뽑힌 주장을 추출 결과로 돌려준다.
SAVED: list[dict] = []


async def saved_extraction(llm, system, company, batches, concurrency, **_kwargs):
    fields = ClaimDraft.model_fields
    return [ClaimExtraction(claims=[ClaimDraft(**{k: v for k, v in claim.items() if k in fields})
                                    for claim in SAVED])]


claim_extract._extract_batches = saved_extraction
claim_extract.get_llm_for_role = lambda *_args, **_kwargs: SimpleNamespace(model_name='replay')
claim_extract.extraction_limits = lambda *_args, **_kwargs: (2500, 1)

STORES: dict[str, object] = {}
SOURCES: dict[str, str] = {}


def account_store(target):
    """보고서 작성 때 쓴 것과 같은 계정 행. 검색 색인은 만들지 않는다(임베딩 호출 방지)."""
    if target.key not in STORES:
        from fin_research.api.data_source import RunAccountStore, check_structured, verify_rows
        search = resolved(target).target
        rows, state = check_structured(search)
        SOURCES[target.key] = 'Supabase'
        if state['status'] != 'loaded':
            from fin_research.ingestion.dart_client import DartClient
            from fin_research.api.data_source import fetch_target_accounts
            client = DartClient.from_environment()
            rows = verify_rows(search, fetch_target_accounts(client, search))
            SOURCES[target.key] = 'OpenDART'
        STORES[target.key] = RunAccountStore(search, rows)
    return STORES[target.key]


class ReplayBackend(LiveBackend):
    async def prepare(self, target):
        return SimpleNamespace(account_store=account_store(target))


def load_run(state: dict) -> OfficeRun:
    known = {k: v for k, v in state.items() if k in OfficeRun.model_fields}
    return OfficeRun.model_validate(known)


def failed_report_runs():
    db = sqlite3.connect(f'file:{DB.as_posix()}?mode=ro', uri=True)
    for (text,) in db.execute('select state from runs'):
        state = json.loads(text)
        history = [e for e in state.get('guard_history', []) if not e.get('skipped')]
        if (state['request'].get('mode') == 'live' and state.get('status') == 'guard_failed'
                and history and history[-1]['stage'] == 'report' and not history[-1]['passed']):
            yield state


def recorded_checks(state):
    """(guard 기록, 그때 뽑힌 주장) 쌍을 시도 순서대로 돌려준다."""
    guards = [e for e in state['guard_history'] if e['stage'] == 'report' and not e.get('skipped')]
    details = [v['details'] for v in state['verification_history'] if v['stage'] == 'report']
    if len(guards) != len(details):
        raise ValueError(f'검사 기록 {len(guards)}건과 검증 기록 {len(details)}건이 다릅니다.')
    return list(zip(guards, details))


def claim_key(claim):
    return (claim['text'], claim['item'], claim.get('value_text'), claim.get('year'))


def by_claim(detail):
    verdicts = {v['claim_id']: v for v in detail.get('verdicts') or []}
    return {claim_key(c): (c, verdicts.get(c['id'])) for c in detail.get('claims') or []}


def blocking_issues(issues):
    return [i for i in issues if i['severity'] == 'blocking' or i.get('retryable')]


async def replay(state, guard, detail):
    run = load_run(state)
    run.drafts = deepcopy(guard['artifact'])
    run.verification_cache = {}
    target = run.request.targets[0]
    SAVED[:] = detail[target.key].get('claims') or []
    backend = ReplayBackend()
    with tempfile.TemporaryDirectory(prefix='sai_replay_') as folder:
        backend.root = Path(folder)
        (backend.root / target.key).mkdir()
        result = await backend._verify_numbers(run, final=True)
    result.issues.extend(audit_links(run))
    result.issues.extend(deferred_issues(run))
    errors = record(run, 'report', result, lambda *_a, **_k: None)
    return target, result, [i.model_dump(mode='json') for i in errors]


async def main():
    OUT.mkdir(parents=True, exist_ok=True)
    states = list(failed_report_runs())
    checks, skipped = [], []
    for number, state in enumerate(states, start=1):
        try:
            attempts = []
            for guard, detail in recorded_checks(state):
                target, result, errors = await replay(state, guard, detail)
                old_claims, new_claims = by_claim(detail[target.key]), by_claim(result.details[target.key])
                old_errors = blocking_issues(guard['python']['issues'])
                then = []
                for issue in old_errors:
                    matches = [k for k, (c, v) in old_claims.items()
                               if c['text'] == issue.get('location') and v and v['explanation'] == issue['detail']]
                    key = matches[0] if matches else None
                    now_claim, now_verdict = new_claims.get(key, (None, None))
                    old_claim, old_verdict = old_claims.get(key, (None, None))
                    status = ('주장 연결 실패' if key is None else '지금은 주장에서 제외' if now_verdict is None
                              else '지금도 불일치' if now_verdict['label'] == 'mismatch'
                              else '지금은 일치' if now_verdict['label'] == 'match' else '지금은 경고')
                    then.append({'issue': issue, 'status': status, 'claim': old_claim, 'old_verdict': old_verdict,
                                 'now_verdict': now_verdict})
                old_locations = {(i.get('location'), i['code']) for i in old_errors}
                new_only = [i for i in errors if (i.get('location'), i['code']) not in old_locations]
                unchanged = [k for k in old_claims if k in new_claims]
                changed = Counter(f"{old_claims[k][1]['label']}->{new_claims[k][1]['label']}" for k in unchanged
                                  if old_claims[k][1] and new_claims[k][1]
                                  and old_claims[k][1]['label'] != new_claims[k][1]['label'])
                attempts.append({'attempt': guard['attempt'], 'old': then, 'now_blocking': errors,
                                 'new_only': new_only, 'claims': len(old_claims), 'kept': len(unchanged),
                                 'changed': dict(changed)})
            checks.append({'run_id': state['run_id'], 'company': state['request']['targets'][0]['company'],
                           'key': target.key, 'created_at': state['created_at'], 'attempts': attempts,
                           'evidences': state.get('evidences', {}).get(target.key, [])})
            print(f"{number}/{len(states)} {state['run_id'][:8]} "
                  + ' '.join(f"{a['attempt']}차 차단 {len(a['now_blocking'])}" for a in attempts), flush=True)
        except Exception as error:  # 한 건이 실패해도 나머지는 계속하고, 실패 건수를 그대로 보고한다.
            skipped.append({'run_id': state['run_id'], 'error': f'{type(error).__name__}: {str(error)[:200]}'})
            print(f"{number}/{len(states)} {state['run_id'][:8]} 실패 {type(error).__name__}", flush=True)
    (OUT / 'replay.json').write_text(json.dumps(
        {'checks': checks, 'skipped': skipped, 'sources': SOURCES}, ensure_ascii=False, default=str, indent=1),
        encoding='utf-8')
    print('대상', len(states), '다시 판정', len(checks), '실패', len(skipped))


if __name__ == '__main__':
    asyncio.run(main())
