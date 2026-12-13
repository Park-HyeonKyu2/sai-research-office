"""이마트 실행 098c0549의 Guard② 차단 사례: 문장이 맞는데 숫자를 잘못 짝짓거나 다른 기준과 비교한 경우.

값은 이마트 2025 연결(20260318001024) 실제 값을 옮겼다. DB 대신 가짜 fetch를 쓴다.
"""
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault("OPENAI_API_KEY", "sk-test-dummy")

from fin_research.verify.accounts import AccountStore
from fin_research.verify.measurement_basis import stated_amounts
from fin_research.verify.nodes.verify_claim import judge
from fin_research.verify.state import Claim
from test_verify_claim import FakeFetch, row, CORP, YEAR


def store(*rows):
    return AccountStore(fetch=FakeFetch(list(rows)))


def claim(text, item, value, operation='level', statement_type='BS', **kw):
    extra = {'base_item': item, 'value_kind': 'change'} if operation == 'difference' else {}
    return Claim(id='C1', text=text, item=item, value=value, unit='억원', year=YEAR, scope='consolidated',
                 operation=operation, statement_type=statement_type, **extra, **kw)


CURRENT_ASSETS = row('BS', 'ifrs-full_CurrentAssets', '유동자산', 6_229_300_000_000.0, 10_429_156_398_081.0)
HELD_FOR_SALE = row('BS', 'ifrs-full_NoncurrentAssetsOrDisposalGroupsClassifiedAsHeldForSaleOrAsHeldForDistributionToOwners',
                    '매각예정비유동자산', 0.0, 4_132_670_324_926.0)
LIABILITIES = row('BS', 'ifrs-full_Liabilities', '부채총계', 19_806_700_000_000.0, 20_845_887_329_235.0)
ASSETS_TEXT = '유동자산은 6조 2,293억 원으로 4조 1,998억 원 감소했으며, 경영진은 매각예정비유동자산 감소(4조 1,327억 원) 등을 원인으로 들었습니다.'


def test_mixed_korean_amounts_are_read():
    assert [(n, u) for _, _, n, u in stated_amounts(ASSETS_TEXT)] == [('62293', '억원'), ('41998', '억원'), ('41327', '억원')]
    assert [(n, u) for _, _, n, u in stated_amounts('6.23조원, 536억 원')] == [('6.23', '조원'), ('536', '억원')]


def test_balance_picked_as_change_is_not_blocked_when_the_stated_change_matches():
    result = judge(claim(ASSETS_TEXT, '유동자산', 62293, 'difference'), store(CURRENT_ASSETS), CORP, YEAR)
    assert (result.label, result.reason_code) == ('unverifiable', 'unclear_basis')
    text = '연결 부채는 19조 8,067억 원으로 전년보다 1조 392억 원 감소했습니다.'
    assert judge(claim(text, '부채', 198067, 'difference'), store(LIABILITIES), CORP, YEAR).label == 'unverifiable'


@pytest.mark.parametrize('text', ['연결 부채는 19조 8,067억 원으로 전년보다 1조 392억 원 증가했습니다.',  # 방향이 반대
                                  '연결 부채는 19조 8,067억 원으로 전년보다 1조 2,000억 원 감소했습니다.',  # 금액이 다름
                                  '연결 부채는 19조 8,067억 원으로 전년보다 줄었습니다.'])  # 증감 금액 없음
def test_a_wrong_or_missing_stated_change_still_mismatches(text):
    assert judge(claim(text, '부채', 198067, 'difference'), store(LIABILITIES), CORP, YEAR).label == 'mismatch'


def test_decrease_word_before_the_amount_makes_the_change_negative():
    result = judge(claim(ASSETS_TEXT, '매각예정비유동자산', 41327, 'difference'), store(HELD_FOR_SALE), CORP, YEAR)
    assert result.label == 'match'


PROFIT_ROWS = (row('IS', 'ifrs-full_ProfitLoss', '당기순이익(손실)', 246_338_918_347.0),
               row('IS', 'ifrs-full_ProfitLossAttributableToOwnersOfParent', '지배기업소유주지분순이익', 136_191_668_992.0))
OWNER_TEXT = '경영진은 지배지분 당기순이익 1,362억 원, 배당금 지급 536억 원 등이 포함된 이익잉여금 증가 667억 원을 설명했습니다.'


def test_owner_share_profit_is_compared_with_the_owner_share_account():
    assert judge(claim(OWNER_TEXT, '당기순이익', 1362, statement_type='IS'), store(*PROFIT_ROWS), CORP, YEAR).label == 'match'
    wrong = OWNER_TEXT.replace('1,362억', '1,500억')
    assert judge(claim(wrong, '당기순이익', 1500, statement_type='IS'), store(*PROFIT_ROWS), CORP, YEAR).label == 'mismatch'
    # 지배지분 몫 값이 DB에 없으면 전체 당기순이익과 비교해 막지 않는다.
    missing = judge(claim(OWNER_TEXT, '당기순이익', 1362, statement_type='IS'), store(PROFIT_ROWS[0]), CORP, YEAR)
    assert (missing.label, missing.reason_code) == ('unverifiable', 'unclear_basis')
    # 비지배지분을 말한 문장은 이 규칙을 쓰지 않는다.
    other = '비지배지분 당기순이익 1,362억 원'
    assert judge(claim(other, '당기순이익', 1362, statement_type='IS'), store(*PROFIT_ROWS), CORP, YEAR).label == 'mismatch'


DIVIDEND_ROWS = (row('CF', 'ifrs-full_DividendsPaidClassifiedAsFinancingActivities', '배당금지급', 122_769_369_615.0),
                 row('SCE', 'dart_AnnualDividendsPaid', '연차배당', 122_769_369_615.0),
                 row('SCE', 'dart_AnnualDividendsPaid', '연차배당', 53_576_706_000.0))


def test_dividend_in_retained_earnings_matches_the_equity_statement_not_the_cash_flow():
    result = judge(claim(OWNER_TEXT, '배당금 지급', 536, statement_type='unknown'), store(*DIVIDEND_ROWS), CORP, YEAR)
    assert (result.label, result.reason_code) == ('unverifiable', 'unclear_basis')
    wrong = judge(claim(OWNER_TEXT.replace('536억', '700억'), '배당금 지급', 700, statement_type='unknown'),
                  store(*DIVIDEND_ROWS), CORP, YEAR)
    assert wrong.label == 'mismatch'
    plain = judge(claim('배당금 지급은 536억 원입니다.', '배당금 지급', 536, statement_type='unknown'),
                  store(*DIVIDEND_ROWS), CORP, YEAR)
    assert plain.label == 'mismatch'  # 이익잉여금·자본변동 설명이 아니면 현금흐름표 기준 그대로


# SK텔레콤 실행 829b5fdc: 신용위험 노출 주석 표의 현금및현금성자산을 재무상태표 값과 비교한 경우
CASH = row('BS', 'ifrs-full_CashAndCashEquivalents', '현금및현금성자산', 1_490_024_000_000.0, 2_023_721_000_000.0)
CASH_TEXT = '당기말(2025년 12월 31일) 현금및현금성자산은 1,489,850백만원이며, 전기말에는 2,023,543백만원이었습니다.'


def evidence(evidence_id, title, text):
    return {'evidence_id': evidence_id, 'title': title, 'text': text, 'context_key': '{}'}


RISK_NOTE = evidence('S31', '35. 금융위험관리(1) 금융위험관리연결실체는 시장위험, 신용위험과 유동성위험에 노출되어 있습니다.',
                     '당기말과 전기말 현재 연결실체의 신용위험에 대한 최대 노출정도는 다음과 같습니다.\n(단위: 백만원)\n'
                     '구 분 | 당기말 | 전기말\n현금및현금성자산(*) | 1,489,850 | 2,023,543\n장단기금융상품(*) | 151,796 | 324,263')


def cash_claim(text=CASH_TEXT, value=1489850, value_text='1,489,850'):
    return Claim(id='C1', text=text, item='현금및현금성자산', value=value, value_text=value_text, unit='백만원',
                 year=YEAR, scope='consolidated', statement_type='NOTE')


def test_a_note_table_value_is_a_basis_warning_not_a_mismatch():
    result = judge(cash_claim(), store(CASH), CORP, YEAR, None, [RISK_NOTE])
    assert (result.label, result.reason_code) == ('unverifiable', 'unclear_basis')
    assert 'S31' in result.explanation and '1,490,024백만원' in result.explanation


@pytest.mark.parametrize('evidences', [
    [],  # 원문 근거가 없으면 그대로 불일치
    [evidence('S31', RISK_NOTE['title'], RISK_NOTE['text'].replace('현금및현금성자산(*)', '매출채권(*)'))],  # 다른 항목의 숫자
    [RISK_NOTE, evidence('S103', '재무상태표', '현금및현금성자산 | 34,35 | 1,489,850 | 2,023,721')],  # 본문 표에 같은 숫자
])
def test_without_a_matching_note_row_it_still_mismatches(evidences):
    assert judge(cash_claim(), store(CASH), CORP, YEAR, None, evidences).label == 'mismatch'


def test_a_tiny_mismatch_is_shown_in_the_claim_unit():
    result = judge(cash_claim(), store(CASH), CORP, YEAR)
    assert 'DB 1,490,024백만원과 다름 (주장 1,489,850백만원, -0.012%)' in result.explanation
