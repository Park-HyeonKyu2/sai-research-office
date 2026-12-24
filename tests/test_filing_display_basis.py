"""공시 표기와 정밀 재계산값을 구분하고 다른 오류는 차단한다."""
import json

import pytest

from fin_research.verify.accounts import AccountStore
from fin_research.verify.nodes.verify_claim import judge
from fin_research.verify.state import Claim
from test_verify_claim import CORP, YEAR, RCEPT, FakeFetch, row


SOURCE = {'evidence_id': 'S13', 'source_file': RCEPT + '.xml',
          'context_key': json.dumps(dict(corp_code=CORP, year=YEAR, scope='consolidated', rcept_no=RCEPT)),
          'text': '(단위 : 백만원, %)\n[표 시작]\n구 분 | 제45기 | 제44기 | 증감액 | 증감률\n'
                  '영업이익 | -2,280 | 755 | -3,035 | -402.0\n'
                  '당기순이익(손실) | -233 | 6,482 | -6,715 | -103.6\n[표 끝]'}


def store():
    return AccountStore(fetch=FakeFetch([
        row('IS', 'dart_OperatingIncomeLoss', '영업이익', -2_279_702_034, 755_138_695),
        row('IS', 'ifrs-full_ProfitLoss', '당기순이익(손실)', -233_014_526, 6_481_446_234),
    ]))


def make(item, value, unit, operation, year=2025, **kw):
    if value == -402 and unit == '%':
        kw.setdefault('value_text', '-402.0')
    return Claim(id='C1', text=kw.pop('text', f'공시 표 원문 기준 {item}은 {value}{unit}입니다 [S13].'),
                 item=item, value=value, unit=unit, operation=operation, year=year,
                 scope='consolidated', **kw)


def run(c, sources=None):
    return judge(c, store(), CORP, YEAR, RCEPT, [SOURCE] if sources is None else sources)


@pytest.mark.parametrize('c', [
    make('영업이익', -402, '%', 'growth_rate'),
    make('당기순이익', 6482, '백만원', 'level', year=2024),
    make('당기순이익', -6715, '백만원', 'difference'),
])
def test_q08_source_display_is_reviewed_not_misrepresented_as_calculated_match(c):
    result = run(c)
    assert (result.label, result.reason_code) == ('unverifiable', 'unclear_basis')
    assert '인용 원문 S13' in result.explanation and '재계산값' in result.explanation


@pytest.mark.parametrize('c', [
    make('영업이익', -450, '%', 'growth_rate'),
    make('당기순이익', 6500, '백만원', 'level', year=2024),
    make('당기순이익', -6700, '백만원', 'difference'),
    make('영업이익', -402, '%', 'growth_rate', text='공시 표의 값으로 직접 재계산하면 -402%입니다 [S13].'),
])
def test_incorrect_numbers_and_claimed_recalculations_still_block(c):
    assert run(c).label == 'mismatch'


@pytest.mark.parametrize('source', [
    {**SOURCE, 'evidence_id': 'S99'},
    {**SOURCE, 'source_file': '20260313009999.xml'},
    {**SOURCE, 'context_key': json.dumps(dict(corp_code='other', year=YEAR, scope='consolidated', rcept_no=RCEPT))},
    {**SOURCE, 'context_key': json.dumps(dict(corp_code=CORP, year=YEAR, scope='separate', rcept_no=RCEPT))},
    {**SOURCE, 'text': SOURCE['text'].replace('제44기', '기간 미상')},
    {**SOURCE, 'text': SOURCE['text'].replace('영업이익 | -2,280 | 755 | -3,035 | -402.0',
                                             '다른항목 | -2,280 | 755 | -3,035 | -402.0')},
    {**SOURCE, 'text': SOURCE['text'].replace('증감률', '증감액')},
])
def test_unrelated_or_ambiguous_source_does_not_waive_error(source):
    assert run(make('영업이익', -402, '%', 'growth_rate'), [source]).label == 'mismatch'


def test_duplicate_sources_are_not_arbitrarily_selected():
    other = {**SOURCE, 'evidence_id': 'S14'}
    c = make('영업이익', -402, '%', 'growth_rate', text='공시 표 원문 기준 -402%입니다 [S13] [S14].')
    assert run(c, [SOURCE, other]).label == 'mismatch'


def test_original_precise_calculation_still_matches():
    c = make('영업이익', -401.9, '%', 'growth_rate', text='재계산한 영업이익 증감률은 -401.9%입니다.')
    assert run(c).label == 'match'


@pytest.mark.parametrize('header', ['구 분 | 2025년 | 2024년 | 증감액 | 증감률',
                                    '구 분 | 당기 | 전기 | 증감액 | 증감률'])
def test_explicit_years_and_current_prior_headers(header):
    source = {**SOURCE, 'text': SOURCE['text'].replace('구 분 | 제45기 | 제44기 | 증감액 | 증감률', header)}
    assert run(make('영업이익', -402, '%', 'growth_rate'), [source]).label == 'unverifiable'


def test_value_missing_in_claim_does_not_waive_mismatch():
    c = make('당기순이익', 6482, '백만원', 'level', year=2024,
             text='공시 표 원문 기준 당기순이익은 6500백만원입니다 [S13].')
    assert run(c).label == 'mismatch'


@pytest.mark.parametrize('value,expected', [('-402.0', 'warning'), ('-450.0', 'blocking')])
def test_guard_rechecks_source_display_and_real_error(value, expected):
    from sai_research_office.models import Issue, OfficeRequest, OfficeRun
    from sai_research_office.numeric_review import adjudicate

    office = OfficeRun(request=OfficeRequest(request='합성 검증', targets=[dict(
        company='가상기업', corp_code=CORP, fiscal_year=YEAR, rcept_no=RCEPT)]))
    key = office.request.targets[0].key
    text = f'공시 표 원문 기준 영업이익 증감률은 {value}%입니다.'
    office.findings[key] = [{'subtopic_id': 'profitability', 'summary': text}]
    office.evidences[key] = [SOURCE]
    issue = Issue(code='verdict_mismatch', detail='독립 검토', target_key=key, check_kind='numeric',
                  severity='blocking', numeric_check=dict(text=text, item='영업이익', value_text=value,
                  unit='%', year=YEAR, scope='consolidated', operation='growth_rate',
                  base_item='영업이익', evidence_ids=['S13']))
    result = adjudicate(office, {'issues': [issue.model_dump()]}, {key: store()})
    assert result['issues'][0]['severity'] == expected
    assert result['numeric_adjudications'][0]['confirmed_numeric_error'] == (expected == 'blocking')


def test_actual_q08_display_with_inferred_prior_period_and_plain_citation():
    c = make('당기순이익', 6482, '백만원', 'level', year=None, period='prior',
             text='당기순이익은 -233,014,526원 [S3]으로, 전기 6,482백만원의 순이익에서 적자로 전환되었습니다 [S3][S13].')
    assert run(c).label == 'unverifiable'
    assert run(c.model_copy(update={'text': c.text.replace('6,482', '6,483'), 'value':6483})).label == 'mismatch'
    assert run(c.model_copy(update={'text': c.text.replace('전기', '당기')})).label == 'mismatch'


def test_actual_q08_display_difference_with_implicit_current_year():
    c = make('당기순이익', -6715, '백만원', 'difference', year=None,
             text='당기순이익은 -233백만원으로 전기 6,482백만원 대비 6,715백만원 감소했다고 공시되어 있습니다 [S13].')
    assert run(c).label == 'unverifiable'
    assert run(c.model_copy(update={'text': c.text.replace('6,715', '6,700'), 'value':-6700})).label == 'mismatch'


@pytest.mark.parametrize('value,expected', [(6278104, 'unverifiable'), (6278105, 'mismatch')])
def test_q08_component_is_compared_with_named_source_row(value, expected):
    evidence = {**SOURCE, 'text': '(단위 : 천원)\n[표 시작]\n'
        '[표 헤더] 구 분 | 제 45(당) 기 | 제 44(전) 기\n'
        '보험차익(*) | - | 6,278,104\n합 계 | 789,612 | 7,944,612\n[표 끝]'}
    c = make('기타수익', value, '천원', 'level', year=None, period='prior',
             text=f'기타수익이 전기 보험차익 {value:,}천원이 당기에 없어지면서 크게 줄었습니다 [S13].')
    accounts = AccountStore(fetch=FakeFetch([row('IS', 'dart_OtherGains', '기타수익', 789612000, 7944611773)]))
    verdict = judge(c, accounts, CORP, YEAR, RCEPT, [evidence])
    assert verdict.label == expected
    if expected == 'unverifiable': assert '구성 항목' in verdict.explanation


def test_actual_q08_two_attributed_values_are_distinguished():
    text = '영업이익 증감률은 회사 문장 기재값 -402.0%와 재계산값 -401.9%가 차이 나므로, 이 차이의 원인은 확인이 필요합니다.'
    source_claim = make('영업이익', -402, '%', 'growth_rate', text=text)
    calculated_claim = make('영업이익', -401.9, '%', 'growth_rate', text=text, value_text='-401.9')
    result = run(source_claim)
    assert (result.label, result.reason_code) == ('unverifiable', 'unclear_basis')
    assert '인용된 원문이 없어' in result.explanation
    assert run(calculated_claim).label == 'match'
    with_citation = source_claim.model_copy(update={'text':text + ' [S13]'})
    assert '인용 원문 S13' in run(with_citation).explanation


def test_incorrect_recalculation_is_blocked_even_when_source_value_is_correct():
    text = '영업이익 증감률은 회사 문장 기재값 -402.0%와 재계산값 -450.0%가 차이 납니다. [S13]'
    source_claim = make('영업이익', -402, '%', 'growth_rate', text=text)
    calc_claim = make('영업이익', -450, '%', 'growth_rate', text=text, value_text='-450.0')
    assert run(source_claim).label == 'mismatch'
    assert run(calc_claim).label == 'mismatch'


def test_wrong_cited_company_number_is_not_accepted():
    text = '영업이익 증감률은 회사 문장 기재값 -450.0%와 재계산값 -401.9%가 차이 납니다. [S13]'
    assert run(make('영업이익', -450, '%', 'growth_rate', text=text, value_text='-450.0')).label == 'mismatch'


def test_q08_reported_original_without_citation_is_reviewed():
    text = '근거에 나타난 영업이익 감소액 및 비율(-30.4억원, -402.0%)은 회사 문장에 기재된 그대로이며, 별도 계산하지 않았습니다.'
    assert run(make('영업이익', -402, '%', 'growth_rate', text=text)).label == 'unverifiable'


@pytest.mark.parametrize('value,expected', [(7960, 'unverifiable'), (7961, 'mismatch'), (7900, 'mismatch')])
def test_printed_change_column_is_not_blocked_as_mismatch(value, expected):
    # 원 단위 증감은 7,959백만원이지만 표는 백만원으로 반올림한 당기·전기의 차이 7,960을 적는다.
    evidence = {**SOURCE, 'text': '(단위 : 백만원)\n[표 시작]\n과 목 | 제 55(당) 기 | 제 54(당) 기 | 증 감 | 증감율\n'
        '기타손실 | 8,794 | 834 | 7,960 | 954.44%\n[표 끝]'}
    c = make('기타손실', value, '백만원', 'difference',
             text=f'기타손실({value:,}백만원 증가)의 원인은 근거에서 확인할 수 없습니다.')
    accounts = AccountStore(fetch=FakeFetch([row('IS', 'dart_OtherLosses', '기타손실', 8793600000, 834400000)]))
    assert judge(c, accounts, CORP, YEAR, RCEPT, [evidence]).label == expected
    assert judge(c, accounts, CORP, YEAR, RCEPT, []).label == 'mismatch'
