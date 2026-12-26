"""정답 자료 생성. 가짜 실행 기록만 쓰고 DB·모델·네트워크는 쓰지 않는다."""
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'evaluation' / 'gold'))

import build  # noqa: E402

DRAFT = """# 보고서

## 수익성
매출은 15,250원 [S1]입니다. 다시 적어도 15,250원입니다. 원가는 12,750원 [S2]입니다.
전기 매출은 13,125원 [S3]입니다. 이익은 3,575원 [S4]으로 적었습니다.

## 검증된 수치 장부
| 매출 | 15,250원 |
"""


def claim(number, text, token, value, item):
    return ({'id': number, 'text': text, 'item': item, 'value': value, 'value_text': token, 'unit': '원',
             'year': 2025, 'operation': 'level'},
            {'claim_id': number, 'label': 'match', 'db_value_won': value, 'account_id': item, 'account_nm': item})


def state(company='가', extra=()):
    pairs = [claim('C1', '매출은 15,250원 [S1]입니다.', '15,250', 15250.0, '매출'),
             claim('C2', '원가는 12,750원 [S2]입니다.', '12,750', 12750.0, '원가'),
             claim('C3', '전기 매출은 13,125원 [S3]입니다.', '13,125', 13125.0, '매출'), *extra]
    detail = {'claims': [c for c, _ in pairs], 'verdicts': [v for _, v in pairs]}
    return {'run_id': 'run-' + company, 'request': {'targets': [{'company': company}]},
            'guard_history': [{'stage': 'report', 'artifact': {'k': DRAFT}}],
            'verification_history': [{'stage': 'report', 'details': {'k': detail}}]}


def source(found, token):
    return next(s for s in found['run-가'] if s['claim']['value_text'] == token)


def test_only_numbers_that_agree_with_the_account_are_sources():
    wrong_account = claim('C4', '이익은 3,575원 [S4]으로 적었습니다.', '3,575', 3575.0, '이익')
    wrong_account[1]['db_value_won'] = 9999.0        # 일치라고 적혀 있어도 다시 비교해 다르면 쓰지 않는다
    found, drafts = build.sources([state(extra=[wrong_account])])
    assert sorted(s['claim']['value_text'] for s in found['run-가']) == ['12,750', '13,125', '15,250']
    assert list(drafts.values()) == [DRAFT]


def test_each_mutation_changes_the_number_and_nothing_else():
    found, drafts = build.sources([state()])
    others = found['run-가']
    target = source(found, '15,250')
    for mutation in build.MUTATIONS:
        made = build.inject(target, others, mutation, DRAFT, random.Random(1))
        assert made, mutation
        item = build.case(target, 'dev', 'p', made)
        text = build.draft_of(item, drafts)
        assert made['wrong'] != '15,250' and item['expected'] == '15,250원'
        assert text == DRAFT.replace('15,250원 [S1]입니다. 다시 적어도 15,250원',
                                     f"{made['wrong']}원 [S1]입니다. 다시 적어도 {made['wrong']}원")
        assert item['claim']['value'] == float(made['wrong'].replace(',', ''))
    assert build.inject(target, others, 'other_value', DRAFT, random.Random(1))['wrong'] == '13,125'
    assert build.inject(target, others, 'other_item', DRAFT, random.Random(1))['wrong'] == '12,750'
    assert build.inject(target, others, 'combined', DRAFT, random.Random(1))['wrong'] == '28,000'


def test_a_number_is_not_replaced_inside_another_number_or_a_citation():
    assert build.replace_number('값 500원, 1,500원, 500.5원 [S500]', '500', '700') == '값 700원, 1,500원, 500.5원 [S500]'


def test_cases_come_in_pairs_and_companies_do_not_cross_splits():
    cases, drafts = build.build([state('가'), state('나')], {'가'}, per_mutation=1)
    assert {(c['split'], c['company']) for c in cases} == {('dev', '가'), ('holdout', '나')}
    pairs = {}
    for item in cases:
        pairs.setdefault(item['pair'], []).append(item['kind'])
    assert pairs and all(sorted(kinds) == ['clean', 'injected'] for kinds in pairs.values())
    assert build.build([state('가'), state('나')], {'가'}, per_mutation=1)[0] == cases     # 다시 만들어도 같다
