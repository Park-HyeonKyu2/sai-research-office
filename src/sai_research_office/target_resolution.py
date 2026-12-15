"""요청 문장에서 등록 기업 또는 OpenDART 전체 기업 목록의 조사 대상을 찾는다."""
import re
import threading
import time
from bisect import bisect_right
from dataclasses import dataclass, field
from datetime import date

from fin_research.companies import load_companies, normalize_name
from fin_research.ingestion.auto_resolve import (
    choose_report,
    load_corp_codes,
)
from fin_research.ingestion.dart_client import DartClient, DartError
from .models import Target


def resolve_prompt_targets(prompt, companies=None):
    """기업·공통 사업연도·공통 기준이 명시된 요청만 확정한다. 모호하면 수동 확인을 요청한다."""
    if re.search(r'분기|반기|분기보고서',prompt):
        raise ValueError('자동 선택은 연간 사업보고서 기준입니다. 연간 요청으로 바꾸거나 분석 대상을 직접 입력하세요.')
    years=list(dict.fromkeys(int(y) for y in re.findall(r'(?<!\d)((?:19|20)\d{2})(?!\d)\s*년?',prompt)))
    if len(years)!=1:
        raise ValueError('공통 사업연도를 하나 명시해 주세요. 예: 2025년. 기업마다 연도가 다르면 직접 입력을 사용하세요.')
    scopes=[value for label,value in [('연결','consolidated'),('별도','separate')] if label in prompt]
    if len(scopes)!=1:
        raise ValueError('연결 또는 별도 중 하나의 공통 기준을 명시해 주세요. 기준이 여러 개면 직접 입력을 사용하세요.')
    text=normalize_name(prompt)
    matches=[]
    for company in companies if companies is not None else load_companies():
        name=normalize_name(company['name'])
        for hit in re.finditer(re.escape(name),text):
            matches.append((hit.start(),hit.end(),company))
    # 에코프로비엠 안의 에코프로처럼 겹쳐 있는 짧은 이름은 별도 기업으로 추가하지 않는다.
    matches=[m for m in matches if not any(n[0]<=m[0] and m[1]<=n[1] and n[1]-n[0]>m[1]-m[0] for n in matches)]
    chosen={}
    for _,_,company in sorted(matches,key=lambda m:m[0]):
        chosen.setdefault(company['corp_code'],company)
    if not chosen:
        raise ValueError('등록된 기업명을 찾지 못했습니다. 정확한 기업명을 입력하거나 분석 대상을 직접 입력하세요.')
    # 기업을 나열한 일반적인 앞부분에 미등록 이름이 섞이면 일부 기업만 조용히 선택하지 않는다.
    first_year=re.search(r'(?:19|20)\d{2}',text)
    head=text[:first_year.start()] if first_year else ''
    if any(normalize_name(c['name']) in head for c in chosen.values()):
        remainder=head
        for company in sorted(chosen.values(),key=lambda c:len(c['name']),reverse=True):
            remainder=remainder.replace(normalize_name(company['name']),'')
        remainder=re.sub(r'그리고|대해서|대하여|분석|조사|비교|기업|대한|대해|연결|별도|기준|각각|각|및|와|과|하고|이랑|랑|의|를|을|은|는|에','',remainder)
        if remainder:
            raise ValueError('기업명 또는 요청 앞부분을 명확히 확인하지 못했습니다. 등록된 기업명을 사용하거나 직접 입력하세요.')
    if len(chosen)>5:
        raise ValueError('한 번에 최대 5개 분석 대상을 지정할 수 있습니다.')
    targets=[]
    for company in chosen.values():
        report=(company.get('reports') or {}).get(str(years[0])) or {}
        receipt=report.get('rcept_no')
        if not receipt:
            raise ValueError(f"{company['name']}의 {years[0]}년 공시 설정이 없습니다. 공시를 확인한 후 직접 입력하세요.")
        targets.append(Target(company=company['name'],corp_code=company['corp_code'],fiscal_year=years[0],
                              scope=scopes[0],rcept_no=str(receipt)))
    return targets


# ─────────────────────────── 요청 문장 속 기업명 찾기 ───────────────────────────
# OpenDART 고유번호 목록에는 12만 개 기업이 있고 '석'·'연'·'실'·'명재'처럼 한두 글자 이름도 많다.
# 문장 전체에서 이름을 부분 문자열로 찾으면 '분석', '연결', '실적'이 기업으로 잡히므로,
# 이름은 단어 시작에서 시작하고 단어 끝(또는 조사·요청 명사 바로 앞)에서 끝날 때만 인정한다.

_LEGAL_SUFFIX = re.compile(r'\(주\)|㈜|주식회사')
_TOKEN_SPLIT = re.compile(r"[\s.,·\-_/!?'\"“”‘’()\[\]{}<>:;~…|=*#]+")

# 기업명 바로 뒤에 붙어 써도 이름이 끝난 것으로 보는 말.
# 조사는 단어 끝에 오거나 아래 명사가 이어질 때만 인정한다('에코프로' + '에이치엔'의 '에'는 조사가 아니다).
_NAME_PARTICLES = (
    '이랑', '하고', '에서', '에게', '으로', '보다', '처럼', '부터', '까지',
    '의', '와', '과', '랑', '은', '는', '이', '가', '을', '를', '에', '로', '도', '만', '및',
)
# 재무 분석 요청에서 기업명에 붙여 쓰는 명사. 바로 뒤에 다른 말이 더 붙어도 된다('한화생명재무분석해줘').
_NAME_NOUNS = (
    '관련', '재무', '실적', '분석', '기업', '회사', '사업보고서', '보고서', '매출', '영업', '수익', '주가', '주식',
    '연결', '별도', '기준',
)


def _name_ends_here(text: str, start: int, end: int) -> bool:
    """text[start:end]가 기업명 뒤에 붙은 말(조사·요청 명사)인지. 빈 문자열이면 단어가 이름에서 끝난 것이다."""
    if start >= end or text.startswith(_NAME_NOUNS, start, end):
        return True
    for particle in _NAME_PARTICLES:
        if text.startswith(particle, start, end):
            after = start + len(particle)
            if after == end or text.startswith(_NAME_NOUNS, after, end):
                return True
    return False

# 요청 문장에 흔한 일반 명사. 같은 이름의 법인이 있어도(예: '문화', '경영', '미래') 기업으로 보지 않는다.
_GENERIC_WORDS = frozenset(normalize_name(word) for word in '''
연결 별도 기준 재무 분석 실적 비교 기업 회사 보고서 사업보고서 수익성 매출 매출액 이익 영업이익 순이익 당기순이익
현금 현금흐름 재무상태 재무제표 부채 자산 자본 주가 주식 투자 전망 요약 정리 조사 검토 평가 분기 반기 연간 올해
작년 최근 지난해 성장 성장성 안정성 유동성 활동성 효율성 배당 리스크 위험 주석 감사 감사의견 손익 원인 변동 추이
비율 지표 현황 내용 항목 중점 중심 결과 상태 구조 수준 대비 증가 감소 문화 경영 사업 전략 미래 가치 기술 시장
산업 업종 경쟁 경쟁사 소송 우발채무 지급보증 담보 약정 영업활동 차입금 이자 금융 비용 원가 마진 연구개발 설비투자
인수 합병 계열사 자회사 지배구조 주주 지분 경영진 원문 본문 숫자 설명 근거 계산 산식
'''.split())

# 공시상 이름과 다르게 부르는 대표 상장사. 값은 OpenDART 공시 이름이다.
_NAME_ALIASES = {
    '네이버': 'NAVER',
    '현대차': '현대자동차',
    '기아차': '기아',
    '삼전': '삼성전자',
    '하이닉스': 'SK하이닉스',
    '포스코홀딩스': 'POSCO홀딩스',
    '카뱅': '카카오뱅크',
}

_MIN_NAME_LENGTH = 2
_MAX_COMPANIES = 5
_MAX_SIMILAR = 8
_YEAR_PATTERN = re.compile(r'(?<!\d)((?:19|20)\d{2})(?!\d)')
_CODE_PATTERN = re.compile(r'(?<!\d)(\d{8}|\d{6})(?!\d)')


def _prompt_tokens(prompt: str) -> tuple[str, list[tuple[int, int]]]:
    """(띄어쓰기·구두점을 뺀 정규화 문장, 그 문장에서 각 단어의 시작·끝 위치)."""
    text = _LEGAL_SUFFIX.sub(' ', prompt or '')
    parts, spans, position = [], [], 0
    for raw in _TOKEN_SPLIT.split(text):
        token = normalize_name(raw)
        if token:
            parts.append(token)
            spans.append((position, position + len(token)))
            position += len(token)
    return ''.join(parts), spans


def find_name_mentions(prompt: str, names) -> list[tuple[int, int, str]]:
    """요청에서 단어 경계에 맞게 쓰인 이름을 앞에서부터 찾는다. 같은 자리에서는 가장 긴 이름을 쓴다.

    names는 정규화한 이름의 집합(또는 dict)이다. 'LG 에너지솔루션'처럼 띄어 쓴 이름도 찾는다.
    돌려주는 값: (정규화 문장에서의 시작, 끝, 정규화 이름).
    """
    text, spans = _prompt_tokens(prompt)
    if not text or not names:
        return []
    longest = min(max(map(len, names)), 80)
    starts = [start for start, _ in spans]
    found, next_free = [], 0
    for start, _ in spans:
        if start < next_free:
            continue
        for end in range(min(len(text), start + longest), start + _MIN_NAME_LENGTH - 1, -1):
            key = text[start:end]
            if key not in names or key in _GENERIC_WORDS:
                continue
            token_end = spans[bisect_right(starts, end - 1) - 1][1]
            # '연'+'결', '실'+'적'처럼 단어 중간에서 끝나는 이름은 버린다. '한화생명의', '삼성전자재무'는 인정한다.
            if not _name_ends_here(text, end, token_end):
                continue
            found.append((start, end, key))
            next_free = end
            break
    return found


def names_clearly_mentioned(prompt: str, names) -> bool:
    """등록 기업 이름이 다른 기업명의 일부가 아니라 하나의 이름으로 쓰였는지 확인한다.

    예: '에코프로에이치엔'에 들어 있는 '에코프로'는 등록 기업 '에코프로'로 보지 않는다.
    """
    wanted = {normalize_name(name) for name in names if name}
    if not wanted:
        return False
    return wanted <= {key for _, _, key in find_name_mentions(prompt, wanted)}


# ─────────────────────────── OpenDART 전체 기업 목록 ───────────────────────────

@dataclass
class _CorpIndex:
    corps: list
    by_name: dict = field(default_factory=dict)   # 정규화 이름(별칭 포함) → [CorpInfo]
    listed: list = field(default_factory=list)    # (정규화 이름, CorpInfo) 상장사만
    by_code: dict = field(default_factory=dict)   # 고유번호·종목코드 → [CorpInfo]


def _build_index(corps) -> _CorpIndex:
    index = _CorpIndex(list(corps))
    for corp in index.corps:
        name = normalize_name(corp.corp_name)
        if name:
            index.by_name.setdefault(name, []).append(corp)
            if corp.is_listed:
                index.listed.append((name, corp))
        index.by_code.setdefault(corp.corp_code, []).append(corp)
        if corp.stock_code.strip():
            index.by_code.setdefault(corp.stock_code.strip(), []).append(corp)
    for alias, official in _NAME_ALIASES.items():
        targets = [corp for corp in index.by_name.get(normalize_name(official), []) if corp.is_listed]
        if targets:
            key = normalize_name(alias)
            index.by_name[key] = targets + [c for c in index.by_name.get(key, []) if c not in targets]
    return index


_CORP_CACHE: dict = {}
_CORP_CACHE_LOCK = threading.Lock()
_CORP_CACHE_MAX_AGE = 30 * 86_400  # load_corp_codes 기본값과 같다


def _opendart_index(client) -> _CorpIndex:
    """고유번호 목록(약 30MB)을 요청마다 다시 읽지 않도록 서버 프로세스 안에 색인을 둔다."""
    from fin_research.api.company_resolver import CORP_CODE_CACHE
    with _CORP_CACHE_LOCK:
        try:
            stat = CORP_CODE_CACHE.stat()
            key = (str(CORP_CODE_CACHE), stat.st_mtime_ns, stat.st_size)
            fresh = time.time() - stat.st_mtime < _CORP_CACHE_MAX_AGE
        except OSError:
            key, fresh = None, False
        if fresh and _CORP_CACHE.get('key') == key:
            return _CORP_CACHE['index']
        index = _build_index(load_corp_codes(client, CORP_CODE_CACHE))
        stat = CORP_CODE_CACHE.stat()
        _CORP_CACHE.update(key=(str(CORP_CODE_CACHE), stat.st_mtime_ns, stat.st_size), index=index)
        return index


def _narrow_same_name(corps: list) -> list:
    """같은 이름의 법인들 중 상장사가 있으면 상장사만 남긴다. 그래도 여럿이면 사업보고서로 가린다."""
    unique = list({corp.corp_code: corp for corp in corps}.values())
    listed = [corp for corp in unique if corp.is_listed]
    return listed or unique


def _same_name_error(name: str, corps: list) -> ValueError:
    codes = ', '.join(f'{corp.corp_name}({corp.corp_code})' for corp in corps[:_MAX_SIMILAR])
    return ValueError(f"OpenDART에 '{name}'과(와) 이름이 같은 기업이 {len(corps)}곳 있습니다: {codes}. "
                      '요청에 기업 고유번호(8자리)나 종목코드(6자리)를 함께 적어 주세요.')


def _strip_followers(token: str) -> str:
    """'하이닉스의', '현대재무분석해줘'처럼 붙여 쓴 말에서 기업명으로 보이는 앞부분만 남긴다."""
    for position in range(_MIN_NAME_LENGTH, len(token)):
        if _name_ends_here(token, position, len(token)):
            return token[:position]
    return token


def _similar_listed(prompt: str, index: _CorpIndex) -> tuple[str, list]:
    """정확한 이름이 없을 때 '하이닉스' → SK하이닉스처럼 이름 일부로 상장사를 찾는다. (찾은 말, 후보)"""
    text, spans = _prompt_tokens(prompt)
    for start, end in spans:
        stem = _strip_followers(text[start:end])
        if len(stem) < _MIN_NAME_LENGTH or stem in _GENERIC_WORDS or stem[0].isdigit():
            continue
        candidates = list({corp.corp_code: corp for name, corp in index.listed if stem in name}.values())
        if candidates:
            # 이름이 그 말로 시작하는 회사, 이름이 짧은 회사를 앞에 둔다.
            candidates.sort(key=lambda corp: (not normalize_name(corp.corp_name).startswith(stem),
                                              len(corp.corp_name), corp.corp_name))
            return stem, candidates
    return '', []


def find_dart_corps(prompt: str, index: _CorpIndex) -> tuple[list[tuple[str, list]], str]:
    """요청에서 OpenDART 기업을 찾는다. ([(요청에 쓴 이름, 같은 이름의 후보 법인들)], 화면 안내).

    후보가 둘 이상인 묶음은 호출한 쪽이 사업보고서 제출 여부로 가린다. 하나도 못 찾으면 ValueError.
    """
    matches = []  # (위치, 이름, 후보 법인들, 약한 이름인지)
    for start, _, key in find_name_mentions(prompt, index.by_name):
        corps = index.by_name[key]
        weak = len(key) <= 3 and not any(corp.is_listed for corp in corps)
        matches.append((start, key, _narrow_same_name(corps), weak))
    for code in dict.fromkeys(_CODE_PATTERN.findall(prompt)):
        if code in index.by_code:
            matches.append((-1, code, _narrow_same_name(index.by_code[code]), False))
    # 상장사나 긴 이름을 찾았으면, 문장 속 일반 단어와 겹친 짧은 비상장 법인명(예: '대영', '동해')은 버린다.
    if any(not weak for *_, weak in matches):
        matches = [m for m in matches if not m[3]]
    groups, seen = [], set()
    for _, key, corps, _ in sorted(matches, key=lambda m: m[0]):
        codes = frozenset(corp.corp_code for corp in corps)
        if codes & seen:
            continue
        seen |= codes
        groups.append((key, corps))
    if groups:
        if len(groups) > _MAX_COMPANIES:
            raise ValueError(f'한 번에 최대 {_MAX_COMPANIES}개 기업까지 자동으로 찾을 수 있습니다.')
        return groups, ''

    stem, similar = _similar_listed(prompt, index)
    if len(similar) == 1:
        corp = similar[0]
        return [(stem, [corp])], f"'{stem}'과(와) 이름이 가장 가까운 상장사 {corp.corp_name}(으)로 채웠어요."
    if similar:
        names = ', '.join(corp.corp_name for corp in similar[:_MAX_SIMILAR])
        more = f' 외 {len(similar) - _MAX_SIMILAR}곳' if len(similar) > _MAX_SIMILAR else ''
        raise ValueError(f"'{stem}'이(가) 들어간 상장사가 여러 곳입니다: {names}{more}. 정확한 기업명을 입력해 주세요.")
    raise ValueError('OpenDART에서 기업명을 찾지 못했습니다. 공시에 등록된 정확한 기업명이나 종목코드를 입력해 주세요.')


def _business_report(client, corp, year):
    """(사업연도, 사업보고서 또는 None, 조회 오류). 연도가 없으면 직전 사업연도부터 5년을 거슬러 찾는다."""
    today = date.today()
    if year is None:
        # 당해 사업연도는 아직 공시되지 않았을 수 있으므로 직전 사업연도부터 찾는다.
        years = range(today.year - 1, max(today.year - 6, 1998), -1)
    elif 1999 <= year <= today.year:
        years = [year]
    else:
        return year, None, ''
    for candidate in years:
        try:
            reports = client.search_business_reports(
                corp.corp_code, candidate, f'{candidate + 1}-01-01', f'{candidate + 1}-12-31')
        except DartError as exc:
            return year, None, str(exc)
        if reports:
            report, _ = choose_report(reports)
            return candidate, report, ''
    return year, None, ''


@dataclass
class DartTargets:
    """OpenDART에서 찾은 조사 대상. found는 기업을 하나라도 찾았는지다."""
    targets: list = field(default_factory=list)
    suggestions: list = field(default_factory=list)
    assumed: list = field(default_factory=list)
    message: str = ''
    note: str = ''

    @property
    def found(self) -> bool:
        return bool(self.suggestions)


def resolve_dart_prompt_targets(prompt, *, client=None, load_corps=None) -> DartTargets:
    """DB 등록 여부와 관계없이 OpenDART 기업목록·사업보고서에서 요청 대상을 찾는다.

    기업명 매칭은 내려받아 둔 고유번호 목록으로 하고, OpenDART API는 사업보고서 접수번호 조회에만 쓴다.
    연도·기준이 요청에 없으면 최근 사업보고서와 연결 기준으로 채우고 assumed에 적는다(사람이 화면에서 확인).
    """
    if re.search(r'분기|반기|분기보고서', prompt):
        raise ValueError('자동 선택은 연간 사업보고서 기준입니다. 연간 요청으로 바꾸거나 분석 대상을 직접 입력하세요.')

    years = list(dict.fromkeys(int(y) for y in _YEAR_PATTERN.findall(prompt)))
    if len(years) > 1:
        raise ValueError('한 번에 공통 사업연도 하나만 자동 선택할 수 있습니다. 기업별 연도가 다르면 직접 입력하세요.')
    scopes = [value for label, value in [('연결', 'consolidated'), ('별도', 'separate')] if label in prompt]
    if len(scopes) > 1:
        raise ValueError('연결 또는 별도 중 공통 기준 하나를 지정해 주세요.')

    client = client or DartClient.from_environment()
    index = _build_index(load_corps()) if load_corps is not None else _opendart_index(client)
    groups, note = find_dart_corps(prompt, index)

    result = DartTargets(note=note)
    report_lookup_error = ''
    requested_year = years[0] if years else None
    for name, candidates in groups:
        found = [(corp, *_business_report(client, corp, requested_year)) for corp in candidates]
        if len(found) > 1:
            # 합병·상장폐지 전 법인처럼 이름이 같은 곳이 남아 있으면, 그 사업연도 사업보고서를 낸 곳만 남긴다.
            filed = [item for item in found if item[2] is not None]
            if len(filed) != 1:
                raise _same_name_error(name, candidates)
            found = filed
        corp, year, report, error = found[0]
        report_lookup_error = report_lookup_error or error
        if requested_year is None and year is not None and 'fiscal_year' not in result.assumed:
            result.assumed.append('fiscal_year')

        suggestion = {'company': corp.corp_name, 'corp_code': corp.corp_code,
                      'scope': scopes[0] if len(scopes) == 1 else 'consolidated'}
        if year is not None:
            suggestion['fiscal_year'] = year
        if report is not None:
            suggestion['rcept_no'] = str(report.rcept_no)
        result.suggestions.append(suggestion)
        # 이름 일부로 추정한 기업은 확정하지 않고 사람이 확인하게 둔다.
        if report is not None and year is not None and len(scopes) == 1 and not note:
            result.targets.append(Target(company=corp.corp_name, corp_code=corp.corp_code,
                                         fiscal_year=year, scope=scopes[0], rcept_no=str(report.rcept_no)))

    if len(scopes) != 1:
        result.assumed.append('scope')
    if result.targets and len(result.targets) == len(result.suggestions):
        result.message = 'OpenDART에서 기업과 사업보고서를 확인했습니다. 분석 조건을 확인해 주세요.'
        return result
    result.targets = []
    if report_lookup_error:
        result.message = f'기업은 OpenDART에서 찾았지만 사업보고서 조회에 실패했습니다. {report_lookup_error}'
    elif any('rcept_no' not in item for item in result.suggestions):
        missing = next(item for item in result.suggestions if 'rcept_no' not in item)
        when = f"{missing['fiscal_year']}년" if 'fiscal_year' in missing else '최근 5년'
        result.message = (f"{missing['company']}의 {when} 사업보고서를 OpenDART에서 찾지 못했습니다. "
                          '사업연도를 확인하거나 공시 접수번호를 직접 입력해 주세요.')
    else:
        result.message = 'OpenDART 기업·공시를 찾았습니다. 제안된 연도와 기준을 확인해 주세요.'
    return result
