"""reproduce.py 결과를 요약한다."""
import json
from collections import Counter
from pathlib import Path

data = json.loads((Path(__file__).resolve().parents[2] / 'data' / 'office' / 'step1' / 'replay.json')
                  .read_text(encoding='utf-8'))
runs, status, changed, extra = Counter(), Counter(), Counter(), Counter()
claims = kept = 0
for check in data['checks']:
    first, last = check['attempts'][0], check['attempts'][-1]
    a, b = bool(first['now_blocking']), bool(last['now_blocking'])
    runs['첫 검사·재검사 모두 차단' if a and b else '첫 검사만 차단(재검사 통과)' if a
         else '첫 검사 통과, 재검사만 차단' if b else '둘 다 통과'] += 1
    for attempt in check['attempts']:
        claims += attempt['claims']
        kept += attempt['kept']
        changed.update(attempt['changed'])
        for item in attempt['old']:
            status[(attempt['attempt'], item['status'])] += 1
        for issue in attempt['new_only']:
            extra[(attempt['attempt'], issue['code'])] += 1
print('실행별:', dict(runs))
print('예전 차단 지적의 지금 상태:', sorted(status.items()))
print(f'주장 {claims}개 중 지금도 남은 것 {kept}개, 판정이 달라진 것:', dict(changed.most_common()))
print('예전에 없던 차단:', sorted(extra.items()))
print('계정 출처:', Counter(data['sources'].values()))
for check in data['checks']:
    for attempt in check['attempts']:
        for issue in attempt['new_only'][:2]:
            extra_line = f"{check['company']} {attempt['attempt']}차 [{issue['code']}] {issue['detail'][:110]} | {str(issue.get('location'))[:90]}"
            print(' -', extra_line)
