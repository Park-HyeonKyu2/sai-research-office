"""패치 복구: 범위 밖 불변, 범위 확장, 확인 실패 시 보류."""
import asyncio
from dataclasses import replace

from agent_guard import Document, Finding
from agent_guard.numbers import one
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


def test_delete_needs_a_person():
    text = '매출은 150억원입니다. 직원은 40명입니다.\n'
    report = run(guard(TRUTH, Author({'매출': ('delete', '')})), action(text))
    assert report.decision == 'hold' and not report.proposal   # 확인된 값이 있으면 지우는 것은 수정이 아니다
    assert any('지울 수 없습니다' in n for n in report.notes)

    unsupported = guard(Truths(('매출', '150억원', None)), Author({'매출': ('delete', '')}))
    held = run(unsupported, action(text))
    assert held.decision == 'hold'
    assert held.proposal.document.text == '직원은 40명입니다.\n'   # 확인된 값이 없는 주장은 사람 승인 뒤 지운다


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


STOCK = Truths(('창고', '40개', '25개'))


def test_a_wrong_value_cannot_be_dropped_along_with_an_equal_correct_one():
    text = '창고 재고는 40개이고 진열 재고는 40개입니다.\n'
    dropped = run(guard(STOCK, Author({'창고': '창고 재고는 25개입니다.'})), action(text))
    assert dropped.decision == 'hold' and not dropped.proposal
    assert any('그대로 두세요' in n for n in dropped.notes)

    erased = run(guard(STOCK, Author({'창고': '창고 재고와 진열 재고는 다시 확인합니다.'})), action(text))
    assert erased.decision == 'hold' and not erased.proposal


def test_an_equal_number_left_beside_the_fix_goes_to_a_person():
    class Once(Truths):   # 다시 검사에서는 새 지적이 없는 탐지기
        async def detect(self, ledger, action):
            found = await super().detect(ledger, action)
            return [] if any('25개' in u.text for u in action.document.units) else found

    text = '창고 재고는 40개이고 진열 재고는 40개입니다.\n'
    fixed = '창고 재고는 25개이고 진열 재고는 40개입니다.'
    report = run(guard(Once(*STOCK.rules), Author({'창고': fixed}), Reviewer()), action(text))
    assert report.decision == 'hold' and report.proposal.document.text == fixed + '\n'


def test_a_sign_change_to_the_confirmed_value_is_confirmed_by_code():
    rule = Truths(('손익', '30억원', '-12억원'))
    report = run(guard(rule, Author({'손익': '손익은 -12억원입니다.'})), action('손익은 30억원입니다.\n'))
    assert report.decision == 'revise' and [c.confirmed_by for c in report.changes] == ['code']


def test_a_sign_change_on_a_number_that_is_not_the_confirmed_value_is_not_code_confirmed():
    pairs = [(one('30억원'), one('-12억원'))]
    only = PatchRecovery._only_values_changed
    assert only('손익은 30억원입니다.', '손익은 -12억원입니다.', pairs, None)
    assert not only('손익은 30억원, 증감 5억원입니다.', '손익은 -12억원, 증감 -5억원입니다.', pairs, None)
    assert not only('손익은 30억원 흑자입니다.', '손익은 -12억원 적자입니다.', pairs, None)   # 말이 바뀌었다


def test_a_rejection_offers_keep_only_where_keep_is_allowed():
    text = '창고 재고는 40개입니다.\n\n진열 재고는 40개입니다 [S1].\n'

    class Flagged(Truths):   # 창고만 지적한다. 진열은 같은 수를 쓰는 다른 곳이다
        async def detect(self, ledger, action):
            return [f for f in await super().detect(ledger, action) if '창고' in action.document.unit(f.unit_id).text]

    author = Author({'창고': ('delete', ''), '진열': ('delete', '')})
    run(guard(Flagged(('재고', '40개', '25개')), author), action(text))
    by_unit = {line.split(':')[0]: line for line in author.requests[1].feedback}
    flagged, other = by_unit['S00_001'], by_unit['S00_002']
    assert 'keep' not in flagged and 'keep' in other
