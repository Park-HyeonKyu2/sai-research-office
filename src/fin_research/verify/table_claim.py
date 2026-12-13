"""인용된 원문 표에서 대상·항목·기간이 모두 분명한 금액만 대조한다."""
import re
from decimal import Decimal

from fin_research.verify.accounts import find_alias, normalize_name
from fin_research.verify.numbers import UNIT_SCALE, compare, normalize_numeric_lexeme, normalize_unit
from fin_research.verify.source_basis import CELL, cited_sources, number


def _name(text):
    text = re.sub(r'\(\*[^)]*\)', '', text)
    return re.sub(r'[^가-힣A-Za-z0-9]', '', text).lower().removeprefix('주')


def _year(text, fiscal_year):
    years = {int(y) for y in re.findall(r'(?<!\d)(20\d{2})\s*년', text)}
    if re.search(r'당기(?:말)?', text):
        years.add(fiscal_year)
    if re.search(r'전기(?:말)?', text):
        years.add(fiscal_year - 1)
    return next(iter(years)) if len(years) == 1 else None


def table_claim(claim, sources, corp, fiscal_year, receipt):
    """(판정, 근거 ID, 기준 연도, 기준 금액)를 반환한다. 불명확하면 None.

    계정 자체의 수준 금액에 한정한다. 계산값·민감도·특정 변동의 의미는
    표의 숫자 일치만으로 확인할 수 없으므로 취급하지 않는다.
    """
    if (not receipt or claim.year not in (fiscal_year, fiscal_year - 1)
            or claim.scope not in ('consolidated', 'separate')
            or claim.operation != 'level'
            or claim.amount_purpose not in ('unknown', 'actual')
            or re.search(r'민감도|수정금액|수정액|오류\s*수정|(?:이자율|환율|가격).*?(?:상승|하락|변동)', claim.text)
            or normalize_unit(claim.unit) not in UNIT_SCALE):
        return None
    stated_years = {int(y) for y in re.findall(r'(?<!\d)(20\d{2})\s*년', claim.text)}
    if stated_years and stated_years != {claim.year}:
        return None
    subject = claim.subject_name
    if not subject:
        entity = re.search(r'(?:㈜|\(주\))\s*([가-힣A-Za-z0-9]+?)(?=의|은|는|이|가|\s|[,.(]|$)', claim.text)
        subject = entity.group(1) if entity else None
    subject = _name(subject or '')
    if len(subject) < 2 or subject not in _name(claim.text):
        return None
    alias = find_alias(claim.item)
    names = {normalize_name(claim.item)}
    if alias:
        names.update(alias.names)
    names = {_name(n) for n in names if n}
    # 매출과 매출액은 공시에서 같은 항목으로 사용한다.
    if names & {'매출', '매출액'}:
        names.update(('매출', '매출액'))
    try:
        value = normalize_numeric_lexeme(claim.value_text, claim.unit) if claim.value_text else Decimal(str(claim.value))
        if abs(value) != abs(Decimal(str(claim.value))):
            return None
        if claim.value < 0:
            value = -abs(value)
    except (ValueError, TypeError):
        return None

    candidates = []
    for source in cited_sources(claim, sources, corp, fiscal_year, receipt):
        text = source.get('text', '')
        unit_clauses = re.findall(r'단위\s*[:：]\s*([^\n)|]+)', text)
        units = set(re.findall(r'백만원|천원|억원|조원|만원|원', ' '.join(unit_clauses)))
        if len(units) != 1:
            continue
        scale = Decimal(UNIT_SCALE[normalize_unit(next(iter(units)))])
        # 여러 표의 표제나 단위가 섞인 조각은 표별 귀속을 추정하지 않는다.
        blocks = re.findall(r'\[표 시작\](.*?)\[표 끝\]', text, re.S)
        if len(blocks) != 1:
            continue
        headers, rows = [], []
        for line in blocks[0].splitlines():
            if '|' not in line:
                continue
            if line.startswith('[표 헤더]'):
                headers.append([v.strip() for v in line.removeprefix('[표 헤더]').split('|')])
            elif not line.startswith('['):
                rows.append([v.strip() for v in line.split('|')])
        if not headers or len({len(h) for h in headers}) != 1:
            continue
        width = len(headers[0])
        # 병합셀에 기록된 원래 값은 해당 열의 상위 헤더로만 사용한다.
        columns = []
        caption_year = _year(' '.join(re.findall(r'^\[표 설명\]\s*(.*)$', text, re.M)), fiscal_year)
        for i in range(width):
            cells = [re.sub(r'^\[병합셀\s+(.*?)\]$', r'\1', h[i]) for h in headers]
            metric = any(_name(cell) in names for cell in cells)
            year_set = {_year(cell, fiscal_year) for cell in cells} - {None}
            ambiguous = any(len(set(re.findall(r'(?<!\d)(20\d{2})\s*년', cell))) > 1 for cell in cells)
            if caption_year and year_set and year_set != {caption_year}:
                ambiguous = True
            if metric and len(year_set) <= 1 and not ambiguous:
                columns.append((i, next(iter(year_set)) if year_set else caption_year))
        matched_rows = [row for row in rows if len(row) == width and any(_name(cell) == subject for cell in row)]
        if len(matched_rows) != 1:
            continue
        for i, year in columns:
            raw = matched_rows[0][i]
            if year is not None and raw != '-' and re.fullmatch(CELL, raw):
                candidates.append((year, number(raw) * scale, source.get('evidence_id')))
    # 중복 표나 여러 후보는 동일 숫자여도 다른 범위일 수 있다.
    target = [entry for entry in candidates if entry[0] == claim.year]
    if len(target) == 1:
        year, reference, evidence = target[0]
        result = compare(value, claim.unit, reference, allow_truncation=True)
        if result:
            return result.label, evidence, year, reference
    if not target and len(candidates) == 1:
        year, reference, evidence = candidates[0]
        result = compare(value, claim.unit, reference, allow_truncation=False)
        if result and result.label == 'match':
            return 'wrong_year', evidence, year, reference
    return None
