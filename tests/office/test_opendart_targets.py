"""미등록 기업을 OpenDART 기업목록·공시검색으로 찾는 조건 미리보기를 외부 연결 없이 검사한다.

실제 고유번호 목록(약 12만 개)에는 '석'·'연'·'실'·'명재'처럼 한두 글자 법인명이 있어
'분석', '연결', '실적' 같은 단어가 기업으로 잡히지 않는지가 핵심이다.
"""
from datetime import date

import pytest
from fastapi.testclient import TestClient

from fin_research.ingestion.auto_resolve import CorpInfo
from fin_research.ingestion.dart_client import DartError, ReportCandidate
from sai_research_office import target_resolution
from sai_research_office.api import create_app
from sai_research_office.service import OfficeService
from sai_research_office.store import RunStore
from sai_research_office.target_resolution import (
    find_name_mentions,
    names_clearly_mentioned,
    resolve_dart_prompt_targets,
)

LAST_YEAR = date.today().year - 1

CORPS = [
    CorpInfo('00113058', '한화생명', '088350'),
    CorpInfo('90000001', '석', ''),
    CorpInfo('90000002', '연', ''),
    CorpInfo('90000003', '실', ''),
    CorpInfo('90000004', '명재', ''),
    CorpInfo('90000005', '문화', ''),
    CorpInfo('90000006', '대영', ''),
    CorpInfo('90000007', '대영', ''),
    CorpInfo('00266961', 'NAVER', '035420'),
    CorpInfo('00164779', 'SK하이닉스', '000660'),
    CorpInfo('00918444', '카카오', ''),
    CorpInfo('00258801', '카카오', '035720'),
    CorpInfo('00126229', '삼성물산', '028260'),
    CorpInfo('00149655', '삼성물산', '000830'),  # 합병 전 법인. 같은 이름의 상장 이력이 남아 있다.
    CorpInfo('00536541', '에코프로', '086520'),
    CorpInfo('01279227', '에코프로에이치엔', '383310'),
    CorpInfo('00579999', '고영', '098460'),
    CorpInfo('00164478', '현대건설', '000720'),
    CorpInfo('00145880', '현대제철', '004020'),
    CorpInfo('01515323', 'LG에너지솔루션', '373220'),
]
# 사업보고서를 낸 법인과 접수번호. 합병 전 삼성물산(00149655)은 없다.
FILED = {code: f'{LAST_YEAR + 1}0310{index:06d}' for index, code in enumerate(
    ['00113058', '00266961', '00164779', '00258801', '00126229', '00536541', '01279227', '00579999', '01515323'])}


class FakeDart:
    """OpenDART 공시검색 대신 쓰는 가짜. 호출을 기록한다."""

    def __init__(self, fail=False):
        self.calls, self.fail = [], fail

    def search_business_reports(self, corp_code, fiscal_year, start, end):
        self.calls.append((corp_code, fiscal_year))
        if self.fail:
            raise DartError('OpenDART API 네트워크 요청에 실패했습니다.')
        if corp_code in FILED and fiscal_year in (LAST_YEAR, 2025):
            receipt = FILED[corp_code] if fiscal_year == LAST_YEAR else f'20260310{FILED[corp_code][-6:]}'
            return [ReportCandidate('', corp_code, fiscal_year, f'사업보고서 ({fiscal_year}.12)', receipt, '', '', '')]
        return []


def lookup(prompt, client=None):
    return resolve_dart_prompt_targets(prompt, client=client or FakeDart(), load_corps=lambda: CORPS)


@pytest.mark.parametrize('prompt,company', [
    ('한화생명 재무 분석해줘', '한화생명'),
    ('한화생명재무분석해줘', '한화생명'),
    ('(주)한화생명의 수익성 분석', '한화생명'),
    ('한화생명 기업 재무 분석해줘', '한화생명'),
    ('088350 재무 분석', '한화생명'),
    ('네이버 재무 분석해줘', 'NAVER'),
    ('하이닉스의 실적', 'SK하이닉스'),
    ('LG 에너지솔루션의 실적', 'LG에너지솔루션'),
    ('카카오 실적', '카카오'),
    ('기업 문화도 같이 보고 한화생명 수익성 분석', '한화생명'),
])
def test_dart_lookup_finds_the_company_and_not_words_inside_the_request(prompt, company):
    result = lookup(prompt)
    assert [item['company'] for item in result.suggestions] == [company]
    assert result.suggestions[0]['fiscal_year'] == LAST_YEAR and result.suggestions[0]['rcept_no']
    assert result.assumed == ['fiscal_year', 'scope'], 'assumed items are listed once'


def test_one_letter_company_names_never_match_inside_words():
    # '분석'의 석, '연결'의 연, '실적'의 실은 기업이 아니다.
    with pytest.raises(ValueError, match='찾지 못했습니다'):
        lookup('없는기업의 2025년 연결 실적')
    assert find_name_mentions('한화생명 재무 분석해줘', {'석', '명재', '한화생명'}) == [(0, 4, '한화생명')]


def test_explicit_year_and_scope_make_a_ready_target_from_opendart():
    client = FakeDart()
    result = lookup('한화생명의 2025년 연결 기준 수익성과 재무 상태를 분석해줘.', client)
    assert [(t.company, t.corp_code, t.fiscal_year, t.scope) for t in result.targets] == [
        ('한화생명', '00113058', 2025, 'consolidated')]
    assert result.assumed == [] and client.calls == [('00113058', 2025)]


def test_same_name_companies_are_told_apart_by_the_business_report():
    result = lookup('삼성물산 2025년 별도 실적')
    assert [(t.company, t.corp_code, t.scope) for t in result.targets] == [('삼성물산', '00126229', 'separate')]
    with pytest.raises(ValueError, match='고유번호'):
        lookup('대영 실적')  # 둘 다 사업보고서가 없어 가릴 수 없으면 고유번호를 묻는다.


def test_partial_name_is_only_suggested_and_ambiguous_partial_names_are_listed():
    result = lookup('에이치엔 2025년 연결 실적')
    assert result.targets == [] and result.suggestions[0]['company'] == '에코프로에이치엔'
    assert '에코프로에이치엔' in result.note
    with pytest.raises(ValueError, match='현대건설, 현대제철'):
        lookup('현대 재무 분석해줘')


def test_missing_report_and_lookup_failures_are_explained():
    result = lookup('한화생명 2019년 연결 실적')
    assert result.targets == [] and 'rcept_no' not in result.suggestions[0]
    assert '2019년 사업보고서' in result.message
    result = lookup('한화생명 실적', FakeDart(fail=True))
    assert result.targets == [] and '사업보고서 조회에 실패' in result.message


def test_registered_names_must_be_a_whole_name_in_the_request():
    assert names_clearly_mentioned('에코프로와 에코프로비엠의 2025년 연결 실적을 비교해줘.', ['에코프로', '에코프로비엠'])
    assert names_clearly_mentioned('JYP Ent.의 2025년 연결 실적', ['JYP Ent.'])
    assert not names_clearly_mentioned('2025년 에코프로에이치엔 연결 실적', ['에코프로'])


class Recorder:
    def __init__(self, client=None):
        self.prompts, self.client = [], client or FakeDart()

    def __call__(self, prompt):
        self.prompts.append(prompt)
        return lookup(prompt, self.client)


def test_resolve_endpoint_uses_opendart_only_when_the_registry_cannot_answer(tmp_path):
    dart = Recorder()
    service = OfficeService(RunStore(tmp_path))
    with TestClient(create_app(service=service, dart_targets=dart)) as client:
        result = client.post('/api/office/targets/resolve', json={'request': '고영의 2025년 연결 실적'}).json()
        assert result['status'] == 'ready' and result['source'] == 'db' and dart.prompts == []

        result = client.post('/api/office/targets/resolve', json={'request': '한화생명의 2025년 연결 실적'}).json()
        assert result['status'] == 'ready' and result['source'] == 'opendart'
        assert result['targets'][0]['company'] == '한화생명' and result['targets'][0]['rcept_no'].startswith('2026')

        result = client.post('/api/office/targets/resolve', json={'request': '네이버 재무 분석해줘'}).json()
        assert result['status'] == 'needs_input' and result['source'] == 'opendart'
        assert result['suggestions'][0]['company'] == 'NAVER' and result['assumed'] == ['fiscal_year', 'scope']

        # 등록 기업 '에코프로'가 더 긴 기업명의 일부로만 맞으면 OpenDART의 정확한 기업을 쓴다.
        for prompt in ('에코프로에이치엔의 2025년 연결 실적', '2025년 에코프로에이치엔 연결 실적'):
            result = client.post('/api/office/targets/resolve', json={'request': prompt}).json()
            assert result['source'] == 'opendart' and result['targets'][0]['company'] == '에코프로에이치엔', prompt

        result = client.post('/api/office/targets/resolve', json={'request': '없는기업의 2025년 연결 실적'}).json()
        assert result == {'status': 'needs_input', 'source': 'opendart', 'targets': [], 'suggestions': [], 'assumed': [],
                          'message': 'OpenDART에서 기업명을 찾지 못했습니다. 공시에 등록된 정확한 기업명이나 종목코드를 입력해 주세요.'}
        assert service.store.list_runs() == []


def test_resolve_endpoint_shows_opendart_errors_and_keeps_registry_candidates(tmp_path):
    def no_key(prompt):
        raise DartError('DART_API_KEY가 비어 있습니다. .env 설정을 확인하세요.')

    with TestClient(create_app(service=OfficeService(RunStore(tmp_path)), dart_targets=no_key)) as client:
        result = client.post('/api/office/targets/resolve', json={'request': '한화생명 재무 분석'}).json()
        assert result['status'] == 'needs_input' and result['suggestions'] == []
        assert 'DART_API_KEY' in result['message']
        # OpenDART를 못 써도 등록 목록에서 찾은 후보는 사람이 확인하도록 남긴다.
        result = client.post('/api/office/targets/resolve', json={'request': '2025년 에코프로에이치엔 연결 실적'}).json()
        assert result['source'] == 'db' and result['targets'][0]['company'] == '에코프로'


def test_corp_code_list_is_parsed_once_per_file(tmp_path, monkeypatch):
    from fin_research.api import company_resolver
    cache = tmp_path / 'CORPCODE.xml'
    cache.write_text('<result></result>', encoding='utf-8')
    monkeypatch.setattr(company_resolver, 'CORP_CODE_CACHE', cache)
    monkeypatch.setattr(target_resolution, '_CORP_CACHE', {})
    loads = []
    monkeypatch.setattr(target_resolution, 'load_corp_codes', lambda client, path: loads.append(path) or CORPS)
    first = target_resolution._opendart_index(FakeDart())
    assert target_resolution._opendart_index(FakeDart()) is first and loads == [cache]
