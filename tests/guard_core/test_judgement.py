"""지적의 판단: 확인된 것만 고치고, 반박된 것은 두고, 모르면 보류한다."""
import asyncio

from .fakes import Author, Says, Truths, action, guard

TEXT = '매출은 150억원입니다.\n\n직원은 40명입니다.\n'
GOOD = {'매출은': '매출은 120억원입니다.'}
RULE = ('매출', '150억원', '120억원')


def run(*validators, confirmed=False, text=TEXT, rules=(RULE,), answers=GOOD):
    author = Author(answers)
    built = guard(Truths(*rules, confirmed=confirmed), author, validators=validators)
    return asyncio.run(built.authorize(action(text))), author


def verdicts(report):
    return [j.verdict for _, j in report.judgements]


def test_unchecked_finding_is_held_and_nothing_is_touched():
    report, author = run()
    assert (report.decision, verdicts(report)) == ('hold', ['uncertain'])
    assert not author.requests and report.proposal is None and report.corrected_action is None
    assert report.notes


def test_confirmed_by_code_is_repaired():
    report, _ = run(Says('confirmed'))
    assert report.decision == 'revise'
    assert {c.confirmed_by for c in report.changes} == {'code'}
    assert report.corrected_action.document.text == TEXT.replace('150억원', '120억원')


def test_repair_of_an_ai_confirmed_finding_is_not_called_proven():
    report, _ = run(Says('confirmed', by='ai'))
    assert report.decision == 'hold'
    assert {c.confirmed_by for c in report.changes} == {'human'}


def test_refuted_finding_leaves_the_work_alone():
    report, author = run(Says('refuted', by='ai'))
    assert (report.decision, verdicts(report)) == ('approve', ['refuted'])
    assert not author.requests
    assert report.judgements[0][1].by == 'ai'          # 누가 반박했는지 남겨 잘못 통과한 비율을 잰다


def test_disagreement_is_uncertain():
    for confirmed, validators in ((True, [Says('refuted')]),
                                  (False, [Says('confirmed'), Says('refuted', name='other')])):
        report, author = run(*validators, confirmed=confirmed)
        assert (report.decision, verdicts(report)) == ('hold', ['uncertain'])
        assert not author.requests


def test_a_crashing_validator_decides_nothing():
    class Broken(Says):
        async def validate(self, finding, action, ledger):
            raise RuntimeError('boom')

    report, _ = run(Broken(name='broken'))
    assert (report.decision, verdicts(report)) == ('hold', ['uncertain'])


def test_only_the_confirmed_part_of_a_mix_is_fixed_and_a_person_looks():
    rules = (RULE, ('직원', '40명', '30명'))
    checker = Says(**{'150억원': 'confirmed'})
    report, author = run(checker, rules=rules)
    assert report.decision == 'hold' and report.corrected_action is None
    assert report.proposal.document.text == TEXT.replace('150억원', '120억원')
    assert [t.unit.text for t in author.requests[0].targets] == ['매출은 150억원입니다.']


def test_a_new_finding_after_repair_is_judged_too():
    rules = (RULE, ('매출', '120억원', '110억원'))     # 고친 값을 다시 지적하는 탐지기
    checker = Says('refuted', **{'150억원': 'confirmed'})
    report, _ = run(checker, rules=rules)
    assert report.decision == 'revise'

    unsure = Says(**{'150억원': 'confirmed'})
    held, _ = run(unsure, rules=rules)
    assert held.decision == 'hold' and held.proposal is None


def test_validator_is_asked_only_for_the_types_it_handles():
    class Other(Says):
        handles = ('duplicate',)

    checker = Other('confirmed', name='other')
    report, _ = run(checker)
    assert verdicts(report) == ['uncertain'] and not checker.seen
