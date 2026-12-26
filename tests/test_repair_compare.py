"""수정 방식 비교 실험을 가짜 AI로 끝까지 돌린다. 모델·DB·네트워크를 쓰지 않는다."""
import asyncio
import csv
import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'evaluation' / 'repair_compare'))

import methods  # noqa: E402
import run as experiment  # noqa: E402
import score as scoring  # noqa: E402
from agent_guard import Document  # noqa: E402
from sai_research_office.guard_adapter import CheckResult, expected_text, to_finding, wrong_text  # noqa: E402

DRAFT = """# 보고서

## 수익성
매출은 150억원입니다 [S1]. 직원은 40명입니다.

## 결론
올해 매출은 150억원입니다.

## 검증된 수치 장부
| 매출액 | 12,000,000,000원 |
"""
FIXED = DRAFT.replace('150억원', '120억원')


def claim(sentence):
    return {'text': sentence, 'value': 150.0, 'value_text': '150', 'unit': '억원', 'operation': 'level'}


VERDICT = {'db_value_won': 12_000_000_000.0, 'explanation': 'DB 120억원과 다름'}
FINDING = to_finding(claim('매출은 150억원입니다 [S1].'), VERDICT)


class FakeModels:
    """150억원이 남은 문장을 불일치로 보는 가짜 검사와, 정해 둔 답을 내는 가짜 작성 AI."""

    def __init__(self, patches):
        self.answers, self.calls, self.patch_calls = list(patches), 0, 0

    def usage(self):
        return {'calls': self.calls, 'input_tokens': self.calls * 10, 'output_tokens': self.calls}

    async def check(self, case, draft, cache):
        self.calls += 1
        return CheckResult([to_finding(claim(u.text), VERDICT) for u in Document.parse(draft).units
                            if u.kind == 'sentence' and '150억원' in u.text])

    async def rewrite(self, case):
        self.calls += 1
        return '## 수익성\n매출은 120억원입니다 [S1].\n'      # 다른 내용을 잃는 재작성

    async def text(self, prompt):
        self.calls += 1
        assert '[[KEEP1]]' in prompt and '12,000,000,000원 |' not in prompt
        return prompt.split('[보고서]\n')[1].replace('150억원', '120억원')

    async def patches(self, prompt):
        self.calls += 1
        answer = self.answers[min(self.patch_calls, len(self.answers) - 1)]
        self.patch_calls += 1
        document = Document.parse(DRAFT)
        return [{'operation': 'replace', 'unit_id': next(u.id for u in document.units if part in u.text),
                 'new_text': text} for part, text in answer.items()]


GOOD = {'매출은 150': '매출은 120억원입니다 [S1].', '올해 매출': '올해 매출은 120억원입니다.'}
PARTIAL = {'매출은 150': '매출은 120억원입니다 [S1].'}


def case():
    run = SimpleNamespace(run_id='run-000000000001')
    return experiment.Case(run, '가짜회사', DRAFT, [FINDING], [], {'S1': '매출 12,000,000,000원'})


def go(tmp_path, models, reps=1):
    asyncio.run(experiment.run_case(case(), models, tmp_path, reps, log=lambda *a, **k: None))
    folder = tmp_path / 'run-00000000'
    return folder, {p.stem: json.loads(p.read_text(encoding='utf-8')) for p in folder.glob('*.json')}


def test_adapter_turns_a_verdict_into_the_expected_value():
    assert (FINDING.wrong, FINDING.expected, FINDING.evidence) == ('150억원', '12,000,000,000원', ('S1',))
    fall = {'value': 200.0, 'value_text': None, 'unit': '억원', 'operation': 'difference'}
    assert wrong_text(fall) == '200억원'
    assert expected_text(fall, {'db_value_won': -18_900_000_000.0}) == '18,900,000,000원'


def test_protected_sections_return_even_when_the_marker_is_lost():
    body, restore = methods.mask_protected(DRAFT)
    assert '검증된 수치 장부' not in body
    assert restore(body).count('## 검증된 수치 장부') == 1
    assert '## 검증된 수치 장부' in restore('## 수익성\n새 글')


def test_all_four_methods_are_recorded_and_scored(tmp_path):
    models = FakeModels([GOOD])
    folder, records = go(tmp_path, models)
    assert set(records) == {'baseline', 'cache', 'A_1', 'B_1', 'C_1', 'D_1'}
    assert records['C_1']['output'] == records['D_1']['output'] == FIXED
    assert models.patch_calls == 1                                 # C와 D는 첫 응답을 함께 쓴다
    assert records['D_1']['decision'] == 'revise' and records['D_1']['repair_usage']['calls'] == 1
    results = {m: scoring.score(records['baseline'], records[f'{m}_1']) for m in 'ABCD'}
    assert results['A']['preserved'] < 0.5
    assert results['B']['preserved'] == results['D']['preserved'] == 1
    assert all(r['passed'] for m, r in results.items())


def test_blind_patch_keeps_the_mistake_that_the_guard_retries(tmp_path):
    folder, records = go(tmp_path, FakeModels([PARTIAL, GOOD]))
    assert '올해 매출은 150억원' in records['C_1']['output']        # C는 빠뜨린 채 적용한다
    assert records['D_1']['attempts'] == 2 and records['D_1']['output'] == FIXED


def test_guard_keeps_the_original_after_two_bad_patches(tmp_path):
    wrong = {'매출은 150': '매출은 130억원입니다 [S1].'}
    folder, records = go(tmp_path, FakeModels([wrong]))
    assert records['D_1']['decision'] == 'hold' and records['D_1']['output'] == DRAFT
    assert '130억원' in records['C_1']['output']


def test_finished_work_is_not_called_again(tmp_path):
    models = FakeModels([GOOD])
    go(tmp_path, models)
    calls = models.calls
    go(tmp_path, models)
    assert models.calls == calls


def test_scoring_prints_every_method_and_takes_human_grades(tmp_path, monkeypatch, capsys):
    go(tmp_path / 'main', FakeModels([GOOD]))
    monkeypatch.setattr(scoring, 'OUT', tmp_path)
    monkeypatch.setattr(scoring, 'LABELS', tmp_path / 'none.csv')
    monkeypatch.setattr(sys, 'argv', ['score'])
    scoring.main()
    printed = capsys.readouterr().out
    assert all(f'[{m}] 실행 1' in printed for m in 'ABCD')
    sheet = tmp_path / 'main' / 'grade.csv'
    assert '고친 뒤' in sheet.read_text(encoding='utf-8-sig')

    rows = scoring.read_csv(sheet)
    for row in rows:
        row['판정(맞음/틀림)'] = '맞음'
    with sheet.open('w', encoding='utf-8-sig', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    scoring.main()
    assert '최종 작업 성공률(사람 판정 포함) 100% (1/1)' in capsys.readouterr().out


GOLD = {'id': 'g-1', 'mutation': 'typo', 'original': FIXED, 'wrong': '150억원', 'expected': '120억원',
        'edits': [{'before': '매출은 120억원입니다 [S1].'}, {'before': '올해 매출은 120억원입니다.'}]}


def gold_case():
    item = case()
    item.gold = GOLD
    return item


def test_gold_runs_check_only_the_changed_paragraphs_and_score_against_the_original(tmp_path, monkeypatch, capsys):
    class Recording(FakeModels):
        seen = []

        async def check(self, case, draft, cache):
            self.seen.append(draft)
            return await super().check(case, draft, cache)

    models = Recording([GOOD])
    asyncio.run(experiment.run_case(gold_case(), models, tmp_path / 'gold', 1, log=lambda *a, **k: None))
    records = {p.stem: json.loads(p.read_text(encoding='utf-8')) for p in (tmp_path / 'gold' / 'g-1').glob('*.json')}
    assert models.seen and all('검증된 수치 장부' not in d for d in models.seen)   # D의 다시 검사뿐이다
    assert records['D_1']['check'] is None and records['D_1']['decision'] == 'revise'

    result = scoring.score_gold(records['baseline'], records['D_1'])
    assert result['success'] and result['exact'] == 1 and result['preserved'] == 1
    assert not scoring.score_gold(records['baseline'], records['A_1'])['success']   # 있던 수가 사라졌다
    partial = {'output': DRAFT.replace('올해 매출은 150억원', '올해 매출은 120억원')}
    assert not scoring.score_gold(records['baseline'], partial)['fixed']

    monkeypatch.setattr(scoring, 'OUT', tmp_path)
    monkeypatch.setattr(sys, 'argv', ['score', '--name', 'gold'])
    scoring.main()
    printed = capsys.readouterr().out
    assert all(f'[{m}] 실행 1' in printed for m in 'ABCD') and '넣은 오류 해결률' in printed
