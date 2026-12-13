"""인용 원문 표에서 부분 대상의 실제 오류와 모호한 경우를 구분한다."""
import json

import pytest

from fin_research.verify.nodes.verify_claim import judge
from fin_research.verify.state import Claim
from test_claim_comparison_scope import account_store
from test_verify_claim import CORP, YEAR


def claim(**changes):
    values = dict(id='C1', text='ICT 사업부문의 2025년 매출액은 100백만원입니다 [S1].',
                  item='매출액', value=100, unit='백만원', year=YEAR, scope='consolidated',
                  subject_scope='segment', subject_name='ICT 사업부문', amount_purpose='actual')
    values.update(changes)
    return Claim(**values)


def source(text=None, **changes):
    values = dict(evidence_id='S1', context_key=json.dumps(dict(corp_code=CORP, year=YEAR,
                  scope='consolidated', rcept_no='receipt')), text=text or (
                  '(단위: 백만원)\n[표 시작]\n[표 헤더] 부문 | 2025년 | 2024년\n'
                  '[표 헤더] 구분 | 매출액 | 매출액\nICT 사업부문 | 100 | 80\n[표 끝]'))
    values.update(changes)
    return values


def run(c, sources):
    return judge(c, account_store(), CORP, YEAR, 'receipt', sources)


def test_correct_and_incorrect_amount_and_year():
    assert run(claim(), [source()]).label == 'match'
    assert run(claim(value=120), [source()]).label == 'mismatch'
    previous = claim(text='ICT 사업부문의 2024년 매출액은 80백만원입니다 [S1].', year=2024, value=80)
    assert run(previous, [source()]).label == 'match'
    assert run(previous.model_copy(update={'value': 100}), [source()]).label == 'mismatch'


def test_single_period_wrong_year_is_blocked():
    table = source('(단위: 백만원)\n[표 설명] (전기말)\n[표 시작]\n'
                   '[표 헤더] 부문 | 매출액\nICT 사업부문 | 100\n[표 끝]')
    result = run(claim(), [table])
    assert result.label == 'mismatch' and '2024년' in result.explanation


@pytest.mark.parametrize('mutation', [
    lambda s: {**s, 'evidence_id': 'S2'},
    lambda s: {**s, 'context_key': json.dumps(dict(corp_code='other', year=YEAR, scope='consolidated', rcept_no='receipt'))},
    lambda s: {**s, 'context_key': json.dumps(dict(corp_code=CORP, year=YEAR, scope='separate', rcept_no='receipt'))},
    lambda s: {**s, 'text': s['text'].replace('2025년', '기간 미상').replace('2024년', '기간 미상')},
    lambda s: {**s, 'text': s['text'].replace('백만원', '백만원, 천원')},
    lambda s: {**s, 'text': s['text'].replace('ICT 사업부문 | 100 | 80', '다른 부문 | 100 | 80')},
    lambda s: {**s, 'text': s['text'].replace('ICT 사업부문 | 100 | 80', 'ICT 사업부문 | 100 | 80\nICT 사업부문 | 120 | 90')},
    lambda s: {**s, 'text': s['text'].replace('매출액', '영업이익')},
])
def test_ambiguous_or_unrelated_evidence_does_not_block_or_verify(mutation):
    assert run(claim(), [mutation(source())]).label == 'unverifiable'


def test_conflicting_sources_do_not_select_one():
    other = source(source()['text'].replace('100 | 80', '120 | 80'), evidence_id='S2')
    assert run(claim(text=claim().text + ' [S2]'), [source(), other]).label == 'unverifiable'


def test_unrelated_purpose_and_unknown_scope_are_not_verified():
    assert run(claim(amount_purpose='sensitivity'), [source()]).label == 'unverifiable'
    assert run(claim(scope='unknown'), [source()]).label == 'unverifiable'
