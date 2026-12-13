"""인용한 원문에 그대로 있는 숫자는 DB와 달라도 차단하지 않고 확인 대상으로 남긴다."""
import json

from fin_research.verify.measurement_basis import quoted_in_cited_source
from fin_research.verify.state import Claim

SOURCE = {'evidence_id': 'S10', 'context_key': json.dumps({'corp_code': 'C', 'year': 2025, 'rcept_no': 'R'}),
          'text': '2025년에는 약 1,000억원의 매출을 기록하며 전기 대비 약 200억원 가량 감소하였습니다.'}


def claim(value, value_text, item='매출액', operation='level', unit='억원', text='매출은 약 1,000억원입니다 [S10].'):
    return Claim(id='c', text=text, item=item, value=value, value_text=value_text, unit=unit,
                 operation=operation, year=2025)


def found(c, source=SOURCE):
    return quoted_in_cited_source(c, c.value, [source], 'C', 2025, 'R')


def test_number_written_by_the_company_is_accepted():
    assert found(claim(1000.0, '1,000')) == 'S10'
    assert found(claim(-200.0, '200', operation='difference')) == 'S10'


def test_number_missing_from_the_source_is_not_accepted():
    assert found(claim(1200.0, '1,200')) is None


def test_sentence_without_citation_is_not_accepted():
    assert found(claim(1000.0, '1,000', text='매출은 약 1,000억원입니다.')) is None


def test_other_unit_item_or_direction_is_not_accepted():
    assert found(claim(1000.0, '1,000', unit='백만원')) is None
    assert found(claim(1000.0, '1,000', item='영업이익')) is None
    assert found(claim(200.0, '200', operation='difference')) is None


def test_source_of_another_filing_is_not_accepted():
    other = {**SOURCE, 'context_key': json.dumps({'corp_code': 'C', 'year': 2025, 'rcept_no': 'X'})}
    assert found(claim(1000.0, '1,000'), other) is None


def test_table_number_with_unit_only_in_header_is_not_accepted():
    table = {**SOURCE, 'text': '(단위: 천원) 구분 | 수정전 | 수정금액 | 영업이익 | 11,000,498 | (547,529)'}
    c = claim(-547529.0, '547,529', item='영업이익', operation='difference', unit='천원',
              text='영업이익 수정금액은 (547,529)천원입니다 [S10].')
    assert found(c, table) is None


def test_triangle_sign_and_dividend_payment():
    company = {**SOURCE, 'text': '자본총계는 배당금 지급 ▲739억원, 비지배지분 ▲845억원 등으로 감소하였습니다.'}
    assert found(claim(739.0, '739', item='배당금 지급'), company) == 'S10'
    assert found(claim(-845.0, '845', item='비지배지분', operation='difference'), company) == 'S10'
    assert found(claim(845.0, '845', item='비지배지분', operation='difference'), company) is None


def test_scope_named_by_the_claim_must_match():
    separate = {**SOURCE, 'context_key': json.dumps({'corp_code': 'C', 'year': 2025, 'rcept_no': 'R', 'scope': 'separate'})}
    c = claim(1000.0, '1,000').model_copy(update={'scope': 'consolidated'})
    assert found(c, separate) is None


def test_primary_statement_is_not_accepted():
    assert found(claim(1000.0, '1,000'), {**SOURCE, 'title': '손익계산서'}) is None


def test_won_may_be_omitted_and_change_words_are_not_part_of_the_item():
    company = {**SOURCE, 'text': '관계기업의 연결 매출액은 3,325억으로 전년 대비 늘었습니다.'}
    assert found(claim(3325.0, '3,325'), company) == 'S10'
    assert found(claim(-200.0, '200', item='매출액 감소액', operation='difference')) == 'S10'
