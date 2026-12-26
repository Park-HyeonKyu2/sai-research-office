"""reproduce.py 결과로 사람이 판정할 표를 만든다.

still_blocking.csv: 지금도 차단하는 지적 (진짜 오류인지 검사기 오탐인지)
downgraded.csv:     예전에는 차단했고 지금은 경고나 일치인 지적 (진짜 오류가 빠져나갔는지)
판정 칸은 비워 둔다. 사람의 정답 기준이므로 AI의 의견을 미리 넣지 않는다.
"""
import csv
import json
import re
from collections import Counter
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / 'data' / 'office' / 'step1'
data = json.loads((OUT / 'replay.json').read_text(encoding='utf-8'))

KINDS = (('부문·회사·거래처별', '부문·거래처별 수치'), ('특정 변동 요인', '특정 변동 요인'),
         ('반올림 당기·전기', '반올림한 값끼리의 차이'), ('원문 주석 표', '주석 표에 같은 숫자'),
         ('에 같은 숫자', '인용 원문에 같은 숫자'))


def kind(explanation):
    return next((name for mark, name in KINDS if mark in explanation), '그 밖')


def evidence_lines(sentence, value, evidences):
    """문장이 인용한 근거에서 주장 숫자가 있는 줄을 뽑는다. 없으면 근거 앞부분을 보인다."""
    by_id = {e.get('evidence_id'): e.get('text') or '' for e in evidences}
    digits = (value or '').lstrip('-△')
    found = []
    for eid in dict.fromkeys(re.findall(r'S\d+', sentence)):
        text = by_id.get(eid)
        if not text:
            continue
        lines = text.splitlines()
        hits = [i for i, line in enumerate(lines) if digits and digits in line]
        if hits:
            start = max(0, hits[0] - 2)
            found.append(f'[{eid}] ' + ' / '.join(x.strip() for x in lines[start:hits[0] + 2] if x.strip())[:500])
        else:
            found.append(f'[{eid}] (같은 숫자 없음) ' + ' '.join(text.split())[:250])
    return '\n'.join(found[:4])


def key_of(check, claim):
    return (check['company'], claim['text'], claim['item'], claim['value_text'])


# 수정 방식 비교 실험의 출발점이 되는 지적: 첫 검사에서 지금도 차단하는 것.
priority = {key_of(c, i['claim']) for c in data['checks']
            for i in c['attempts'][0]['old'] if i['status'] == '지금도 불일치'}
rows = {'still_blocking': {}, 'downgraded': {}}
instances = Counter()
for check in data['checks']:
    for attempt in check['attempts']:
        for item in attempt['old']:
            claim, verdict = item['claim'], item['now_verdict']
            name = 'still_blocking' if item['status'] == '지금도 불일치' else 'downgraded'
            if name == 'downgraded':
                instances[(item['status'], kind(verdict['explanation']) if item['status'] == '지금은 경고' else '-')] += 1
            key = key_of(check, claim)
            row = rows[name].setdefault(key, {
                '우선': '먼저' if name == 'still_blocking' and key in priority else '',
                '회사': check['company'], '주장 문장': claim['text'], '항목': claim['item'],
                '주장 값': f"{claim['value_text']} {claim['unit']}",
                '지금 상태': item['status'],
                '비교한 DB 계정': item['old_verdict'].get('account_nm') or '',
                '그때 검사 설명': item['old_verdict']['explanation'],
                '지금 검사 설명': verdict['explanation'],
                '근거 줄': evidence_lines(claim['text'], claim['value_text'], check['evidences']),
                '나온 곳': [], '판정(진짜 오류/검사기 오탐/판단 불가)': '', '메모': ''})
            row['나온 곳'].append(f"{check['run_id'][:8]} {attempt['attempt']}차")

for name, table in rows.items():
    ordered = sorted(table.values(), key=lambda r: (r['우선'] != '먼저', r['지금 상태'], r['회사'], r['주장 문장']))
    with (OUT / f'{name}.csv').open('w', encoding='utf-8-sig', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=['번호', *ordered[0]])
        writer.writeheader()
        for number, row in enumerate(ordered, start=1):
            writer.writerow({'번호': number, **row, '나온 곳': ', '.join(row['나온 곳'])})
    print(name, '중복 뺀', len(ordered), '건 / 나온 횟수', sum(len(r['나온 곳']) for r in ordered))

first = [c for c in data['checks'] if c['attempts'][0]['now_blocking']]
print('첫 검사에서 지금도 차단하는 실행', len(first), '회사', len({c['company'] for c in first}))
first_keys = {(c['company'], i['claim']['text'], i['claim']['item'], i['claim']['value_text'])
              for c in first for i in c['attempts'][0]['old'] if i['status'] == '지금도 불일치'}
print('그 실행들의 첫 검사 차단 지적(중복 뺀)', len(first_keys))
print('낮아진 지적의 종류:', instances.most_common())
