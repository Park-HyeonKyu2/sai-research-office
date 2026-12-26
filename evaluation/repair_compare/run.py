"""수정 방식 A~D를 같은 오류 사례·같은 초기 상태·같은 모델로 돌린다.

--run 없이 실행하면 모델을 부르지 않고 대상과 예상 호출량만 보여준다.
--run을 붙이면 실제 모델을 부른다(비용 발생). 끝난 항목은 다시 부르지 않으므로 중단 뒤 이어서 돌릴 수 있다.

    .venv/Scripts/python.exe evaluation/repair_compare/run.py
    .venv/Scripts/python.exe evaluation/repair_compare/run.py --run --cases 2 --reps 1
    .venv/Scripts/python.exe evaluation/repair_compare/run.py --run
    .venv/Scripts/python.exe evaluation/repair_compare/score.py

정답 자료로 돌리기(prepare_gold.py를 먼저 실행): 원문이 정답이라 원문과 결과를 모델로 다시 검사하지 않는다.

    .venv/Scripts/python.exe evaluation/repair_compare/run.py --gold gold20 --reps 1
    .venv/Scripts/python.exe evaluation/repair_compare/run.py --gold gold20 --reps 1 --run
    .venv/Scripts/python.exe evaluation/repair_compare/score.py --name gold20
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sqlite3
import statistics
import sys
import tempfile
import time
from copy import deepcopy
from dataclasses import asdict, dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'ai_world'), str(ROOT),
                str(Path(__file__).parent), str(ROOT / 'evaluation' / 'guard_repro')]

from agent_guard import Document  # noqa: E402
from methods import (PatchList, SYSTEM, apply_blind, changed_parts, guarded_patch, mask_protected,  # noqa: E402
                     natural_prompt, patch_prompt, patch_request)
from agent_guard import Finding  # noqa: E402
from sai_research_office.guard_adapter import CheckResult, to_finding  # noqa: E402
from sai_research_office.models import Issue, OfficeRun, Verification  # noqa: E402

DB = ROOT / 'data' / 'office' / 'office_old.sqlite3'
REPLAY = ROOT / 'data' / 'office' / 'step1' / 'replay.json'
OUT = ROOT / 'data' / 'office' / 'step3'
METHODS = ('A', 'B', 'C', 'D')


@dataclass
class Case:
    run: object
    company: str
    draft: str
    findings: list
    issues: list          # A에게 줄 지금 방식의 Issue
    evidence: dict
    gold: dict | None = None   # 정답을 아는 사례: 틀리게 바꾸기 전 원문과 바꾼 곳


def read_states() -> dict[str, dict]:
    db = sqlite3.connect(f'file:{DB.as_posix()}?mode=ro', uri=True)
    return {state['run_id']: state for state in (json.loads(text) for (text,) in db.execute('select state from runs'))}


def office_run(state: dict) -> OfficeRun:
    return OfficeRun.model_validate({k: v for k, v in state.items() if k in OfficeRun.model_fields})


def load_gold_cases(path: Path, states: dict[str, dict] | None = None) -> list[Case]:
    """prepare_gold.py가 만든 사례. 지적은 맞다고 알려진 것만 들어 있다."""
    states = states or read_states()
    cases = []
    for item in json.loads(path.read_text(encoding='utf-8')):
        run = office_run(states[item['run_id']])
        key = run.request.targets[0].key
        findings = [Finding(**{**f, 'evidence': tuple(f['evidence']), 'basis': tuple(f['basis'])})
                    for f in item['findings']]
        gold = {k: item[k] for k in ('id', 'mutation', 'original', 'edits', 'wrong', 'expected')}
        cases.append(Case(run, item['company'], item['draft'], findings,
                          [Issue.model_validate(i) for i in item['issues']],
                          {e['evidence_id']: e.get('text', '') for e in run.evidences.get(key, [])}, gold))
    return cases


def folder_of(case: Case) -> str:
    """정답 사례는 한 실행에서 여러 개가 나올 수 있어 사례 ID로 나눈다."""
    return case.gold['id'] if case.gold else case.run.run_id[:12]


def load_cases() -> list[Case]:
    """첫 검사가 지금도 차단하는 보고서. 지적 목록은 1단계 재현(사람 라벨과 같은 목록)을 쓴다."""
    replay = json.loads(REPLAY.read_text(encoding='utf-8'))
    states = read_states()
    cases = []
    for check in replay['checks']:
        attempt = check['attempts'][0]
        items = [i for i in attempt['old'] if i['status'] == '지금도 불일치']
        if not items:
            continue
        state = states[check['run_id']]
        run = office_run(state)
        first = next(e for e in state['guard_history']
                     if e['stage'] == 'report' and e['attempt'] == 1 and not e.get('skipped'))
        key = check['key']
        issues = [Issue.model_validate({**i['issue'], 'detail': i['now_verdict']['explanation']}) for i in items]
        findings = [to_finding(i['claim'], i['now_verdict']) for i in items]
        cases.append(Case(run, check['company'], first['artifact'][key],
                          list({(f.quote, f.wrong, f.expected): f for f in findings}.values()), issues,
                          {e['evidence_id']: e.get('text', '') for e in run.evidences.get(key, [])}))
    return cases


def truncated(reply) -> bool:
    """잘린 글을 고친 결과로 채점하지 않는다. 공급자마다 이름이 다르다."""
    metadata = getattr(reply, 'response_metadata', None) or {}
    return 'max_tokens' in (metadata.get('stop_reason'), metadata.get('finish_reason')) \
        or metadata.get('finish_reason') == 'length'


class LiveModels:
    """실제 모델 호출. 작성 방식은 모두 같은 모델·같은 역할(writer)로 부른다."""

    def __init__(self, writer_model: str, check_model: str):
        os.environ['LANGSMITH_TRACING'] = os.environ['LANGCHAIN_TRACING_V2'] = 'false'   # 외부 추적을 쓰지 않는다
        from dotenv import load_dotenv
        load_dotenv(ROOT / '.env')
        os.environ['LANGSMITH_TRACING'] = os.environ['LANGCHAIN_TRACING_V2'] = 'false'
        from fin_research.llm.budget import Budget
        from sai_research_office.backends import LiveBackend
        from accounts import account_store
        from types import SimpleNamespace

        class ExperimentBackend(LiveBackend):
            async def prepare(self, target):
                return SimpleNamespace(account_store=account_store(target))

        self.writer_model, self.check_model = writer_model, check_model
        self.budget = Budget()
        self.folder = tempfile.TemporaryDirectory(prefix='sai_compare_')
        self.backend_type = ExperimentBackend

    def backend(self, run):
        backend = self.backend_type()
        backend.budget, backend.emit = self.budget, lambda *a, **k: None
        backend.root = Path(tempfile.mkdtemp(dir=self.folder.name))
        for target in run.request.targets:
            (backend.root / target.key).mkdir(exist_ok=True)
        return backend

    def usage(self) -> dict:
        return {'calls': self.budget.calls, 'input_tokens': self.budget.input_tokens,
                'output_tokens': self.budget.output_tokens}

    def _scope(self):
        from fin_research.llm.agent_scope import AgentScope, agent_scope
        return agent_scope(AgentScope('F', self.writer_model, SYSTEM, lambda *a: None))

    async def rewrite(self, case: Case) -> str:
        """A: 지금 Guard가 되돌렸을 때와 같이 검사 결과를 넣고 작성 함수를 다시 부른다."""
        run = deepcopy(case.run)
        key = run.request.targets[0].key
        run.drafts = {key: case.draft}
        run.verification = Verification(issues=case.issues)
        run.guard_retries[f'r{run.revision}:report'] = 1
        with self._scope():
            return (await self.backend(run)._write_tools(run))[key]

    async def text(self, prompt: str) -> str:
        from langchain_core.messages import HumanMessage
        from fin_research.llm.client import message_text
        from fin_research.llm.router import get_llm_for_role
        with self._scope():
            # B는 본문 전체를 다시 낸다. 긴 보고서가 상한에 잘리면 B만 불리하므로 넉넉히 둔다.
            model = get_llm_for_role('writer', budget=self.budget, max_tokens=48000)
            reply = await model.ainvoke([HumanMessage(prompt)])
        if truncated(reply):
            raise RuntimeError('출력이 상한에서 잘렸습니다.')
        return message_text(reply).strip()

    async def patches(self, prompt: str) -> list[dict]:
        from langchain_core.messages import HumanMessage
        from fin_research.llm.output_parser import OutputParseError, ainvoke_structured
        from fin_research.llm.router import get_llm_for_role
        with self._scope():
            model = get_llm_for_role('writer', budget=self.budget, max_tokens=16000)
            try:
                result = await ainvoke_structured(model, [HumanMessage(prompt)], PatchList, max_retries=0)
            except OutputParseError:
                return []   # 형식을 못 지킨 응답은 빈 패치다. D는 거절하고 C는 바꾸는 것이 없다.
        return [p.model_dump() for p in result.patches]

    async def check(self, case: Case, draft: str, cache: dict) -> CheckResult:
        from fin_research.llm.agent_scope import AgentScope, agent_scope
        from sai_research_office.guard_adapter import check_report
        with agent_scope(AgentScope('E', self.check_model, '너는 E 검증 담당자다.', lambda *a: None)):
            return await check_report(self.backend(case.run), case.run, draft, cache)


def result_dict(result: CheckResult) -> dict:
    return {'findings': [asdict(f) for f in result.findings], 'other_blocking': result.other_blocking}


def spent(before: dict, after: dict) -> dict:
    return {k: after[k] - before[k] for k in after}


def save(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf-8')
    temporary.replace(path)


def load(path: Path) -> dict | None:
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding='utf-8'))
    return None if data.get('error') else data


async def run_case(case: Case, models, out: Path, reps: int, methods=METHODS, log=print) -> None:
    folder = out / folder_of(case)
    document = Document.parse(case.draft)
    request = patch_request(document, case.findings, case.evidence)
    baseline = load(folder / 'baseline.json')
    if baseline is None and case.gold:   # 원문이 정답이므로 모델로 검사하지 않는다
        baseline = {'company': case.company, 'run_id': case.run.run_id, 'draft': case.draft,
                    'targets': [asdict(f) for f in case.findings], 'gold': case.gold, 'cache': {},
                    'in_scope': [t.unit.id for t in request.targets if t.must_answer]}
        save(folder / 'baseline.json', baseline)
    if baseline is None:
        partial = folder / 'cache.json'   # 중간에 실패해도 추출에 쓴 호출을 다시 내지 않는다
        cache = json.loads(partial.read_text(encoding='utf-8')) if partial.is_file() else {}
        before = models.usage()
        try:
            result = await models.check(case, case.draft, cache)
        finally:
            save(partial, cache)
        baseline = {'company': case.company, 'run_id': case.run.run_id, 'draft': case.draft,
                    'targets': [asdict(f) for f in case.findings], 'check': result_dict(result),
                    'in_scope': [t.unit.id for t in request.targets if t.must_answer],
                    'check_usage': spent(before, models.usage()), 'cache': cache}
        save(folder / 'baseline.json', baseline)

    for rep in range(1, reps + 1):
        checks: dict[str, dict] = {}   # 같은 글은 같은 반복 안에서 한 번만 검사한다

        async def check(draft: str) -> CheckResult:
            if draft not in checks:
                before = models.usage()
                checked = changed_parts(case.draft, draft, case.findings) if case.gold else draft
                result = await models.check(case, checked, deepcopy(baseline['cache']))
                checks[draft] = {'result': result, 'usage': spent(before, models.usage())}
            return checks[draft]['result']

        for method in methods:
            path = folder / f'{method}_{rep}.json'
            if load(path):
                continue
            record = {'method': method, 'rep': rep}
            before, started = models.usage(), time.monotonic()
            try:
                if method == 'A':
                    output = await models.rewrite(case)
                elif method == 'B':
                    body, restore = mask_protected(case.draft)
                    output = restore(await models.text(natural_prompt(body, case.findings, case.evidence)))
                else:
                    shared = load(folder / f'C_{rep}.json')
                    first = shared['patches'] if shared else await models.patches(patch_prompt(request))
                    record['patches'] = first
                    record['first_usage'] = shared['first_usage'] if shared else spent(before, models.usage())
                    if method == 'C':
                        output = apply_blind(document, first)
                    else:
                        output, info = await guarded_patch(case.draft, case.findings, case.evidence,
                                                           first, models.patches, check)
                        record.update(info)
                record['output'] = output
                if case.gold:   # 채점은 정답 원문과 비교한다. D가 안에서 한 다시 검사는 D의 수정 비용이다
                    record['check'] = None
                    total = spent(before, models.usage())
                    checking = dict.fromkeys(total, 0)
                else:
                    record['check'] = result_dict(await check(output))
                    total = spent(before, models.usage())
                    checking = checks[output]['usage']
                record['check_usage'] = checking
                # D의 첫 응답은 C와 공유하므로, D의 수정 비용에 다시 더해 혼자 돌렸을 때와 같게 만든다.
                repair = {k: max(total[k] - checking[k], 0) for k in total}
                if method == 'D' and shared:
                    repair = {k: repair[k] + record['first_usage'][k] for k in repair}
                record['repair_usage'] = repair
                record['seconds'] = round(time.monotonic() - started, 1)
            except Exception as error:   # 한 방식의 실패가 나머지를 멈추지 않게 하고 실패로 남긴다
                record['error'] = f'{type(error).__name__}: {str(error)[:300]}'
            save(path, record)
            log(f"  {case.company} {rep}회 {method}: "
                + (record.get('error') or ('끝' if case.gold else f"남은 지적 {len(record['check']['findings'])}")),
                flush=True)


def plan(cases: list[Case], reps: int) -> None:
    findings = sum(len(c.findings) for c in cases)
    body = statistics.median(len(mask_protected(c.draft)[0]) for c in cases)
    patch = statistics.median(len(patch_prompt(patch_request(Document.parse(c.draft), c.findings, c.evidence)))
                              for c in cases)
    print(f'보고서 {len(cases)}건, 지적 {findings}건, 반복 {reps}회')
    print(f'중앙값: B에 보내는 본문 {body:,.0f}자, C·D 패치 지시 {patch:,.0f}자')
    if cases and cases[0].gold:
        print('사례·반복마다: A 전체 작성(절마다 1회), B 1회, C·D 1회(D 거절 시 +1), D의 바뀐 문단 다시 검사 1~2회')
    else:
        print('보고서·반복마다: A 전체 작성(절마다 1회), B 1회, C·D 1회(D 거절 시 +1), 다시 검사 최대 5회분')
    print('실제 호출은 --run을 붙여야 합니다.')


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--run', action='store_true', help='실제 모델을 부른다(비용 발생)')
    parser.add_argument('--cases', type=int, help='앞에서부터 몇 건만')
    parser.add_argument('--reps', type=int, default=3)
    parser.add_argument('--model', default='claude', help='A~D가 쓰는 작성 모델 (configs/models.yaml 키)')
    # small 설정은 출력 상한 2,048을 추론이 다 써 버려 추출이 실패한다.
    parser.add_argument('--check-model', default='gpt6', help='다시 검사의 주장 추출 모델')
    parser.add_argument('--name', help='결과 폴더 이름 (기본: --gold 이름 또는 main)')
    parser.add_argument('--gold', help='prepare_gold.py가 만든 사례 이름')
    parser.add_argument('--methods', default=''.join(METHODS), help='돌릴 방식, 예: BCD')
    args = parser.parse_args()
    args.name = args.name or args.gold or 'main'
    methods = tuple(m for m in METHODS if m in args.methods.upper())
    cases = (load_gold_cases(OUT / args.gold / 'cases.json') if args.gold else load_cases())[:args.cases]
    if not args.run:
        plan(cases, args.reps)
        return
    models = LiveModels(args.model, args.check_model)
    out = OUT / args.name
    save(out / 'settings.json', {'model': args.model, 'check_model': args.check_model})

    async def all_cases():
        for number, case in enumerate(cases, start=1):
            print(f'{number}/{len(cases)} {case.company}', flush=True)
            try:
                await run_case(case, models, out, args.reps, methods)
            except Exception as error:
                print(f'  건너뜀: {type(error).__name__}: {str(error)[:200]}', flush=True)
            usage = models.usage()
            print(f"  누적 {usage['calls']}회, 입력 {usage['input_tokens']:,} / 출력 {usage['output_tokens']:,} 토큰",
                  flush=True)

    asyncio.run(all_cases())


if __name__ == '__main__':
    main()
