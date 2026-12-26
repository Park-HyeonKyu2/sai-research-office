"""단위 나누기와 수치 읽기."""
from decimal import Decimal

from agent_guard.document import Document
from agent_guard.numbers import mask, numbers, one, same, table_hint

TEXT = """# 요약
매출은 150억원입니다. [S1] 영업이익률은 3.2%입니다 [S2].

## 재고
- 창고에 볼트 1,200개가 있습니다. 너트는 800개입니다.
(단위: 백만원)
| 항목 | 당기 |
|---|---|
| 매출 | 15,000 |
"""


def test_units_point_at_the_original_text():
    document = Document.parse(TEXT)
    assert all(document.text[u.start:u.end] == u.text for u in document.units)
    texts = [u.text for u in document.units]
    assert '매출은 150억원입니다. [S1]' in texts            # 마침표 뒤 인용은 앞 문장에 붙는다
    assert '영업이익률은 3.2%입니다 [S2].' in texts          # 소수점에서 끊지 않는다
    assert '창고에 볼트 1,200개가 있습니다.' in texts        # 목록 표시는 단위 밖
    assert '| 매출 | 15,000 |' in texts
    assert not any(set(t) <= set('|-') for t in texts)


def test_section_is_the_heading_path_without_the_document_title():
    units = Document.parse('# 보고서\n머리말.\n## 원문\n### 표\n첫 줄.\n## 결론\n끝.\n').units
    assert [u.section for u in units if u.kind == 'sentence'] == ['보고서', '원문 / 표', '결론']


def test_locate_by_quote():
    document = Document.parse(TEXT)
    assert [u.text for u in document.locate('볼트 1,200개')] == ['창고에 볼트 1,200개가 있습니다.']
    assert len(document.locate('150억원입니다. [S1] 영업이익률')) == 2
    assert document.locate('없는 말') == []


def test_values_compare_across_units():
    assert same(one('150억원'), one('15,000,000,000원'))
    assert same(one('15,000백만원'), one('150억원'))
    assert one('3조 2,830억원').value == Decimal('3283000000000')
    assert same(one('646억원'), one('64,590,000,000원'))     # 적힌 자리의 반올림 범위
    assert not same(one('646억원'), one('64,400,000,000원'))
    assert not same(one('3%'), one('3개'))
    assert not same(one('-5억원'), one('5억원'))
    assert same(one('-5억원'), one('5억원'), signed=False)


def test_citations_and_table_units():
    assert [n.text for n in numbers('재고는 30개입니다 [S19].')] == ['30개']
    hint = table_hint('(단위: 백만원)')
    assert same(numbers('| 매출 | 15,000 |', hint)[0], one('150억원'))


def test_mask_keeps_words_signs_and_units():
    assert mask('매출은 150억원입니다 [S1].') == mask('매출은 12,000,000,000원입니다 [S1].')
    assert mask('150억원 증가') != mask('150억원 감소')
    assert mask('-5억원') != mask('5억원')
    assert mask('5개') != mask('5%')
