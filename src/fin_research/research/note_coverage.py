"""조사에서 근거를 확인한 문장이 초안 본문에서 빠지지 않았는지 센다.

사용자가 항목을 따로 요청하지 않은 일반 보고서에서는 조사 담당이 찾은 원인·약정·금액이
작성 단계에서 조용히 빠진다. 문장에 적힌 숫자(없으면 말 조각)가 본문에 있는지만 보고,
뜻은 해석하지 않는다.
"""
from __future__ import annotations

import re

from fin_research.research.cited_writing import UNCONFIRMED

_CITATION = re.compile(r'\[[^\[\]]*\bS\d+\b[^\[\]]*\]')
_NUMBER = re.compile(r'\d[\d,]*(?:\.\d+)?')
_MAX_PER_SECTION = 4  # 한 섹션에 다시 쓰게 하는 조사 문장 수
_SHINGLE = 5
_REASON = re.compile(r'인하여|인해|때문|따라|위해|통해|설명|약정|계약|보증|담보|의무|출자|편입|발행|취득|처분|소송|전환|상환|증가하였|감소하였|증가했|감소했|지급|제공')
_SHARE = 0.35  # 숫자가 없는 문장은 말 조각이 이 비율 이상 본문에 있으면 쓴 것으로 본다


def _plain(text: str) -> str:
    return re.sub(r'[\s"\'“”‘’·]', '', _CITATION.sub('', text)).lower()


def _tokens(text: str) -> set[str]:
    """연도·작은 숫자를 뺀 숫자 목록. 쉼표를 지워 '5,251,159천원'과 '5251159'를 같게 본다."""
    out = set()
    for raw in _NUMBER.findall(_CITATION.sub('', text)):
        digits = raw.replace(',', '').rstrip('.')
        if len(digits.replace('.', '')) >= 4 and not re.fullmatch(r'20\d\d', digits) or '.' in digits and len(digits) >= 3:
            out.add(digits)
    return out


def _shingles(text: str) -> set[str]:
    plain = _plain(text)
    return {plain[i:i + _SHINGLE] for i in range(max(1, len(plain) - _SHINGLE + 1))}


def is_covered(note: str, report: str) -> bool:
    """문장이 말한 숫자의 절반 이상이 본문에 있거나, 숫자가 없으면 말 조각이 충분히 겹치면 쓴 것으로 본다."""
    body = _CITATION.sub('', report).replace(',', '')
    numbers = _tokens(note)
    if numbers:
        return sum(1 for n in numbers if n in body) * 2 >= len(numbers)
    wanted = _shingles(note)
    return len(wanted & _shingles(report)) >= _SHARE * len(wanted)


def uncovered_notes(notes: list[tuple[str, dict]], section_of: dict[str, str], written: dict[str, str]) -> dict[str, list[dict]]:
    """섹션 제목별로 본문에 없는 조사 문장. 숫자가 있는 문장을 먼저, 같은 말은 한 번만."""
    picked: dict[str, list[dict]] = {}
    seen: set[str] = set()
    for topic, note in notes:
        title = section_of.get(topic)
        text = note.get('text') or ''
        if title is None or not note.get('passed') or UNCONFIRMED.search(text) or len(text) < 20:
            continue
        key = _plain(text)[:40]
        if key in seen or is_covered(text, written.get(title, '')):
            continue
        seen.add(key)
        picked.setdefault(title, []).append(note)
    def weight(note: dict) -> int:  # 원인·계약·약정을 말한 문장이 표의 세부 숫자보다 먼저
        return 2 * bool(_REASON.search(note['text'])) + bool(_tokens(note['text']))
    return {title: sorted(items, key=lambda n: (-weight(n), len(n['text'])))[:_MAX_PER_SECTION]
            for title, items in picked.items()}
