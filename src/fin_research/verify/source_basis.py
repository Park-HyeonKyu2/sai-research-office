"""실제로 인용된 원문의 기간·단위·표시값으로 비교 기준을 확인한다."""
import json
import re
from decimal import Decimal, ROUND_HALF_UP, ROUND_DOWN
from fin_research.verify.accounts import find_alias, normalize_name
from fin_research.verify.numbers import UNIT_SCALE, decimal_places, normalize_unit

CELL = r'(?:\([\d,]+(?:\.\d+)?\)|[−△▲+-]?[\d,]+(?:\.\d+)?|-)'


def number(text):
    """표 괄호는 음수로, 금액 칸의 대시는 0으로 읽는다."""
    text = text.strip().replace(',', '').replace('−', '-').replace('△', '-').replace('▲', '-')
    if text == '-':
        return Decimal(0)
    return -Decimal(text[1:-1]) if text.startswith('(') else Decimal(text)


def cited_sources(claim, sources, corp, year, receipt):
    """실행 장부의 대상 메타데이터와 실제 인용을 확인한다."""
    ids = set(re.findall(r'(?<![\w])S\d+(?!\w)', claim.text))
    for source in sources:
        if source.get('evidence_id') not in ids:
            continue
        try:
            context = source.get('context_key', {})
            context = json.loads(context) if isinstance(context, str) else context
        except (ValueError, TypeError):
            continue
        if not isinstance(context, dict):
            continue
        source_receipts = set(re.findall(r'(?<!\d)\d{14}(?!\d)', source.get('source_file', '')))
        if source_receipts and source_receipts != {receipt}:
            continue
        if (context.get('corp_code'), context.get('year'), context.get('scope'), context.get('rcept_no')) != (
                corp, year, claim.scope, receipt):
            continue
        yield source


def source_rows(claim, sources, corp, year, receipt, item):
    """계정 행·단위·당기/전기 순서를 함께 확인한다. 없는 헤더는 추측하지 않는다."""
    alias = find_alias(item)
    names = alias.names if alias else {normalize_name(item)}
    for source in cited_sources(claim, sources, corp, year, receipt):
        text = source.get('text', '')
        units = re.findall(r'단위\s*[:：]\s*(백만원|천원|억원|조원|만원|원)(?![가-힣])', text)
        if len(set(units)) != 1:
            continue
        ordered = bool(re.search(r'(?:당기(?:말)?|'+str(year)+r'년).*?(?:전기(?:말)?|'+str(year-1)+r'년)', text, re.S))
        terms = re.search(r'제\s*(\d+)\s*기\s*(?:\('+str(year)+r'년\))?\s*[,|]?\s*제\s*(\d+)\s*기', text)
        if not ordered and not (terms and int(terms[1]) == int(terms[2])+1):
            continue
        matches = set()
        for name in names:
            pattern = r'\s*'.join(re.escape(c) for c in name)
            for row in re.finditer(r'(?<![가-힣A-Za-z])'+pattern+r'(?:\s*\|\s*|\s+)('+CELL+r')(?:\s*\|\s*|\s+)('+CELL+r')(?![\d.,])', text):
                matches.add((row[1], row[2]))
        if len(matches) == 1:
            first, second = next(iter(matches))
            yield source, normalize_unit(units[0]), first, second


def cited_display_value(claim, value, operation, period, current, previous,
                        sources, corp, fiscal_year, receipt, item, *, source_value=False):
    """원문 표를 직접 인용한 주장과 재계산 기준이 다를 때만 표 셀을 확인한다.

    표의 값은 재계산의 정답이 아니다. 실제 인용과 같은 공시·계정·기간의 열을
    특정할 수 있어야 한다. 계산값이라는 주장은 이 경로로 완화하지 않는다.
    """
    text = claim.text or ''
    if (not receipt or claim.scope not in ('consolidated', 'separate')
            or (not source_value and re.search(r'재\s*계산|직접\s*계산|계산(?:한|하면|결과|값|기준)', text))
            or (claim.year is not None and claim.year != fiscal_year - (period == 'prior'))
            or (claim.year is None and period == 'prior' and not re.search(r'전기|전년|전년도', text))):
        return None
    if operation not in ('level', 'difference', 'growth_rate') or (operation != 'level' and period != 'current'):
        return None
    stated_years = {int(y) for y in re.findall(r'(?<!\d)(20\d{2})\s*년', text)}
    if operation == 'level' and len(stated_years) == 1 and fiscal_year - (period == 'prior') not in stated_years:
        return None
    printed = re.findall(r'(?<![\d,.])(?:\(\d[\d,]*(?:\.\d+)?\)|[−△▲+-]?\d[\d,]*(?:\.\d+)?)(?![\d,.])', text)
    if not any(abs(number(raw)) == abs(Decimal(str(value))) for raw in printed):
        return None
    claim_unit = normalize_unit(claim.unit)
    if (operation == 'growth_rate' and claim_unit != '%') or (operation != 'growth_rate' and claim_unit not in UNIT_SCALE):
        return None
    alias = find_alias(item)
    names = {normalize_name(item)} | (set(alias.names) if alias else set())
    candidates = []
    for source in cited_sources(claim, sources, corp, fiscal_year, receipt):
        body = str(source.get('text') or '')
        blocks = re.findall(r'\[표 시작\](.*?)\[표 끝\]', body, re.S)
        units = set(re.findall(r'단위\s*[:：]\s*(백만원|천원|억원|조원|만원|원)(?![가-힣])', body))
        if len(blocks) != 1 or len(units) != 1:
            continue
        unit = normalize_unit(next(iter(units)))
        if operation != 'growth_rate' and claim_unit != unit:
            continue
        if operation == 'growth_rate' and not re.search(r'단위\s*[:：][^\n)]*%', body):
            continue
        lines = [[cell.strip() for cell in line.removeprefix('[표 헤더]').split('|')]
                 for line in blocks[0].splitlines() if '|' in line]
        headers = []
        for cells in lines:
            terms = [(i, int(m.group(1))) for i, cell in enumerate(cells)
                     if (m := re.fullmatch(r'제\s*(\d+)\s*기', cell))]
            years = [(i, int(m.group(1))) for i, cell in enumerate(cells)
                     if (m := re.fullmatch(r'(20\d{2})\s*년', cell))]
            current_labels = [i for i, cell in enumerate(cells) if re.fullmatch(r'당기(?:말)?', cell)]
            prior_labels = [i for i, cell in enumerate(cells) if re.fullmatch(r'전기(?:말)?', cell)]
            periods = []
            if len(terms) == 2 and terms[0][1] == terms[1][1] + 1:
                periods.append((terms[0][0], terms[1][0]))
            if len(years) == 2 and {v for _, v in years} == {fiscal_year, fiscal_year - 1}:
                periods.append((next(i for i, y in years if y == fiscal_year),
                                next(i for i, y in years if y == fiscal_year - 1)))
            if len(current_labels) == len(prior_labels) == 1:
                periods.append((current_labels[0], prior_labels[0]))
            if len(set(periods)) != 1:
                continue
            ci, pi = periods[0]
            if operation == 'level':
                col = ci if period == 'current' else pi
            else:
                labels = ('증감액', '증가액', '감소액') if operation == 'difference' else ('증감률', '증가율', '감소율')
                indexes = [i for i, cell in enumerate(cells) if re.sub(r'\s+', '', cell) in labels]
                if len(indexes) != 1:
                    continue
                col = indexes[0]
            headers.append((len(cells), ci, pi, col))
        if len(headers) != 1:
            continue
        width, ci, pi, col = headers[0]
        rows = [cells for cells in lines if len(cells) == width and normalize_name(cells[0]) in names]
        if len(rows) != 1:
            continue
        row = rows[0]
        if any(not re.fullmatch(CELL, row[i]) or row[i] == '-' for i in (ci, pi, col)):
            continue
        scale = Decimal(UNIT_SCALE[unit])
        # 표시 정밀도 한 단위보다 큰 차이는 같은 표 기준인지 확신할 수 없다.
        reference_column = pi if operation == 'level' and period == 'prior' else ci
        if abs(number(row[reference_column]) * scale - Decimal(str(current))) > scale:
            continue
        if previous is not None and abs(number(row[pi]) * scale - Decimal(str(previous))) > scale:
            continue
        if number(row[col]) == Decimal(str(value)):
            candidates.append(source.get('evidence_id'))
    return candidates[0] if len(candidates) == 1 else None


def attributed_comparison(claim, value):
    """숫자별 '공시 표기값'과 '재계산값'이 명시된 경우만 구분한다.

    반환: (해당 숫자 역할, 같은 문장의 재계산 숫자 문자열). 그 외에는 None.
    문장 구조가 모호하면 역할을 추정하지 않는다.
    """
    text = claim.text or ''
    raw = r'[−△▲+-]?\d[\d,]*(?:\.\d+)?'
    unit = re.escape(claim.unit or '')
    if not unit:
        return None
    original = re.findall(r'(?:회사|공시|원문|사업보고서)[^.!?\n\d]{0,24}'
                          r'(?:기재값|표기값|표시값|기재된\s*값|표기된\s*값)\s*('+raw+r')\s*'+unit, text)
    calculated = re.findall(r'(?:재\s*계산값|재\s*계산한\s*값|재\s*계산\s*결과)\s*('+raw+r')\s*'+unit, text)
    if len(original) == len(calculated) == 1:
        source_number, calculated_number = number(original[0]), number(calculated[0])
        if source_number == calculated_number:
            return None
        if Decimal(str(value)) == source_number:
            return 'source', calculated[0]
        if Decimal(str(value)) == calculated_number:
            return 'calculated', calculated[0]
        return None
    # 수치가 공시에서 그대로 옮겨졌다고 명시하고 계산하지 않았다고도 쓴 경우.
    if (not calculated and re.search(r'(?:회사|공시|원문|사업보고서)[^.!?\n]{0,40}(?:기재|표기|표시)[^.!?\n]{0,25}그대로', text)
            and re.search(r'계산하지\s*않', text)):
        matches = re.findall(r'('+raw+r')\s*'+unit, text)
        if len(matches) == 1 and number(matches[0]) == Decimal(str(value)):
            return 'source', None
    return None


def cited_component_value(claim, value, period, sources, corp, fiscal_year, receipt, item):
    """명시된 구성 항목을 같은 표의 전체 계정과 잘못 비교한 경우를 찾는다."""
    if (not receipt or claim.scope not in ('consolidated', 'separate')
            or claim.operation != 'level' or normalize_unit(claim.unit) not in UNIT_SCALE
            or (claim.year is not None and claim.year != fiscal_year - (period == 'prior'))
            or (claim.year is None and period == 'prior' and not re.search(r'전기|전년|전년도', claim.text))):
        return None
    candidates = []
    for source in cited_sources(claim, sources, corp, fiscal_year, receipt):
        text = source.get('text', '')
        units = set(re.findall(r'단위\s*[:：]\s*(백만원|천원|억원|조원|만원|원)(?![가-힣])', text))
        blocks = re.findall(r'\[표 시작\](.*?)\[표 끝\]', text, re.S)
        if len(units) != 1 or len(blocks) != 1 or normalize_unit(next(iter(units))) != normalize_unit(claim.unit):
            continue
        lines = [[v.strip() for v in line.removeprefix('[표 헤더]').split('|')]
                 for line in blocks[0].splitlines() if '|' in line]
        headers = []
        for cells in lines:
            current = [i for i, c in enumerate(cells) if re.fullmatch(r'제\s*\d+\s*\(당\)\s*기|당기(?:말)?|'+str(fiscal_year)+r'년', c)]
            prior = [i for i, c in enumerate(cells) if re.fullmatch(r'제\s*\d+\s*\(전\)\s*기|전기(?:말)?|'+str(fiscal_year-1)+r'년', c)]
            if len(current) == len(prior) == 1:
                headers.append((len(cells), current[0] if period == 'current' else prior[0]))
        if len(headers) != 1:
            continue
        width, column = headers[0]
        for row in lines:
            if len(row) != width or row[column] == '-' or not re.fullmatch(CELL, row[column]):
                continue
            name = re.sub(r'\s*\([^)]*\)\s*$', '', row[0]).strip()
            if len(name) < 2 or normalize_name(name) == normalize_name(item):
                continue
            # 행 이름이 주장 숫자 바로 앞에 있어야 전체 계정 옆의 다른 숫자를 줍지 않는다.
            numeric = r'(?:\(\d[\d,]*(?:\.\d+)?\)|[−△▲+-]?\d[\d,]*(?:\.\d+)?)'
            for match in re.finditer(re.escape(name)+r'\s*('+numeric+r')\s*'+re.escape(claim.unit), claim.text):
                if number(match[1]) == number(row[column]) == Decimal(str(value)):
                    candidates.append(source.get('evidence_id'))
    return candidates[0] if len(candidates) == 1 else None


def display_difference(claim, current, previous, value, sources, corp, year, receipt, item):
    """표시값 차이가 맞는 경우만 정밀도 기준 불명확으로 분류한다. 일치로 승격하지 않는다."""
    claim_scale = UNIT_SCALE.get(normalize_unit(claim.unit))
    if claim_scale is None:
        return False
    for _, unit, first, second in source_rows(claim, sources, corp, year, receipt, item):
        scale = Decimal(UNIT_SCALE[unit])
        def compatible(raw, exact):
            shown = number(raw)
            step = Decimal(10)**shown.as_tuple().exponent
            actual = Decimal(str(exact))/scale
            return shown in {actual.quantize(step, rounding=r) for r in (ROUND_HALF_UP, ROUND_DOWN)}
        if compatible(first, current) and compatible(second, previous) and (
                number(first)-number(second))*scale == Decimal(str(value))*Decimal(claim_scale):
            return True
    return False


def printed_change_matches(claim, current, previous, value, sources, corp, year, receipt, item):
    """같은 공시 표의 증감 칸에 적힌 값을 그대로 옮긴 주장을 찾는다. 일치로 승격하지 않는다.

    표의 당기·전기가 백만원 단위로 먼저 반올림되면 증감 칸이 DB 원 단위 차이와 끝자리 1만큼 다를 수 있다.
    한계 목록처럼 문장에 인용 표시가 없어도 확인하되, 표시 단위 1칸 이내의 차이만 다룬다.
    """
    claim_scale = UNIT_SCALE.get(normalize_unit(claim.unit))
    if claim_scale is None:
        return False
    stated = Decimal(str(value))*Decimal(claim_scale)
    one_step = Decimal(10)**-decimal_places(value)*Decimal(claim_scale)
    if abs(stated-(Decimal(str(current))-Decimal(str(previous)))) > one_step:
        return False
    alias = find_alias(item)
    names = alias.names if alias else {normalize_name(item)}
    term = r'제\s*(\d+)\s*(?:\([당전]\)\s*)?기'
    for source in sources:
        try:
            context = source.get('context_key', {})
            context = json.loads(context) if isinstance(context, str) else context
            identity = (context.get('corp_code'), context.get('year'), context.get('scope'), context.get('rcept_no'))
        except (ValueError, TypeError, AttributeError):
            continue
        scopes = (claim.scope,) if claim.scope in ('consolidated', 'separate') else ('consolidated',)
        if identity[:2] != (corp, year) or identity[2] not in scopes or identity[3] != receipt:
            continue
        text = source.get('text', '')
        units = set(re.findall(r'단위\s*[:：]\s*(백만원|천원|억원|조원|만원|원)(?![가-힣])', text))
        terms = re.search(term+r'\s*\|\s*'+term, text)
        if len(units) != 1 or not terms or int(terms[1]) != int(terms[2])+1 or '증 감' not in text and '증감' not in text:
            continue
        scale = Decimal(UNIT_SCALE[normalize_unit(units.pop())])
        for name in names:
            pattern = r'\s*'.join(re.escape(c) for c in name)
            cell = r'(?:\s*\|\s*)('+CELL+r')'
            for row in re.finditer(r'(?<![가-힣A-Za-z])'+pattern+cell*3+r'(?![\d.,])', text):
                first, second, change = (number(v) for v in row.groups())
                if change*scale != stated:
                    continue
                if all(shown in {(Decimal(str(exact))/scale).quantize(Decimal(10)**shown.as_tuple().exponent, rounding=r)
                                 for r in (ROUND_HALF_UP, ROUND_DOWN)}
                       for shown, exact in ((first, current), (second, previous))):
                    return True
    return False


def cashflow_amount(claim, found, sources, corp, year, receipt, period):
    """양수 유출액과 음수 현금효과를 검증된 같은 행에 한해 연결한다."""
    if found.sj_div != 'CF' or claim.statement_type != 'CF':
        return None
    amounts = set()
    for source, unit, first, second in source_rows(claim, sources, corp, year, receipt, found.account_nm):
        if '현금흐름표' not in source.get('text', '')[:250] and '현금흐름표' not in source.get('title', ''):
            continue
        raw = number(first if period == 'current' else second)*Decimal(UNIT_SCALE[unit])
        if abs(raw) != abs(Decimal(str(found.amount))):
            continue
        if claim.value_role in ('amount', 'expense_amount'):
            amounts.add(abs(raw))
        elif claim.value_role in ('cashflow_adjustment', 'signed_effect'):
            amounts.add(raw)
    return next(iter(amounts)) if len(amounts) == 1 else None
