"""표제 분리와 부분 매출을 전체 계정에 비교한 사례의 회귀 검사."""
from langchain_text_splitters import RecursiveCharacterTextSplitter

from fin_research.ingestion.xml_layout import split_layout_chunks
from fin_research.verify.nodes.verify_claim import judge
from fin_research.verify.state import Claim
from test_verify_claim import FakeFetch, row, CORP, YEAR
from fin_research.verify.accounts import AccountStore
import json
from fin_research.retrieval.original_period import add_original_period
from fin_research.retrieval.search_target import SearchTarget


def test_period_header_follows_only_the_next_table():
    splitter = RecursiveCharacterTextSplitter(chunk_size=400, chunk_overlap=0)
    text = ('[표 시작]\n(당기말) | (단위: 천원)\n[표 끝]\n'
            '[표 시작]\n[표 헤더] 회사명 | 매출\n㈜인콘 | 50,820,522\n[표 끝]\n'
            '[표 시작]\n(전기말) | (단위: 천원)\n[표 끝]\n'
            '[표 시작]\n[표 헤더] 회사명 | 매출\n㈜인콘 | 49,117,721\n[표 끝]\n'
            '[표 시작]\n[표 헤더] 항목 | 금액\n기타 | 123\n[표 끝]')
    chunks = split_layout_chunks(text, '[검색 문맥]', 400, 0, splitter)
    current = next(c['text'] for c in chunks if '50,820,522' in c['text'])
    prior = next(c['text'] for c in chunks if '49,117,721' in c['text'])
    other = next(c['text'] for c in chunks if '기타 | 123' in c['text'])
    assert '[표 설명] (당기말)' in current and '(전기말)' not in current
    assert '[표 설명] (전기말)' in prior and '(당기말)' not in prior
    assert '[표 설명] (전기말)' not in other


def test_part_or_subsidiary_amount_is_not_compared_with_total_revenue():
    store = AccountStore(fetch=FakeFetch([row('IS', 'ifrs-full_Revenue', '매출액', 87_311_777_137)]))
    for text in ('ICT 사업의 2025년 매출액은 50,821백만원입니다.',
                 '㈜인콘의 2025년 매출은 49,117,721천원입니다.'):
        claim = Claim(id='C1', item='매출액', text=text, value=50821, unit='백만원', year=YEAR, scope='consolidated')
        result = judge(claim, store, CORP, YEAR)
        assert (result.label, result.reason_code) == ('unverifiable', 'unclear_basis')


def test_total_revenue_mismatch_is_still_detected():
    store = AccountStore(fetch=FakeFetch([row('IS', 'ifrs-full_Revenue', '매출액', 87_311_777_137)]))
    claim = Claim(id='C1', item='매출액', text='연결 매출액은 50,821백만원입니다.', value=50821,
                  unit='백만원', year=YEAR, scope='consolidated')
    assert judge(claim, store, CORP, YEAR).label == 'mismatch'


def test_cited_prior_year_subsidiary_table_blocks_wrong_year():
    store = AccountStore(fetch=FakeFetch([row('IS', 'ifrs-full_Revenue', '매출액', 87_311_777_137)]))
    claim = Claim(id='C1', item='매출액', text='㈜인콘의 2025년 매출은 49,117,721천원입니다 [S32].',
                  value=49117721, unit='천원', year=YEAR, scope='consolidated')
    source = {'evidence_id': 'S32', 'context_key': json.dumps({'corp_code': CORP, 'year': YEAR,
              'scope': 'consolidated', 'rcept_no': 'receipt'}), 'text':
              '(단위: 천원)\n[표 설명] (전기말)\n[표 시작]\n[표 헤더] 회사명 | 자산총액 | 매출\n'
              '㈜인콘(*1) | 82,656,433 | 49,117,721\n[표 끝]'}
    result = judge(claim, store, CORP, YEAR, 'receipt', [source])
    assert result.label == 'mismatch' and '2024년' in result.explanation
    assert judge(claim.model_copy(update={'year': 2024}), store, CORP, YEAR, 'receipt', [source]).label == 'unverifiable'
    assert judge(claim, store, CORP, YEAR, 'receipt', [{**source, 'text': source['text'].replace('[표 설명] (전기말)', '')}]).label == 'unverifiable'
    assert judge(claim, store, CORP, YEAR, 'receipt', [{**source, 'text': source['text'].replace('㈜인콘(*1)', '㈜다른회사')}]).label == 'unverifiable'
    assert judge(claim, store, CORP, YEAR, 'other', [source]).label == 'unverifiable'


def test_existing_chunk_recovers_period_from_matching_original_only():
    target = SearchTarget('00255105', 2025, 'consolidated', '20260323000803')
    page = '00255105_2025_consolidated_xml_0005'
    path = '/DOCUMENT[1]/BODY[1]/P[2]'
    source = '20260323000803_00761.xml'
    header = '[표 헤더] 회사명 | 자산총액 | 매출'
    row_text = '㈜인콘(*1) | 82,656,433 | 49,117,721'
    prior = f'[표 시작]\n{header}\n{row_text}\n[표 끝]'
    document = {'page_id': page, 'source_file': source, 'source_xpath': path, 'fiscal_year': 2025,
                'statement_scope': 'consolidated', 'text':
                '[표 시작]\n(당기말) | (단위: 천원)\n[표 끝]\n'
                '[표 시작]\n[표 헤더] 회사명 | 자산총액 | 매출\n㈜인콘(*1) | 82,021,769 | 50,820,522\n[표 끝]\n'
                '[표 시작]\n(전기말) | (단위: 천원)\n[표 끝]\n' + prior}
    chunk = {'chunk_id': page + '_10', 'source_file': source, 'source_xpath': path,
             'text': '(단위: 천원)\n' + prior}
    enriched = add_original_period(chunk, [document], target)
    assert '[표 설명] (전기말)' in enriched['text']
    assert '[표 설명]' not in chunk['text']
    assert add_original_period(chunk, [{**document, 'source_xpath': '/other'}], target) == chunk
    assert add_original_period(chunk, [{**document, 'text': document['text'] + '\n' + prior}], target) == chunk
    claim = Claim(id='C1', item='매출액', text='㈜인콘의 2025년 매출은 49,117,721천원입니다 [S32].',
                  value=49117721, unit='천원', year=2025, scope='consolidated')
    evidence = {**enriched, 'evidence_id': 'S32', 'context_key': json.dumps({'corp_code': target.corp_code,
                'year': 2025, 'scope': 'consolidated', 'rcept_no': target.rcept_no})}
    store = AccountStore(fetch=FakeFetch([row('IS', 'ifrs-full_Revenue', '매출액', 87_311_777_137)]))
    assert judge(claim, store, target.corp_code, 2025, target.rcept_no, [evidence]).label == 'mismatch'
