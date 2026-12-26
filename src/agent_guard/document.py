"""산출물을 문장·표 행·제목 단위로 나눈다. 단위는 원문의 위치를 가리키므로 나머지 글자는 그대로 남는다."""
from __future__ import annotations

from dataclasses import dataclass
import re

# 목록·인용 표시는 단위 밖에 둔다. 패치가 건드리지 못한다.
PREFIX = re.compile(r'^\s*(?:(?:[-*+]|\d{1,2}[.)]|>)\s+)*')
HEADING = re.compile(r'^\s*#{1,6}\s+')
TABLE_RULE = re.compile(r'^\s*\|?[\s:|-]+\|?\s*$')
# 문장 끝: 마침표 뒤에 붙은 인용 표시까지 앞 문장에 포함한다.
SENTENCE_END = re.compile(r'[.!?。][")\'’”]*(?:[ \t]*\[[^\]\n]*\])*(?=\s|$)')


@dataclass(frozen=True)
class Unit:
    id: str
    kind: str          # 'heading' | 'sentence' | 'row'
    section: str       # 속한 절의 제목 경로('재무제표 / 재무상태표'). 문서 제목은 뺀다
    paragraph: int     # 빈 줄로 나뉜 덩어리 번호
    start: int
    end: int
    text: str


@dataclass(frozen=True)
class Document:
    text: str
    units: tuple[Unit, ...]

    @classmethod
    def parse(cls, text: str) -> 'Document':
        units: list[Unit] = []
        section, section_index, count, paragraph, offset, fenced = '', 0, 0, 0, 0, False
        titles: dict[int, str] = {}   # 제목 수준 -> 지금 열려 있는 제목

        def add(kind: str, start: int, end: int) -> None:
            nonlocal count
            piece = text[start:end]
            trimmed = piece.strip()
            if not trimmed:
                return
            start += len(piece) - len(piece.lstrip())
            count += 1
            units.append(Unit(f'S{section_index:02d}_{count:03d}', kind, section, paragraph,
                              start, start + len(trimmed), trimmed))

        for raw in text.splitlines(keepends=True):
            line = raw.rstrip('\r\n')
            start, offset = offset, offset + len(raw)
            if line.lstrip().startswith('```'):
                fenced = not fenced
                paragraph += 1
                continue
            if fenced:
                continue
            if not line.strip():
                paragraph += 1
                continue
            heading = HEADING.match(line)
            if heading:
                section_index, count, paragraph = section_index + 1, 0, paragraph + 1
                level = heading.group().count('#')
                titles = {k: v for k, v in titles.items() if k < level}
                titles[level] = line[heading.end():].strip()
                section = ' / '.join(v for k, v in sorted(titles.items()) if k > 1) or titles[level]
                add('heading', start + heading.end(), start + len(line))
                paragraph += 1
                continue
            if line.lstrip().startswith('|'):
                if not TABLE_RULE.match(line):
                    add('row', start, start + len(line))
                continue
            begin = PREFIX.match(line).end()
            for match in SENTENCE_END.finditer(line, begin):
                add('sentence', start + begin, start + match.end())
                begin = match.end()
            add('sentence', start + begin, start + len(line))
        return cls(text, tuple(units))

    def unit(self, unit_id: str) -> Unit | None:
        return next((u for u in self.units if u.id == unit_id), None)

    def locate(self, quote: str) -> list[Unit]:
        """지적이 인용한 글이 있는 단위. 여러 단위에 걸친 인용은 걸친 단위를 모두 돌려준다."""
        quote = quote.strip()
        if not quote:
            return []
        inside = [u for u in self.units if quote in u.text]
        if inside:
            return inside
        found = []
        position = self.text.find(quote)
        while position >= 0:
            end = position + len(quote)
            found += [u for u in self.units if u.start < end and u.end > position and u not in found]
            position = self.text.find(quote, end)
        return found

    def apply(self, patches: list[tuple[str, str, str]]) -> 'Document':
        """(operation, unit_id, new_text) 목록을 적용한 새 문서. 뒤에서부터 바꿔 앞의 위치가 밀리지 않게 한다."""
        text = self.text
        order = {'insert_after': 1, 'replace': 0, 'delete': 0}
        for operation, unit_id, new_text in sorted(
                patches, key=lambda p: (self.unit(p[1]).start, order[p[0]]), reverse=True):
            unit = self.unit(unit_id)
            if operation == 'replace':
                text = text[:unit.start] + new_text + text[unit.end:]
            elif operation == 'insert_after':
                joint = '\n' if unit.kind in ('row', 'heading') else ' '
                text = text[:unit.end] + joint + new_text + text[unit.end:]
            else:
                text = _remove(text, unit)
        return Document.parse(text)


def _remove(text: str, unit: Unit) -> str:
    """단위를 지운다. 그 줄에 표시만 남으면 줄째 지운다."""
    line_start = text.rfind('\n', 0, unit.start) + 1
    line_end = text.find('\n', unit.end)
    line_end = len(text) if line_end < 0 else line_end + 1
    before, after = text[line_start:unit.start], text[unit.end:line_end]
    if not after.strip() and PREFIX.fullmatch(before):
        return text[:line_start] + text[line_end:]
    if not after.strip():
        before = before.rstrip()
    else:
        after = after.lstrip(' ')
    return text[:line_start] + before + after + text[line_end:]
