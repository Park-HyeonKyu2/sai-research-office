"""글 속의 수치를 읽어 단위가 달라도 같은 값인지 비교한다. 특정 업무의 항목 이름은 모른다."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
import re

MAGNITUDES = {'천': 3, '만': 4, '십만': 5, '백만': 6, '천만': 7, '억': 8, '십억': 9, '백억': 10, '천억': 11, '조': 12}
UNITS = ('%p', '%', '원', '달러', '배', '개월', '개', '건', '명', '주', '회', 'kg', 'mg', 'g', 'mL', 'L',
         'cm', 'mm', 'km', 'm', 't', '시간', '분', '초', '장', '대', '박스', 'EA', '년', '월', '일')

NUMBER = re.compile(
    r'(?<![A-Za-z0-9_.,])(?P<sign>[-−△▲](?=\d))?'
    r'(?P<body>\d{1,3}(?:,\d{3})+|\d+)(?P<decimal>\.\d+)?'
    r'(?:[ \t]?(?P<magnitude>' + '|'.join(sorted(MAGNITUDES, key=len, reverse=True)) + r'))?'
    r'(?:[ \t]?(?P<unit>' + '|'.join(map(re.escape, sorted(UNITS, key=len, reverse=True))) + r'))?')
CITATION = re.compile(r'\[[^\]\n]*\]')
TABLE_UNIT = re.compile(r'단위\s*[:：]\s*(?P<magnitude>' + '|'.join(sorted(MAGNITUDES, key=len, reverse=True))
                        + r')?\s*(?P<unit>원|달러|개|건|명|kg|t)')


@dataclass(frozen=True)
class Number:
    value: Decimal
    precision: Decimal   # 적힌 마지막 자리의 크기. 반올림 허용 범위다.
    unit: str
    text: str


def numbers(text: str, hint: tuple[int, str] | None = None) -> list[Number]:
    """인용 표시를 뺀 수치 목록. hint=(자릿수, 단위)는 표의 '단위: 백만원' 같은 표기다."""
    cleaned = CITATION.sub(lambda m: ' ' * len(m.group()), text)
    found: list[tuple[Number, int, int, int]] = []
    for match in NUMBER.finditer(cleaned):
        power = MAGNITUDES.get(match['magnitude'], 0)
        unit = match['unit'] or ''
        if hint and not unit and not power:
            power, unit = hint
        value = Decimal(match['body'].replace(',', '') + (match['decimal'] or ''))
        places = len(match['decimal'] or '') - 1 if match['decimal'] else 0
        scale = Decimal(10) ** power
        value, precision = value * scale, Decimal(10) ** -places * scale
        if match['sign']:
            value = -value
        number = Number(value, precision, unit, match.group().strip())
        previous = found[-1] if found else None
        # '3조 2,830억원'처럼 큰 자리와 작은 자리를 이어 쓴 수는 하나다.
        if (previous and not previous[0].unit and previous[3] > power > 0
                and not cleaned[previous[2]:match.start()].strip()):
            sign = -1 if previous[0].value < 0 else 1
            number = Number(previous[0].value + sign * value, precision, unit,
                            cleaned[previous[1]:match.end()].strip())
            found[-1] = (number, previous[1], match.end(), power)
            continue
        found.append((number, match.start(), match.end(), power))
    return [item[0] for item in found]


def one(text: str) -> Number | None:
    """'120억원' 같은 값 하나."""
    found = numbers(text)
    return found[0] if len(found) == 1 else None


def table_hint(text: str) -> tuple[int, str] | None:
    match = TABLE_UNIT.search(text)
    return (MAGNITUDES.get(match['magnitude'], 0), match['unit']) if match else None


def same(a: Number, b: Number, *, signed: bool = True) -> bool:
    """단위가 같고 둘 중 거친 쪽의 반올림 범위 안이면 같은 값이다."""
    left, right = (a.value, b.value) if signed else (abs(a.value), abs(b.value))
    return a.unit == b.unit and abs(left - right) <= max(a.precision, b.precision) / 2


def mask(text: str, *, signs: bool = True) -> str:
    """숫자와 자릿수 단위만 가린 글. 말·부호·단위가 바뀌었는지 비교하는 데 쓴다(signs=False면 부호는 뺀다)."""
    def hide(match: re.Match) -> str:
        sign, unit = (match['sign'] or '') if signs else '', match['unit'] or ''
        return f'{sign}#{unit}'
    pieces, last = [], 0
    for citation in CITATION.finditer(text):
        pieces += [NUMBER.sub(hide, text[last:citation.start()]), citation.group()]
        last = citation.end()
    pieces.append(NUMBER.sub(hide, text[last:]))
    return ''.join(pieces)
