"""추가 LLM·DART 호출 없이 등록된 기업·공시로 명시적인 조사 대상을 찾는다."""
import re

from fin_research.companies import load_companies, normalize_name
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
