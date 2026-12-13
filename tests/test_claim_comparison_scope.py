"""부분 수치·특정 증감은 전체 실적과 혼동하지 않는다."""
import pytest
from fin_research.verify.accounts import AccountStore
from fin_research.verify.nodes.verify_claim import judge
from fin_research.verify.state import Claim
from test_verify_claim import CORP, YEAR, FakeFetch, row


def account_store():
    return AccountStore(fetch=FakeFetch([row('IS', 'ifrs-full_Revenue', '매출액', 87_311_777_137)]))


@pytest.mark.parametrize('text,item', [
    ('지분법 관계기업인 에실로코리아의 매출액은 3,325억원입니다.', '매출액'),
    ('특수관계자에 대한 매출채권 137,500천원입니다.', '매출채권'),
    ('담보로 제공된 장기금융자산 600,014천원입니다.', '장기금융자산'),
    ('이자율이 1% 상승하면 법인세비용차감전순이익이 215,000천원 감소합니다.', '법인세비용차감전순이익'),
    ('영업이익의 수정금액은 547,529천원입니다.', '영업이익'),
    ('비지배주주지분 취득에 따른 비지배지분 845억원 감소입니다.', '비지배지분'),
])
def test_distinct_basis_is_review_not_total_mismatch(text, item):
    result = judge(Claim(id='C1', text=text, item=item, value=100, unit='억원', year=YEAR),
                   account_store(), CORP, YEAR)
    assert (result.label, result.reason_code) == ('unverifiable', 'unclear_basis')


def test_explicit_partial_scope_does_not_verify_as_total():
    claim = Claim(id='C1', text='해당 부문의 매출액은 873억원입니다.', item='매출액', value=873,
                  unit='억원', year=YEAR, subject_scope='segment', subject_name='ICT')
    assert judge(claim, account_store(), CORP, YEAR).label == 'unverifiable'


def test_real_total_error_is_still_blocked_even_with_other_purpose_field():
    claim = Claim(id='C1', text='연결 매출액은 400억원입니다.', item='매출액', value=400,
                  unit='억원', year=YEAR, subject_scope='total', amount_purpose='actual')
    assert judge(claim, account_store(), CORP, YEAR).label == 'mismatch'
