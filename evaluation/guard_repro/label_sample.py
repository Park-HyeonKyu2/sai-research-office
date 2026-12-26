"""지금도 차단하는 지적에서 표본을 뽑아, 사람이 판정할 수 있게 문맥과 출처 줄을 붙인다. 판정은 채우지 않는다.

AI를 부르지 않는다. 결과는 data/office/step1/ 에 쓴다(Git 제외).

    .venv/Scripts/python.exe evaluation/guard_repro/label_sample.py
"""
from __future__ import annotations

import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'ai_world'), str(ROOT), str(ROOT / 'evaluation' / 'repair_compare')]

import run as experiment  # noqa: E402
from agent_guard import Document  # noqa: E402
from agent_guard.numbers import NUMBER, numbers, one, table_hint  # noqa: E402
from sai_research_office.guard_adapter import to_finding  # noqa: E402

SIZE, SEED = 10, 20261226
SEEN = 2          # 앞의 두 보고서는 시험 실행 때 판정을 이미 말했으므로 뺀다
AROUND = 140


def accounts() -> dict:
    """(문장, 값) -> 검사가 비교한 계정 이름."""
    replay = json.loads(experiment.REPLAY.read_text(encoding='utf-8'))
    found = {}
    for check in replay['checks']:
        for item in check['attempts'][0]['old']:
            if item['status'] == '지금도 불일치':
                finding = to_finding(item['claim'], item['now_verdict'])
                found[finding.quote, finding.wrong] = item['now_verdict'].get('account_nm') or item['claim']['item']
    return found


def readable(value: str) -> str:
    number = one(value)
    if number and number.unit == '원' and abs(number.value) >= 100_000_000:
        return f'{value} (약 {number.value / 100_000_000:,.1f}억원)'
    return value


def section_citations(document: Document, quote: str) -> list[str]:
    sections = {u.section for u in document.locate(quote)}
    return list(dict.fromkeys(i for u in document.units if u.section in sections
                              for group in re.findall(r'\[([^\]\n]*)\]', u.text) for i in re.findall(r'S\d+', group)))


def source_lines(text: str, wrong: str) -> list[str]:
    """근거 글에서 틀렸다고 한 값과 같은 숫자 둘레를 잘라낸다. 단위가 달라 환산해야 하는 경우도 본다."""
    target, hint = one(wrong), table_hint(text)
    lines, last = [], -AROUND
    for match in NUMBER.finditer(text):
        written = match.group().strip()
        candidates = numbers(written) + (numbers(written, hint) if hint else [])
        if not any(n.unit in ('', target.unit) and abs(abs(n.value) - abs(target.value))
                   <= max(n.precision, target.precision) / 2 for n in candidates):
            continue
        if match.start() - last < AROUND:
            continue
        last = match.start()
        before = ' '.join(text[max(0, match.start() - AROUND):match.start()].split())
        after = ' '.join(text[match.end():match.end() + AROUND // 2].split())
        lines.append(f'…{before} **{written}** {after}…')
        if len(lines) == 2:
            break
    return lines


def context(document: Document, quote: str) -> str:
    """지적 문장과 앞뒤 두 문장. 지적 문장은 굵게."""
    located = document.locate(quote)
    positions = [document.units.index(u) for u in located]
    if not positions:
        return f'**{quote}**'
    window = document.units[max(0, positions[0] - 2):positions[-1] + 3]
    return '\n>\n> '.join(f'**{u.text}**' if u in located else u.text for u in window if u.kind != 'heading')


def card(number: int, case, finding, account: str) -> str:
    document = Document.parse(case.draft)
    sources = []
    for evidence_id in section_citations(document, finding.quote):
        for line in source_lines(case.evidence.get(evidence_id, ''), finding.wrong):
            sources.append(f'- **{evidence_id}** {line}')
    section = document.locate(finding.quote)
    return '\n'.join([
        f'## {number}. {case.company}' + (f' · {section[0].section}' if section else ''),
        '', f'> {context(document, finding.quote)}', '',
        f'- 검사가 틀렸다고 한 값: **{finding.wrong}**',
        f'- 검사가 맞다고 본 값: **{readable(finding.expected or "없음")}** (비교한 계정: {account})',
        f'- 검사 설명: {finding.detail}', '',
        '**보고서가 인용한 출처에서 검사가 틀렸다고 한 값과 같은 숫자가 있는 곳**', '',
        '\n'.join(sources[:4]) or '- (같은 절에서 인용한 출처에는 없음)', ''])


def main() -> None:
    cases = experiment.load_cases()
    pool = [(case, finding) for case in cases[SEEN:] for finding in case.findings]
    picked = random.Random(SEED).sample(pool, SIZE)
    names = accounts()
    out = ROOT / 'data' / 'office' / 'step1'
    header = (f'# 지적 {SIZE}건 판정\n\n남은 지적 {len(pool)}건에서 무작위로 뽑았어요(시드 {SEED}). '
              '굵은 문장이 검사에 걸린 문장이에요.\n\n'
              '각 번호마다 셋 중 하나를 골라 주세요.\n\n'
              '- **진짜 오류**: 보고서 문장이 틀렸다\n'
              '- **오탐**: 보고서 문장은 맞고 검사가 잘못 잡았다 (다른 항목·부문의 값과 비교한 경우 등)\n'
              '- **모름**: 여기 보이는 것만으로는 판단할 수 없다\n\n')
    body = '\n---\n\n'.join(card(n, case, finding, names.get((finding.quote, finding.wrong), ''))
                            for n, (case, finding) in enumerate(picked, start=1))
    (out / 'sample10.md').write_text(header + body, encoding='utf-8')
    key = [{'번호': n, 'run_id': case.run.run_id, '회사': case.company, '문장': finding.quote,
            '값': finding.wrong, '확인값': finding.expected} for n, (case, finding) in enumerate(picked, start=1)]
    (out / 'sample10.json').write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding='utf-8')
    print(out / 'sample10.md')


if __name__ == '__main__':
    main()
