"""저장된 동일 공시 원문에서 표 기간을 읽어 검색 결과에만 덧붙인다."""
from __future__ import annotations

import json
import re
import zipfile
from pathlib import Path

_TABLE = re.compile(r'\[표 시작\](.*?)\[표 끝\]', re.S)
_PERIOD = re.compile(r'^\s*[（(]\s*(당기말|전기말|당기|전기)\s*[）)]\s*$')


def original_documents(target, root: Path):
    """접수번호와 재무 기준에 해당하는 기존 문서 또는 ZIP을 읽는다. 새 다운로드는 하지 않는다."""
    from fin_research.ingestion.xml_documents import XmlDocumentError
    path = target.xml_documents_path(root)
    try:
        if path.is_file():
            data = json.loads(path.read_text(encoding='utf-8-sig'))
            return data if isinstance(data, list) else []
        candidates = [root / 'data' / 'raw' / 'dart' / target.corp_code / str(target.fiscal_year) / f'{target.rcept_no}.zip',
                      root / f'{target.rcept_no}.zip']
        archive = next((p for p in candidates if p.is_file()), None)
        if archive is None:
            return []
        from fin_research.ingestion.xml_documents import build_xml_documents
        documents, _ = build_xml_documents(archive, target.corp_code, target.fiscal_year,
                                            target.statement_scope, '')
        return documents
    except (OSError, ValueError, KeyError, zipfile.BadZipFile, XmlDocumentError):
        return []


def add_original_period(result, documents, target):
    """동일 문서의 정확히 일치하는 표 행이 한 기간에만 있으면 표제를 표시한다."""
    text = result.get('text') or ''
    if '[표 설명] (당기' in text or '[표 설명] (전기' in text:
        return result
    chunk = result.get('chunk_id') or ''
    page, _, suffix = chunk.rpartition('_')
    if not suffix.isdigit() or not page.startswith(f'{target.corp_code}_{target.fiscal_year}_{target.statement_scope}_xml_'):
        return result
    matches = [doc for doc in documents if doc.get('page_id') == page
               and doc.get('source_file') == result.get('source_file')
               and doc.get('source_xpath') == result.get('source_xpath')
               and doc.get('fiscal_year') == target.fiscal_year
               and doc.get('statement_scope') == target.statement_scope]
    if len(matches) != 1 or not str(result.get('source_file', '')).startswith(target.rcept_no):
        return result
    # 검색 조각에 있는 모든 데이터 행이 한 원문 표에 그대로 속해야 한다.
    rows = [line.strip() for line in text.splitlines() if '|' in line and not line.startswith('[표 헤더]')
            and re.search(r'\d[\d,]*', line) and not line.lstrip().startswith('[')]
    if not rows:
        return result
    source = matches[0].get('text') or ''
    tables = list(_TABLE.finditer(source))
    found = []
    previous = None
    for table in tables:
        body = table.group(1)
        cells = [cell.strip() for line in body.splitlines() for cell in line.split('|') if cell.strip()]
        periods = [m.group(1) for cell in cells if (m := _PERIOD.fullmatch(cell))]
        only_period = len(periods) == 1 and all(_PERIOD.fullmatch(cell) or re.search(r'단위\s*[:：]', cell) for cell in cells)
        if only_period:
            previous = (periods[0], table.end())
            continue
        if all(row in body for row in rows):
            between = source[previous[1]:table.start()].strip() if previous else None
            if previous and not between:
                found.append(previous[0])
            else:
                found.append(None)
        previous = None
    if len(found) != 1 or found[0] is None:
        return result
    return {**result, 'text': text.replace('[표 시작]', f'[표 설명] ({found[0]})\n[표 시작]', 1)}
