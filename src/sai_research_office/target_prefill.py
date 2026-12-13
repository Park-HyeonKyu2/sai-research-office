"""분석 조건 화면을 미리 채우기 위한 느슨한 대상 찾기.

실행 대상을 확정하는 일은 target_resolution.resolve_prompt_targets만 한다. 이 모듈은 요청 문장에
연도나 연결·별도 기준이 빠져 확정할 수 없을 때도, 등록된 기업을 찾아 조건 화면의 칸을 채울 후보만 만든다.
사람이 화면에서 확인하고 "조건 확정하고 분석 시작"을 눌러야 실행이 만들어진다.
"""
import re

from fin_research.companies import load_companies, normalize_name


def suggest_prompt_targets(prompt: str, companies=None, limit: int = 5) -> tuple[list[dict], list[str]]:
    """(후보 목록, 요청에 없어 가정한 항목)을 돌려준다. 가정 항목은 'fiscal_year'·'scope'."""
    text = normalize_name(prompt)
    pool = companies if companies is not None else load_companies()
    matches = []
    for company in pool:
        name = normalize_name(company['name'])
        for hit in re.finditer(re.escape(name), text):
            matches.append((hit.start(), hit.end(), company))
    # 에코프로비엠 안의 에코프로처럼 더 긴 이름에 포함된 짧은 이름은 따로 세지 않는다.
    matches = [m for m in matches if not any(n[0] <= m[0] and m[1] <= n[1] and n[1] - n[0] > m[1] - m[0] for n in matches)]
    chosen: dict[str, dict] = {}
    for _, _, company in sorted(matches, key=lambda m: m[0]):
        chosen.setdefault(company['corp_code'], company)
    years = list(dict.fromkeys(int(y) for y in re.findall(r'(?<!\d)((?:19|20)\d{2})(?!\d)', prompt)))
    scopes = [value for label, value in (('연결', 'consolidated'), ('별도', 'separate')) if label in prompt]
    suggestions, assumed = [], []
    for company in list(chosen.values())[:limit]:
        reports = company.get('reports') or {}
        suggestion = {'company': company['name'], 'corp_code': company['corp_code']}
        year = years[0] if len(years) == 1 else None
        if not years:
            # 요청에 연도가 없으면 등록된 사업보고서 중 가장 최근 연도로 채운다.
            registered = sorted((int(y) for y in reports if str(y).isdigit()), reverse=True)
            if registered:
                year = registered[0]
                if 'fiscal_year' not in assumed:
                    assumed.append('fiscal_year')
        if year:
            suggestion['fiscal_year'] = year
            receipt = (reports.get(str(year)) or {}).get('rcept_no')
            if receipt:
                suggestion['rcept_no'] = str(receipt)
        if len(scopes) == 1:
            suggestion['scope'] = scopes[0]
        suggestions.append(suggestion)
    if suggestions and len(scopes) != 1:
        assumed.append('scope')
    return suggestions, assumed
