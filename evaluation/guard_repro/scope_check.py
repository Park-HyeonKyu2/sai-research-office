"""실제 보고서 30건에서 패치 핵심의 단위 나누기·위치 찾기·범위 확장을 점검한다. AI를 부르지 않는다."""
import json
import sqlite3
import statistics
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))

from agent_guard import Document, Finding  # noqa: E402
from agent_guard.numbers import one  # noqa: E402
from agent_guard.recovery import PatchRecovery  # noqa: E402

data = json.loads((ROOT / 'data/office/step1/replay.json').read_text(encoding='utf-8'))
db = sqlite3.connect(f"file:{(ROOT / 'data/office/office_old.sqlite3').as_posix()}?mode=ro", uri=True)
drafts = {}
for (text,) in db.execute('select state from runs'):
    state = json.loads(text)
    for entry in state.get('guard_history', []):
        if entry['stage'] == 'report' and entry['attempt'] == 1 and not entry.get('skipped'):
            drafts.setdefault(state['run_id'], entry['artifact'])

recovery = PatchRecovery(author=None, protected_titles=('검증된 수치 장부', '재무제표 원문', '검토 메모'))
tally, sizes, reasons, samples = Counter(), [], Counter(), []
for check in data['checks']:
    attempt = check['attempts'][0]
    if not attempt['now_blocking']:
        continue
    document = Document.parse(drafts[check['run_id']][check['key']])
    assert all(document.text[u.start:u.end] == u.text for u in document.units)
    tally['보고서'] += 1
    tally['단위'] += len(document.units)
    findings = []
    for item in attempt['old']:
        if item['status'] != '지금도 불일치':
            continue
        claim, verdict = item['claim'], item['now_verdict']
        wrong = f"{claim['value_text'] or format(claim['value'], ',.0f')}{claim['unit']}"
        value = verdict['db_value_won']
        percent = claim['unit'].startswith('%')
        expected = None if value is None else (f'{value:.2f}{claim["unit"]}' if percent else f'{int(value):,}원')
        tally['지적'] += 1
        tally['틀린 값을 읽음'] += one(wrong) is not None
        tally['확정 값을 읽음'] += expected is not None and one(expected) is not None
        finding = Finding('replay', 'mismatch', claim['text'], True, quote=claim['text'], wrong=wrong, expected=expected)
        located = document.locate(claim['text'])
        tally['위치: 한 단위' if len(located) == 1 else '위치: 여러 단위' if located else '위치: 못 찾음'] += 1
        findings.append(finding)
    targets, missing = recovery.scope(document, findings)
    must = [t for t in targets.values() if t.must_answer]
    sizes.append((len(findings), sum(t.flagged for t in must), len(must), len(document.units)))
    for target in must:
        if not target.flagged:
            reasons['+'.join(target.reasons)] += 1
            if len(samples) < 6 and 'derived' in target.reasons:
                samples.append((target.findings[0].wrong, target.unit.text[:130]))

print(dict(tally))
print('보고서마다 (지적 수, 지적 단위, 답해야 하는 단위, 전체 단위) 중앙값:',
      tuple(statistics.median(column) for column in zip(*sizes)))
print('지적 밖에서 넓힌 단위:', dict(reasons), '/ 최대 답해야 하는 단위', max(s[2] for s in sizes))
for wrong, text in samples:
    print(' 파생 후보 | 틀린 값', wrong, '|', text)
