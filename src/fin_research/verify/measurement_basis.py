"""금액·손익 기여·현금흐름 조정을 구분한다. 손실이라는 단어만 보고 모든 금액을 음수로 만들지 않는다."""
import re
from decimal import Decimal,ROUND_HALF_UP
from fin_research.tools.financial_expression import resolve_expression
from fin_research.verify.accounts import find_alias


def comparison_scope(claim):
    """전체 재무제표 계정과 직접 비교할 수 없는 범위·수치 역할을 식별한다.

    모델의 분류는 차단을 완화하는 데만 사용한다. 문장에 명확한 근거가 있어도 같은 방식으로 처리하며,
    이 판정은 원문과 값이 맞다는 의미가 아니다.
    """
    if claim.subject_scope in ('segment', 'subsidiary', 'associate', 'counterparty', 'subset'):
        return f'대상 범위({claim.subject_scope})'
    if claim.amount_purpose in ('contribution', 'restatement', 'sensitivity'):
        return f'수치 역할({claim.amount_purpose})'
    text = claim.text or ''
    target = r'(?:매출|영업이익|순이익|자산|부채|채권|계약자산|자본|지분|금융자산)'
    partial = (r'(?:사업\s*부문별|부문별|사업부문|사업부|ICT\s*사업|종속\s*(?:회사|기업)|'
               r'자회사|관계기업|특수관계자|(?:㈜|\(주\))\s*[가-힣A-Za-z0-9]+)')
    if re.search(partial + r'[^.!?\n]{0,45}?' + target, text):
        return '부문·회사·거래처별 수치'
    if re.search(r'(?:담보로\s*(?:제공|설정)|사용이\s*제한)', text) and re.search(target, text):
        return '담보 또는 사용 제한 수치'
    if re.search(r'(?:이자율|환율|가격).*?(?:상승|하락|변동).*?(?:이익|손익|손실)', text):
        return '위험 민감도'
    if re.search(r'(?:수정금액|수정액|오류\s*수정|수정\s*전후)', text):
        return '오류 수정액'
    if re.search(r'(?:취득|처분|배당).*?(?:지분|자본).*?(?:감소|증가|▲|△)', text):
        return '특정 변동 요인'
    return None

# 현금이 나가기만 하는 계정.
_OUTFLOW_ID = re.compile(r'^(?:ifrs-full|dart)_(?:Purchase|AcquisitionOf|Repayments?Of|PaymentsOf|PaymentsFor|PaymentFor|PaymentsTo|'
                         r'CashPayments|CashOutflow|CashFlowsUsedInObtainingControl|DividendsPaid|InterestPaid|IncomeTaxesPaid)')
_OUTFLOW_NAME = re.compile(r'(?:취득|상환|지급|납부)(?:액)?$')  # 표준 계정 코드가 없는 행
# 순액이라 반대 방향(수입)일 수 있는 계정
_NET_ID = re.compile(r'PaidRefund|ObtainingControl')


def statement_basis(claim):
    """명시된 표와 원문 문맥이 충돌하면 모호함으로 반환한다."""
    inferred='CF' if re.search(r'현금흐름표|비현금\s*조정|현금흐름\s*조정',claim.text) else (
        'NOTE' if re.search(r'주석|순손익\s*표|금융비용의\s*세부',claim.text) else 'unknown')
    if claim.statement_type!='unknown' and inferred!='unknown' and claim.statement_type!=inferred:
        return 'conflict'
    return claim.statement_type if claim.statement_type!='unknown' else inferred


def lookup_for_claim(store,claim,corp,year,item,scope,period):
    """원문 표 종류가 있으면 해당 표에 한정하고 다른 표의 동명 계정으로 대체하지 않는다."""
    basis=statement_basis(claim)
    statements={'CF':('CF',),'BS':('BS',),'IS':('IS','CIS'),'CIS':('IS','CIS'),'NOTE':('IS','CIS','BS')}.get(basis)
    if basis=='conflict':return None
    if statements and hasattr(store,'lookup_statement'):
        return store.lookup_statement(corp,year,item,scope,period,statements)
    found=store.lookup(corp,year,item,scope,period)
    return None if found and statements and found.sj_div not in statements else found


def comparable_amount(claim,found):
    """확인된 현금흐름 이익 차감만 부호를 맞추고, 알 수 없는 조정 개념은 비교를 보류한다."""
    basis=statement_basis(claim)
    identifier=found.account_id or ''
    is_adjustment=found.sj_div=='CF' and 'AdjustmentsFor' in identifier
    if basis=='conflict':return None
    if is_adjustment and basis!='CF':return None
    amount=found.amount
    if is_adjustment and claim.value_role!='amount' and re.search(r'AdjustmentsForGains?(?:On|From)',identifier):
        # XBRL 조정 계정의 이익 금액은 양수여도 현금흐름 표에서는 차감한다.
        amount=-abs(amount)
    signed_effect=claim.value_role=='signed_effect' or (claim.value_role=='unknown' and basis=='NOTE' and re.search(r'순손익\s*표',claim.text))
    if signed_effect and not is_adjustment:
        if re.search(r'비용|차손|손실',claim.item):amount=-abs(amount)
    return outflow_amount(claim,found,amount)


def outflow_amount(claim,found,amount):
    """현금흐름표의 지출 금액은 부호가 표기 방식이다. 원문은 (100)으로, DB는 보통 100으로 적는다."""
    if found.sj_div!='CF' or claim.value is None:return amount
    identifier=found.account_id or ''
    standard=identifier.startswith(('ifrs-full_','dart_'))
    name=re.sub(r'\s','',found.account_nm or '')
    if not (_OUTFLOW_ID.search(identifier) if standard else _OUTFLOW_NAME.search(name)):return amount
    # 증감액·증감률은 부호가 늘었는지 줄었는지를 뜻하므로 바꾸지 않는다.
    if resolve_expression(claim.item,claim.operation,claim.base_item,claim.value_kind).operation!='level':return amount
    if claim.value<0:return -abs(amount)
    # 환급이 섞일 수 있는 순액 계정은 DB의 음수를 양수 주장에 맞추지 않는다.
    return amount if _NET_ID.search(identifier) else abs(amount)


def result_loss(claim):
    """영업손실·당기순손실은 결과값으로 음수다. 비용 항목의 '손실'과 구분한다."""
    alias=find_alias(claim.base_item or claim.item)
    return bool('손실' in claim.item and not re.search(r'\(\s*손실\s*\)',claim.item)
                and alias and alias.key in ('operating_income','net_income'))


_DECREASE_WORDS = r'(?:감소|하락|축소|줄어|줄었)'
_INCREASE_WORDS = r'(?:증가|상승|확대|늘어|늘었|늘)'
_NUMBER = r'\d[\d,]*(?:\.\d+)?'
_KR_SCALE = {'조': 10**12, '억': 10**8, '만': 10**4}
# '4조 1,998억 원', '6.23조원', '41,998억 원'처럼 조·억·만을 섞어 적은 금액
_KR_AMOUNT = re.compile(rf'(?<![\d.,])({_NUMBER})\s*(조|억|만)(?:\s*({_NUMBER})\s*(억|만))?(?:\s*({_NUMBER})\s*(만))?\s*원')


def stated_amounts(text):
    """문장 속 조·억·만 금액을 (시작, 끝, 가장 작은 단위의 숫자 문자열, 단위) 목록으로 돌려준다.

    '4조 1,998억 원' → ('41998', '억원'). 반올림 허용 오차는 가장 작은 단위의 자릿수를 따른다.
    """
    from decimal import Decimal, InvalidOperation
    found = []
    for match in _KR_AMOUNT.finditer(text or ''):
        groups = match.groups()
        parts = [(groups[i], groups[i + 1]) for i in (0, 2, 4) if groups[i]]
        smallest = parts[-1][1]
        try:
            total = sum(Decimal(number.replace(',', '')) * _KR_SCALE[unit] for number, unit in parts)
        except InvalidOperation:
            continue
        value = total / _KR_SCALE[smallest]
        found.append((match.start(), match.end(), format(value.normalize(), 'f'), smallest + '원'))
    return found


def _direction(text, start, end):
    """금액 바로 뒤(또는 '감소(' 처럼 바로 앞)의 증감 표현. 감소 -1, 증가 1, 없으면 0."""
    after, before = text[end:end + 8], text[max(0, start - 6):start]
    if re.match(r'\s*\)?\s*' + _DECREASE_WORDS, after) or re.search(_DECREASE_WORDS + r'\s*\(?\s*$', before):
        return -1
    if re.match(r'\s*\)?\s*' + _INCREASE_WORDS, after) or re.search(_INCREASE_WORDS + r'\s*\(?\s*$', before):
        return 1
    return 0


def _same_amount(number_text, unit, value, claim_unit):
    """문장 금액(가장 작은 단위)과 추출 값(주장 단위)이 같은 금액인지."""
    from fin_research.verify.numbers import UNIT_SCALE, normalize_unit
    canonical = normalize_unit(claim_unit)
    if canonical not in UNIT_SCALE or value is None:
        return False
    return abs(float(number_text) * UNIT_SCALE[unit] - abs(value) * UNIT_SCALE[canonical]) < 0.5 * UNIT_SCALE[unit]


def stated_decrease(claim, value):
    """원문에서 추출한 숫자에 '감소·하락' 같은 말이 붙어 있으면 증감 값을 음수로 본다.

    예: '전년 대비 4.7% 감소', '매각예정비유동자산 감소(4조 1,327억 원)'. 숫자 바로 뒤나
    '감소(' 처럼 바로 앞에 붙은 말만 보고, 문장 다른 곳의 '감소'는 보지 않는다. 이미 음수면 그대로 둔다.
    """
    from fin_research.verify.numbers import parse_number
    if value is None or value <= 0:
        return False
    pattern = r'(\d[\d,]*(?:\.\d+)?)\s*(?:%p?|퍼센트(?:포인트)?|(?:백만|십억|[조억만천])?\s*원)?\s*' + _DECREASE_WORDS
    if any(parse_number(text) == abs(value) for text in re.findall(pattern, claim.text)):
        return True
    before = _DECREASE_WORDS + r'\s*\(?\s*(\d[\d,]*(?:\.\d+)?)\s*(?:%p?|(?:백만|십억|[조억만천])?\s*원)'
    if any(parse_number(text) == abs(value) for text in re.findall(before, claim.text)):
        return True
    return any(_direction(claim.text, start, end) < 0 and _same_amount(number, unit, value, claim.unit)
               for start, end, number, unit in stated_amounts(claim.text))


def stated_change_matches(claim, value, db_change):
    """증감액 주장에서, 추출한 숫자 말고 '○ 감소/증가'로 적힌 다른 금액이 DB 증감과 맞는지 본다.

    예: '유동자산은 6조 2,293억 원으로 4조 1,998억 원 감소'에서 잔액 6조 2,293억을 증감액으로 뽑은 경우.
    방향 말(감소·증가)이 붙은 금액만 보고, 부호까지 DB와 같아야 한다. 허용 오차는 기존 compare 규칙.
    """
    from fin_research.verify.numbers import compare
    for start, end, number, unit in stated_amounts(claim.text):
        if _same_amount(number, unit, value, claim.unit):
            continue  # 추출한 숫자 자신은 건너뛴다
        direction = _direction(claim.text, start, end)
        if not direction:
            continue
        result = compare(('-' if direction < 0 else '') + number, unit, float(db_change))
        if result is not None and result.label == 'match':
            return True
    return False


def other_amount_matches(claim, value, unit, db_value):
    """주장 원문에서, 추출한 숫자 말고 같은 단위로 적힌 다른 금액 중 DB 값과 일치하는 것이 있는지 본다.

    예: '차감잔액 503,125백만원 … 장기차입금 300,000백만원'에서 503,125를 '장기차입금'으로 뽑은 경우.
    원문이 틀린 것이 아니라 추출한 숫자의 기준(합계·차감 전 금액 등)이 다를 수 있다.
    허용 오차는 기존 compare 규칙을 그대로 쓰고 넓히지 않는다.
    """
    from fin_research.verify.numbers import UNIT_SCALE, compare, normalize_unit, parse_number
    canonical = normalize_unit(unit)
    if canonical not in UNIT_SCALE or value is None:
        return False
    pattern = r'([△▲−-]?\d[\d,]*(?:\.\d+)?)\s*' + r'\s*'.join(map(re.escape, canonical))
    for text in re.findall(pattern, claim.text):
        number = parse_number(text)
        if number is None or abs(number) == abs(value):
            continue  # 추출한 숫자 자신은 건너뛴다
        result = compare(text.lstrip('△▲−-'), canonical, abs(db_value))
        if result is not None and result.label == 'match':
            return True
    for _, _, number, amount_unit in stated_amounts(claim.text):
        if _same_amount(number, amount_unit, value, unit):
            continue
        result = compare(number, amount_unit, abs(db_value))
        if result is not None and result.label == 'match':
            return True
    return False


_OWNER_SHARE = re.compile(r'(?<!비)지배(?:지분|기업|주주)')
_OWNER_PROFIT_ID = 'ifrs-full_ProfitLossAttributableToOwnersOfParent'


def owner_profit(store, claim, account_id, corp_code, fiscal_year, scope, period, rcept_no):
    """'지배지분 당기순이익'처럼 지배기업 소유주 몫을 말한 주장이면 그 DB 값을 돌려준다.

    전체 당기순이익 계정과 비교한 경우에만 본다. 해당 주장이 아니면 False, 몫 값이 DB에 없으면 None.
    """
    from fin_research.verify.accounts import AccountValue, PERIOD_COLUMN, SCOPE_TO_FS_DIV
    if account_id != 'ifrs-full_ProfitLoss' or not _OWNER_SHARE.search(claim.text or ''):
        return False
    rows = [r for r in store.rows(corp_code, fiscal_year, SCOPE_TO_FS_DIV[scope])
            if r.get('account_id') == _OWNER_PROFIT_ID and r.get('sj_div') in ('IS', 'CIS')
            and str(r.get('rcept_no')) == str(rcept_no) and r.get(PERIOD_COLUMN[period]) is not None]
    if not rows:
        return None
    row = min(rows, key=lambda r: ('IS', 'CIS').index(r['sj_div']))
    return AccountValue(amount=Decimal(str(row[PERIOD_COLUMN[period]])), account_id=row['account_id'],
                        account_nm=str(row.get('account_nm')), sj_div=str(row['sj_div']),
                        rcept_no=str(row.get('rcept_no')), fs_div=str(row.get('fs_div')),
                        period='prior' if period == 'prior' else 'current')


def equity_statement_dividend(store, claim, account_id, value, unit, corp_code, fiscal_year, scope, period, rcept_no):
    """이익잉여금·자본변동을 설명하며 쓴 배당 금액이 자본변동표의 배당 행과 맞으면 그 금액을 돌려준다.

    현금흐름표의 배당금지급은 비지배지분 몫 등이 더해져 자본변동표의 이익잉여금 열 배당과 다를 수 있다.
    """
    from fin_research.verify.accounts import PERIOD_COLUMN, SCOPE_TO_FS_DIV
    from fin_research.verify.numbers import compare
    if not str(account_id or '').startswith('ifrs-full_DividendsPaid') or not re.search(r'이익잉여금|자본변동', claim.text or ''):
        return None
    for row in store.rows(corp_code, fiscal_year, SCOPE_TO_FS_DIV[scope]):
        amount = row.get(PERIOD_COLUMN[period])
        if (row.get('sj_div') != 'SCE' or '배당' not in str(row.get('account_nm')) or amount is None
                or str(row.get('rcept_no')) != str(rcept_no)):
            continue
        result = compare(abs(value), unit, abs(float(amount)))
        if result is not None and result.label == 'match':
            return Decimal(str(amount))
    return None


_PRIMARY_TITLES = ('재무상태표', '손익계산서', '포괄손익계산서', '현금흐름표', '자본변동표')
_NOTE_TITLE = re.compile(r'^\s*\d+\.\s')  # 주석은 '35. 금융위험관리'처럼 번호로 시작한다


def note_table_value(claim, value, source_evidences, rcept_no=None):
    """주장 숫자가 원문 주석 표에 항목 이름과 함께 그대로 있으면 그 근거 ID를 돌려준다.

    예: 신용위험 최대 노출정도 표의 '현금및현금성자산(*) | 1,489,850'. 재무상태표 값과 기준(보유현금 제외 등)이
    다를 수 있다. 같은 숫자가 재무제표 본문 표에도 있으면 기준 차이가 아니므로 None.
    """
    import json
    texts = {claim.value_text} if claim.value_text else set()
    if value is not None and float(value).is_integer():
        texts.add(f"{abs(int(value)):,}")
    texts = {t.lstrip('-−△') for t in texts if t}
    if not texts:
        return None
    item = re.sub(r'\s+', '', claim.item or '')
    found = None
    for evidence in source_evidences or ():
        text, title = str(evidence.get('text') or ''), str(evidence.get('title') or '')
        if rcept_no:
            try:
                if json.loads(evidence.get('context_key') or '{}').get('rcept_no') not in (None, rcept_no):
                    continue
            except (TypeError, ValueError):
                pass
        for number in texts:
            for match in re.finditer(r'(?<![\d.,])' + re.escape(number) + r'(?![\d,])', text):
                if item and item not in re.sub(r'\s+', '', text[max(0, match.start() - 80):match.start()]):
                    continue
                if title.strip() in _PRIMARY_TITLES:
                    return None
                if _NOTE_TITLE.match(title) and found is None:
                    found = evidence.get('evidence_id')
    return found


_UNIT_AFTER = {'%': r'\s*%(?!p)', '원': r'\s*원', '천원': r'\s*천\s*원', '만원': r'\s*만\s*원', '백만원': r'\s*백만(?:\s*원)?',
               '억원': r'\s*억(?:\s*원)?', '조원': r'\s*조(?:\s*원)?'}  # 회사는 '3,325억'처럼 '원'을 생략한다
_MINUS_BEFORE = re.compile(r'[△▲−(-]\s*$')


def cited_table_year_mismatch(claim, source_evidences, corp_code, fiscal_year, rcept_no):
    """인용한 단일 기간 표에서 대상·항목·단위·수치가 명확할 때만 연도 오류를 찾는다."""
    import json
    from fin_research.verify.numbers import normalize_unit

    if claim.year is None or not rcept_no or claim.value is None or claim.operation != 'level':
        return None
    cited = set(re.findall(r'(?<![A-Za-z0-9_])S\d+(?![A-Za-z0-9_])', claim.text or ''))
    entity = re.search(r'(?:㈜|\(주\))\s*([가-힣A-Za-z0-9]+?)(?=의\s|은\s|는\s|\s|[,(]|$)', claim.text or '')
    if not entity or not cited:
        return None
    item = re.sub(r'\s|액$', '', claim.item or '')
    if item != '매출':
        return None
    value = Decimal(str(claim.value))
    years = set()
    for evidence in source_evidences or ():
        if evidence.get('evidence_id') not in cited:
            continue
        try:
            context = json.loads(evidence.get('context_key') or '{}')
        except (TypeError, ValueError):
            continue
        if not isinstance(context, dict) or (context.get('corp_code'), context.get('year'), context.get('rcept_no')) != (corp_code, fiscal_year, rcept_no):
            continue
        if claim.scope in ('consolidated', 'separate') and context.get('scope') != claim.scope:
            continue
        text = str(evidence.get('text') or '')
        labels = re.findall(r'\[표 설명\]\s*[（(]\s*(당기말|전기말|당기|전기)\s*[）)]', text)
        if len(set(labels)) != 1:
            continue
        label = labels[0]
        units = re.findall(r'단위\s*[:：]\s*(백만원|천원|만원|억원|조원|원)', text)
        if not units or len(set(units)) != 1 or normalize_unit(claim.unit) != normalize_unit(units[0]):
            continue
        headers = re.findall(r'^\[표 헤더\]\s*(.+)$', text, re.M)
        if len(headers) != 1:
            continue
        cells = [cell.strip() for cell in headers[0].split('|')]
        columns = [i for i, cell in enumerate(cells) if re.fullmatch(r'매출(?:액)?', cell)]
        if len(columns) != 1:
            continue
        for line in text.splitlines():
            row = [cell.strip() for cell in line.split('|')]
            if len(row) != len(cells) or not re.match(r'^(?:㈜|\(주\))\s*'+re.escape(entity[1])+r'(?:\s|\(|$)', row[0]):
                continue
            raw = row[columns[0]].replace(',', '').strip()
            try:
                number = -Decimal(raw[1:-1]) if raw.startswith('(') and raw.endswith(')') else Decimal(raw)
            except Exception:
                continue
            if number == value:
                years.add(fiscal_year - (1 if label.startswith('전기') else 0))
    if len(years) == 1:
        source_year = next(iter(years))
        if source_year != claim.year:
            return source_year
    return None


def quoted_in_cited_source(claim, value, source_evidences, corp_code, fiscal_year, rcept_no):
    """회사가 설명 문장에 단위까지 붙여 쓴 숫자를 그대로 옮긴 주장이면 그 근거 ID를 돌려준다.

    반올림 금액('약 1,000억원'), 부분 항목의 증감, 자회사 수치는 DB의 전체 계정과 대상·범위가 다르다.
    일치로 올리지 않고 확인 대상으로만 남긴다. 재무제표 본문, 단위를 표 머리에만 적은 표의 숫자,
    인용이 없는 문장, 연결·별도나 부호·증감 방향이 다른 경우는 해당하지 않는다(None).
    """
    import json
    from fin_research.verify.numbers import normalize_unit
    unit = normalize_unit(claim.unit)
    cited = set(re.findall(r'(?<!\w)S\d+(?!\w)', claim.text or ''))
    item = re.sub(r'(?:증감|증가|감소)?[액률율]?$', '', re.sub(r'\s', '', claim.item or ''))  # '매출액 감소액' → '매출액'
    item = re.sub(r'[액률율]$', '', item)
    if unit not in _UNIT_AFTER or not cited or value is None or not item:
        return None
    texts = {claim.value_text} if claim.value_text else set()
    texts.add(f"{int(value):,}" if float(value).is_integer() else f"{value:,}")
    texts = {t.strip().lstrip('+-−△▲').strip('()') for t in texts if t}
    changed = claim.operation in ('difference', 'growth_rate')
    outflow = bool(_OUTFLOW_NAME.search(claim.item or ''))  # 지급·취득액은 ▲로 적어도 금액은 양수다
    sign = -1 if value < 0 else 1
    for evidence in source_evidences or ():
        if evidence.get('evidence_id') not in cited or str(evidence.get('title') or '').strip() in _PRIMARY_TITLES:
            continue
        try:
            context = json.loads(evidence.get('context_key') or '{}')
        except (TypeError, ValueError):
            continue
        if not isinstance(context, dict) or (context.get('corp_code'), context.get('year'), context.get('rcept_no')) != (
                corp_code, fiscal_year, rcept_no):
            continue
        if claim.scope in ('consolidated', 'separate') and context.get('scope') not in (None, claim.scope):
            continue
        text = str(evidence.get('text') or '')
        for number in texts:
            for match in re.finditer(r'(?<![\d.,])' + re.escape(number) + r'(?![\d]|[.,]\d)', text):
                after = re.match(_UNIT_AFTER[unit], text[match.end():])
                if not after:
                    continue
                if item not in re.sub(r'\s', '', text[max(0, match.start() - 300):match.end() + 100]):
                    continue
                end = match.end() + after.end()
                hedge = re.match(r'\s*(?:가량|정도|이상|남짓|수준)', text[end:])
                end += hedge.end() if hedge else 0
                minus = _MINUS_BEFORE.search(text[:match.start()]) is not None
                if changed:
                    stated = -1 if minus else _direction(text, match.start(), end)
                    if stated and stated != sign:
                        continue
                elif not outflow and minus != (sign < 0):
                    continue
                return evidence.get('evidence_id')
    return None


def rounded_operand_difference(claim,current,previous,value):
    """명시된 두 반올림 입력의 차이와 같을 때만 정밀도 차이를 식별한다. 허용 오차를 넓히지 않는다."""
    from fin_research.verify.numbers import UNIT_SCALE,normalize_unit,decimal_places,parse_number
    unit=normalize_unit(claim.unit)
    if unit not in UNIT_SCALE or claim.value is None:return False
    scale=Decimal(UNIT_SCALE[unit]);step=Decimal(10)**-decimal_places(claim.value)
    first=(Decimal(str(current))/scale).quantize(step,rounding=ROUND_HALF_UP)
    second=(Decimal(str(previous))/scale).quantize(step,rounding=ROUND_HALF_UP)
    pattern=r'([△▲−-]?\d[\d,]*(?:\.\d+)?)\s*'+r'\s*'.join(map(re.escape,unit))
    amounts={Decimal(str(parse_number(v))) for v in re.findall(pattern,claim.text) if parse_number(v) is not None}
    return first in amounts and second in amounts and first-second==Decimal(str(value))
