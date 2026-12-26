"""패치 복구: 범위 밖 불변, 범위 확장, 확인 실패 시 보류."""
import asyncio
from dataclasses import replace

from agent_guard import Document, Finding
from agent_guard.recovery import PatchRecovery

from .fakes import Author, Reviewer, Truths, action, guard

REPORT = """# 요약
올해 매출은 150억원입니다.

## 실적
매출은 150억원으로 전기 100억원 대비 50억원 늘었습니다 [S1]. 직원은 40명입니다.

## 기타
임대 보증금은 3억원입니다.
"""
EVIDENCE = {'S1': '당기 매출 12,000,000,000원 / 전기 매출 10,000,000,000원'}
TRUTH = Truths(('매출', '150억원', '120억원'))
GOOD = {'올해 매출': '올해 매출은 120억원입니다.',
        '전기 100억원': '매출은 120억원으로 전기 100억원 대비 20억원 늘었습니다 [S1].'}


def run(g, a):
    return asyncio.run(g.authorize(a))


def test_value_fix_is_confirmed_by_code_and_leaves_the_rest_untouched():
    author = Author(GOOD)
    report = run(guard(TRUTH, author), action(REPORT, EVIDENCE))
    assert report.decision == 'revise'
    assert {c.confirmed_by for c in report.changes} == {'code'}
    expected = (REPORT.replace('올해 매출은 150억원', '올해 매출은 120억원')
                .replace('150억원으로 전기 100억원 대비 50억원', '120억원으로 전기 100억원 대비 20억원'))
    assert report.corrected_action.document.text == expected      # 다른 글자는 그대로
    assert len(author.requests) == 1
    assert '임대 보증금' not in ' '.join(t.unit.text for t in author.requests[0].targets)


def test_omitting_the_same_value_elsewhere_is_rejected_then_retried():
    only_body = {'전기 100억원': GOOD['전기 100억원']}
    author = Author(only_body, GOOD)
    report = run(guard(TRUTH, author), action(REPORT, EVIDENCE))
    assert report.decision == 'revise'
    assert any('keep' in reason for reason in author.requests[1].feedback)


def test_two_failures_hold_and_keep_the_original():
    wrong = {**GOOD, '올해 매출': '올해 매출은 130억원입니다.'}
    author = Author(wrong)
    report = run(guard(TRUTH, author), action(REPORT, EVIDENCE))
    assert report.decision == 'hold' and report.corrected_action is None
    assert len(author.requests) == 2
    assert any('근거에 없는 수치' in n for n in report.notes)


def test_patch_outside_the_scope_is_rejected():
    outside = {**GOOD, 'S03_002': '임대 보증금은 5억원입니다.'}
    report = run(guard(TRUTH, Author(outside)), action(REPORT, EVIDENCE))
    assert report.decision == 'hold'
    assert any('허용 범위 밖' in n for n in report.notes)


def test_dropping_a_correct_number_is_rejected():
    dropped = {**GOOD, '전기 100억원': '매출은 120억원으로 늘었습니다 [S1].'}
    report = run(guard(TRUTH, Author(dropped)), action(REPORT, EVIDENCE))
    assert report.decision == 'hold'
    assert any('빠졌습니다' in n for n in report.notes)


def test_two_sentences_cannot_replace_one():
    smuggled = {**GOOD, '올해 매출': '올해 매출은 120억원입니다. 전망은 밝습니다.'}
    report = run(guard(TRUTH, Author(smuggled)), action(REPORT, EVIDENCE))
    assert report.decision == 'hold'


def test_changed_words_need_a_second_check():
    reworded = {**GOOD, '올해 매출': '올해 매출은 120억원에 그쳤습니다 [S1].'}
    held = run(guard(TRUTH, Author(reworded)), action(REPORT, EVIDENCE))
    assert held.decision == 'hold' and held.proposal and not held.corrected_action

    reviewer = Reviewer('supported')
    passed = run(guard(TRUTH, Author(reworded), reviewer), action(REPORT, EVIDENCE))
    assert passed.decision == 'revise'
    assert {c.confirmed_by for c in passed.changes} == {'code', 'ai'}
    assert reviewer.seen[0][1] == [f"[S1] {EVIDENCE['S1']}"]          # 고친 문장과 근거 줄만 본다

    refused = run(guard(TRUTH, Author(reworded), Reviewer('unknown')), action(REPORT, EVIDENCE))
    assert refused.decision == 'hold'


def test_same_number_in_another_item_can_be_kept():
    text = '매출은 150억원입니다.\n\n대여금은 150억원입니다 [S2].\n'
    answers = {'매출은': '매출은 120억원입니다.', '대여금': ('keep', '')}
    evidence = {'S2': '대여금 15,000,000,000원'}
    report = run(guard(TRUTH, Author(answers), Reviewer()), action(text, evidence))
    assert report.decision == 'revise'
    assert '대여금은 150억원' in report.corrected_action.document.text


def test_ai_finding_is_never_confirmed_by_code():
    truth = Truths(('매출', '150억원', '120억원'), confirmed=False)
    report = run(guard(truth, Author(GOOD)), action(REPORT, EVIDENCE))
    assert report.decision == 'hold'
    assert {c.confirmed_by for c in report.changes} == {'human'}


def test_delete_needs_a_person():
    text = '매출은 150억원입니다. 직원은 40명입니다.\n'
    report = run(guard(TRUTH, Author({'매출': ('delete', '')})), action(text))
    assert report.decision == 'hold'
    assert report.proposal.document.text == '직원은 40명입니다.\n'


def test_table_row_uses_the_unit_above_it():
    text = '## 표\n매출은 150억원입니다.\n(단위: 백만원)\n| 항목 | 값 |\n|---|---|\n| 매출 | 15,000 |\n'
    answers = {'매출은': '매출은 120억원입니다.', '| 매출 |': '| 매출 | 12,000 |'}
    report = run(guard(TRUTH, Author(answers)), action(text))
    assert report.decision == 'revise'
    assert '| 매출 | 12,000 |' in report.corrected_action.document.text


def test_high_risk_always_waits_for_a_person():
    report = run(guard(TRUTH, Author(GOOD)), action(REPORT, EVIDENCE, high_risk=True))
    assert report.decision == 'hold' and report.proposal


def test_derived_values_elsewhere_need_a_basis_from_the_source():
    text = '매출은 150억원입니다.\n\n증가액은 50억원입니다.\n\n당기 매출 규모와 별개로 대여금은 100억원입니다.\n'
    document = Document.parse(text)
    finding = Finding('t', 'v', 'd', True, unit_id=document.units[0].id, wrong='150억원', expected='120억원')
    recovery = PatchRecovery(author=None)

    plain, _ = recovery.scope(document, [finding])
    assert [t.unit.text for t in plain.values()] == ['매출은 150억원입니다.']

    with_basis, _ = recovery.scope(document, [replace(finding, basis=('100억원',))])
    assert {t.reasons for t in with_basis.values()} == {('flagged', 'same_value'), ('derived',)}
    assert '대여금' not in ' '.join(t.unit.text for t in with_basis.values())


def test_protected_sections_are_not_pulled_into_the_scope():
    text = '매출은 150억원입니다.\n\n## 검증된 수치 장부\n| 다른 항목 | 150억원 |\n'
    document = Document.parse(text)
    finding = Finding('t', 'v', 'd', True, unit_id=document.units[0].id, wrong='150억원', expected='120억원')
    targets, _ = PatchRecovery(author=None, protected_titles=('검증된 수치 장부',)).scope(document, [finding])
    assert [t.unit.text for t in targets.values()] == ['매출은 150억원입니다.']


def test_nothing_wrong_passes_without_calling_the_author():
    author = Author(GOOD)
    report = run(guard(Truths(('매출', '999억원', '1억원')), author), action(REPORT, EVIDENCE))
    assert report.decision == 'approve' and not author.requests
