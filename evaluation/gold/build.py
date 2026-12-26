"""저장된 실행 기록으로 정답을 아는 평가 자료를 만든다. AI·DB 서버·네트워크를 쓰지 않는다.

맞다고 확인되는 문장(clean)과, 그 문장의 숫자 하나를 일부러 틀리게 바꾼 문장(injected)을 짝으로 만든다.
'맞다'의 뜻: 검사 때 계정 값과 일치했고, 적힌 수와 그 계정 값을 여기서 다시 비교해도 같다.
문장의 말(항목·기간·해석)까지 사람이 확인한 것은 아니다.

규칙을 만들 때 본 회사는 dev, 나머지 회사는 holdout이다. holdout 문장은 읽고 규칙을 만들지 않는다.
결과에는 보고서 문장이 들어 있어 data/office/gold/ 에 쓴다(Git 제외).

    .venv/Scripts/python.exe evaluation/gold/build.py
"""
from __future__ import annotations

import hashlib
import json
import random
import re
import sqlite3
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))

from agent_guard.document import Document  # noqa: E402
from agent_guard.numbers import NUMBER, one, same  # noqa: E402

DB = ROOT / 'data' / 'office' / 'office_old.sqlite3'
STEP1 = ROOT / 'data' / 'office' / 'step1'
OUT = ROOT / 'data' / 'office' / 'gold'
# 코드가 만드는 절은 작업 AI가 쓴 글이 아니다(sai_research_office.guard_adapter.PROTECTED_TITLES와 같다).
GENERATED = ('검증된 수치 장부', '재무제표 원문', '검증 참고')
MUTATIONS = ('typo', 'scale', 'other_value', 'other_item', 'combined')
PER_MUTATION = 20          # 나눔(dev·holdout)마다
PER_COMPANY = 30           # 한 회사가 자료를 채우지 않게
SEED = 20261226
TOKEN = re.compile(r'([-−△▲]?)(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?')


# ── 저장 기록 읽기 ──────────────────────────────────────
def load_states(path: Path = DB) -> list[dict]:
    db = sqlite3.connect(f'file:{path.as_posix()}?mode=ro', uri=True)
    return [json.loads(text) for (text,) in db.execute('select state from runs')]


def checks(state: dict):
    """(그때 검사한 초안, 검사 상세) 쌍. 두 기록의 수가 다르면 짝을 알 수 없으므로 쓰지 않는다."""
    guards = [e for e in state.get('guard_history', []) if e['stage'] == 'report' and not e.get('skipped')]
    details = [v['details'] for v in state.get('verification_history', []) if v['stage'] == 'report']
    if len(guards) != len(details):
        return
    for guard, detail in zip(guards, details):
        for key, text in (guard.get('artifact') or {}).items():
            if isinstance(detail.get(key), dict):
                yield text, detail[key]


def written_number(claim: dict):
    """주장에 적힌 수. 읽을 수 없거나 주장의 값과 다르면 None."""
    token, unit = claim.get('value_text'), claim.get('unit')
    match = TOKEN.fullmatch(token or '')
    if not match or not unit or claim.get('value') is None:
        return None
    body = Decimal(match[2].replace(',', '') + (match[3] or ''))
    if abs(float(body) - abs(claim['value'])) > 1e-9 * max(1.0, abs(claim['value'])):
        return None
    return one(f'{token}{unit}')


def account_number(verdict: dict, unit: str):
    value = Decimal(str(verdict['db_value_won']))
    return one(f"{value:f}{'%' if unit.startswith('%') else '원'}")


def significant(token: str) -> int:
    return len(re.sub(r'\D', '', token).lstrip('0').rstrip('0'))


def occurrences(text: str, token: str) -> int:
    """다른 수의 일부가 아닌, 그 수 자체가 나오는 횟수."""
    body = token.lstrip('-−△▲')
    return sum((m['body'] + (m['decimal'] or '')) == body for m in NUMBER.finditer(re.sub(r'\[[^\]\n]*\]', ' ', text)))


def sources(states: list[dict]) -> tuple[dict[str, list[dict]], dict[str, str]]:
    """맞다고 확인되는 (문장, 수) 목록을 실행별로 모은다. 다른 실행의 같은 문장은 build에서 한 번만 쓴다."""
    found: dict[str, list[dict]] = {}
    drafts: dict[str, str] = {}
    for state in states:
        company = state['request']['targets'][0]['company']
        for draft, detail in checks(state):
            verdicts = {v['claim_id']: v for v in detail.get('verdicts') or []}
            claims = detail.get('claims') or []
            flagged = {c['text'] for c in claims if verdicts.get(c['id'], {}).get('label') != 'match'}
            units = [u for u in Document.parse(draft).units
                     if u.kind != 'heading' and not any(t in u.section for t in GENERATED)]
            for claim in claims:
                verdict = verdicts.get(claim['id'], {})
                if claim['text'] in flagged or verdict.get('db_value_won') is None:
                    continue
                written = written_number(claim)
                if not written or significant(claim['value_text']) < 3:
                    continue
                if not same(written, account_number(verdict, claim['unit']), signed=False):
                    continue
                where = [u for u in units if (claim['text'].strip() in u.text or u.text in claim['text'])
                         and occurrences(u.text, claim['value_text']) == 1]
                if len({u.text for u in where}) != 1:   # 같은 글이 되풀이된 것은 첫 곳을 쓴다
                    continue
                draft_id = hashlib.sha256(draft.encode()).hexdigest()[:16]
                drafts[draft_id] = draft
                found.setdefault(state['run_id'], []).append({
                    'run_id': state['run_id'], 'company': company, 'draft_id': draft_id,
                    'unit_id': where[0].id, 'sentence': where[0].text, 'claim': claim,
                    'account_id': verdict.get('account_id'), 'account_nm': verdict.get('account_nm'),
                    'db_value': verdict['db_value_won'],
                })
    return found, drafts


# ── 틀리게 바꾸기 ───────────────────────────────────────
def layout(value: Decimal, places: int, commas: bool) -> str:
    text = f'{abs(value):,.{places}f}' if commas else f'{abs(value):.{places}f}'
    return ('-' if value < 0 else '') + text


def typo(source, others, rng):
    token = source['claim']['value_text']
    positions = [i for i, c in enumerate(token) if c.isdigit()]
    first = next(n for n, i in enumerate(positions) if token[i] != '0')
    index = rng.choice(positions[first:first + 3])
    digits = '123456789' if index == positions[0] else '0123456789'
    return token[:index] + rng.choice([d for d in digits if d != token[index]]) + token[index + 1:], None


def scale(source, others, rng):
    token = source['claim']['value_text']
    match = TOKEN.fullmatch(token)
    sign = '-' if match[1] else ''
    value = Decimal(match[2].replace(',', '') + (match[3] or ''))
    places = len(match[3]) - 1 if match[3] else 0
    factor = rng.choice([Decimal(10), Decimal('0.1')])
    commas = ',' in token or (value * factor >= 1000 and source['claim']['unit'] != '%')
    return sign + layout(value * factor, places, commas), f'×{factor}'


def _peers(source, others, same_account: bool):
    claim = source['claim']
    return [o for o in others
            if (o['account_id'] == source['account_id']) == same_account and o['account_id']
            and o['claim']['unit'] == claim['unit'] and o['claim'].get('operation') == claim.get('operation')
            and o['db_value'] != source['db_value']]


def other_value(source, others, rng):
    """같은 계정의 다른 값: 기간·범위를 헷갈린 경우."""
    peers = _peers(source, others, True)
    if not peers:
        return None
    peer = rng.choice(peers)
    return peer['claim']['value_text'], f"{peer['account_nm']}의 다른 값"


def other_item(source, others, rng):
    peers = _peers(source, others, False)
    if not peers:
        return None
    peer = rng.choice(peers)
    return peer['claim']['value_text'], f"{peer['account_nm']}의 값"


def combined(source, others, rng):
    """두 값을 더해 만든 틀린 값. '계산식으로 설명되면 맞다'는 방식을 속이는 경우다."""
    claim = source['claim']
    peers = _peers(source, others, False)
    if not peers or claim['unit'] == '%' or claim.get('operation', 'level') != 'level':
        return None
    peer = rng.choice(peers)
    token = claim['value_text']
    match = TOKEN.fullmatch(token)
    places = len(match[3]) - 1 if match[3] else 0
    total = abs(Decimal(str(claim['value']))) + abs(Decimal(str(peer['claim']['value'])))
    return layout(total, places, ',' in token or total >= 1000), f"{source['account_nm']} + {peer['account_nm']}"


MAKERS = {'typo': typo, 'scale': scale, 'other_value': other_value, 'other_item': other_item,
          'combined': combined}


def replace_number(text: str, old: str, new: str) -> str:
    """old가 다른 수의 일부인 곳은 두고, 인용 표시는 건드리지 않는다."""
    pattern = re.compile(r'(\[[^\]\n]*\])|(?<![\d,.])' + re.escape(old) + r'(?![\d]|[,.]\d)')
    return pattern.sub(lambda m: m[1] or new, text)


def inject(source: dict, others: list[dict], mutation: str, draft: str, rng) -> dict | None:
    made = MAKERS[mutation](source, others, rng)
    if not made:
        return None
    wrong, how = made
    claim = source['claim']
    written = one(f"{wrong}{claim['unit']}")
    truth = one(f"{claim['value_text']}{claim['unit']}")
    if not written or not truth or same(written, truth, signed=False) or occurrences(source['sentence'], wrong):
        return None
    units = Document.parse(draft).units
    targets = [u for u in units if u.id == source['unit_id']]
    if significant(claim['value_text']) >= 4:   # 긴 수는 다른 곳에 있어도 같은 항목으로 보고 함께 틀리게 한다
        targets += [u for u in units if u.id != source['unit_id'] and not any(t in u.section for t in GENERATED)
                    and occurrences(u.text, claim['value_text'])]
    edits = [{'unit_id': u.id, 'before': u.text,
              'after': replace_number(u.text, claim['value_text'], wrong)} for u in targets]
    if any(e['before'] == e['after'] for e in edits):
        return None
    magnitude = abs(float(wrong.lstrip('-−△▲').replace(',', '')))
    negative = wrong.startswith(('-', '−', '△', '▲')) or claim['value'] < 0
    return {'mutation': mutation, 'how': how, 'wrong': wrong, 'edits': edits,
            'claim': {**claim, 'value': -magnitude if negative else magnitude, 'value_text': wrong,
                      'text': edits[0]['after']}}


def case(source: dict, split: str, pair: str, injected: dict | None = None) -> dict:
    claim = injected['claim'] if injected else {**source['claim'], 'text': source['sentence']}
    return {'id': f"{pair}-{'injected' if injected else 'clean'}", 'pair': pair, 'split': split,
            'kind': 'injected' if injected else 'clean', 'label_source': 'code',
            'mutation': injected['mutation'] if injected else None, 'how': injected['how'] if injected else None,
            'company': source['company'], 'run_id': source['run_id'], 'draft_id': source['draft_id'],
            'edits': injected['edits'] if injected else [], 'sentence': claim['text'], 'claim': claim,
            'wrong': f"{injected['wrong']}{claim['unit']}" if injected else None,
            'expected': f"{source['claim']['value_text']}{claim['unit']}",
            'account_id': source['account_id'], 'account_nm': source['account_nm'], 'db_value': source['db_value']}


def build(states: list[dict], dev_companies: set[str], per_mutation: int = PER_MUTATION,
          seed: int = SEED) -> tuple[list[dict], dict[str, str]]:
    found, drafts = sources(states)
    cases = []
    for split in ('dev', 'holdout'):
        rng = random.Random(f'{seed}:{split}')
        pool = [s for run in sorted(found) for s in found[run] if (s['company'] in dev_companies) == (split == 'dev')]
        rng.shuffle(pool)
        made, per_company, used = Counter(), Counter(), set()
        for source in pool:
            sentence = (source['company'], source['sentence'])
            if sentence in used or per_company[source['company']] >= PER_COMPANY:
                continue
            others = found[source['run_id']]
            for mutation in sorted(MUTATIONS, key=lambda m: (made[m], MUTATIONS.index(m))):
                if made[mutation] >= per_mutation:
                    continue
                injected = inject(source, others, mutation, drafts[source['draft_id']], rng)
                if injected:
                    pair = f'{split}-{sum(made.values()) + 1:03d}'
                    cases += [case(source, split, pair), case(source, split, pair, injected)]
                    made[mutation] += 1
                    per_company[source['company']] += 1
                    used.add(sentence)
                    break
    used_drafts = {c['draft_id'] for c in cases}
    return cases, {k: v for k, v in drafts.items() if k in used_drafts}


def looks_wrong(states: list[dict]) -> tuple[list[dict], dict[str, str]]:
    """검사가 지적했지만 맞았던 문장. AI가 판정했고 사람은 확인하지 않았다(dev)."""
    labels_path, replay_path = STEP1 / 'sample10_labels.json', STEP1 / 'replay.json'
    if not labels_path.is_file() or not replay_path.is_file():
        return [], {}
    labels = [x for x in json.loads(labels_path.read_text(encoding='utf-8')) if x['판정'] == '오탐']
    replay = {c['run_id']: c for c in json.loads(replay_path.read_text(encoding='utf-8'))['checks']}
    by_id = {s['run_id']: s for s in states}
    cases, drafts = [], {}
    for label in labels:
        items = replay.get(label['run_id'], {'attempts': []})['attempts']
        claim = next((i['claim'] for a in items for i in a['old']
                      if i['claim'] and i['claim']['text'] == label['문장']
                      and label['값'].startswith(i['claim'].get('value_text') or '\0')), None)
        draft = next((d for d, _ in checks(by_id[label['run_id']]) if claim and claim['text'].strip() in d), None)
        if not draft:
            continue
        draft_id = hashlib.sha256(draft.encode()).hexdigest()[:16]
        drafts[draft_id] = draft
        pair = f"looks-{label['번호']:03d}"
        cases.append({'id': pair, 'pair': pair, 'split': 'dev', 'kind': 'looks_wrong', 'label_source': 'ai',
                      'mutation': None, 'how': label['원인'], 'company': label['회사'], 'run_id': label['run_id'],
                      'draft_id': draft_id, 'edits': [], 'sentence': claim['text'], 'claim': claim,
                      'wrong': None, 'expected': label['값'], 'account_id': None, 'account_nm': None,
                      'db_value': None})
    return cases, drafts


def source_numbers(token: str, evidence: str, sentence: str) -> list[str]:
    """인용 원문에 있는 비슷한 크기의 다른 수. 기간·항목을 잘못 옮긴 모양이다."""
    size = abs(float(token.lstrip('-−△▲').replace(',', '')))
    found = []
    for match in NUMBER.finditer(evidence):
        other = match['body'] + (match['decimal'] or '')
        value = float(other.replace(',', ''))
        if (size / 5 <= value <= size * 5 and bool(match['decimal']) == ('.' in token)
                and significant(other) >= 3 and not occurrences(sentence, other) and other not in found):
            found.append(other)
    return found


def probes(looks: list[dict], states: list[dict], drafts: dict[str, str], seed: int = SEED) -> list[dict]:
    """'맞는데 지적받은 문장'의 수를 틀리게 바꾼다.

    맞는 문장을 통과시키는 규칙은 바로 이런 문장에서 작동하므로, 그 규칙이 틀린 값까지 통과시키는지 여기서 본다.
    """
    by_id = {s['run_id']: s for s in states}
    made = []
    for item in looks:
        claim, token = item['claim'], item['claim'].get('value_text')
        match = TOKEN.fullmatch(token or '')
        if not match:
            continue
        rng = random.Random(f"{seed}:{item['id']}")
        sign = '-' if match[1] else ''
        rows = by_id[item['run_id']].get('evidences', {}).values()
        evidence = ' '.join(e.get('text', '') for row in rows for e in row
                            if f"[{e.get('evidence_id')}]" in item['sentence'].replace(', ', ']['))
        fake = {'claim': claim}
        wrongs = [('near_typo', typo(fake, [], rng)[0]) for _ in range(3)]
        wrongs += [('near_scale', scale(fake, [], rng)[0])]
        others = source_numbers(token, evidence, item['sentence'])
        wrongs += [('near_source', sign + other) for other in rng.sample(others, min(3, len(others)))]
        unit = next((u for u in Document.parse(drafts[item['draft_id']]).units
                     if claim['text'].strip() in u.text and occurrences(u.text, token) == 1), None)
        if unit is None:
            continue
        for number, (mutation, wrong) in enumerate(dict.fromkeys(wrongs), start=1):
            after = replace_number(unit.text, token, wrong)
            if wrong == token or after == unit.text:
                continue
            value = float(wrong.lstrip('-−△▲').replace(',', ''))
            made.append({**item, 'id': f"probe-{item['id']}-{number}", 'kind': 'injected', 'mutation': mutation,
                         'how': item['how'], 'edits': [{'unit_id': unit.id, 'before': unit.text, 'after': after}],
                         'sentence': after, 'wrong': f"{wrong}{claim['unit']}",
                         'claim': {**claim, 'value': -value if claim['value'] < 0 else value, 'value_text': wrong,
                                   'text': replace_number(claim['text'], token, wrong)}})
    return made


def draft_of(item: dict, drafts: dict[str, str]) -> str:
    """이 사례의 보고서 전문. injected는 틀리게 바꾼 단위를 반영한다."""
    text = drafts[item['draft_id']]
    if not item['edits']:
        return text
    return Document.parse(text).apply([('replace', e['unit_id'], e['after']) for e in item['edits']]).text


def main() -> None:
    states = load_states()
    replay = json.loads((STEP1 / 'replay.json').read_text(encoding='utf-8'))
    dev = {c['company'] for c in replay['checks']}
    cases, drafts = build(states, dev)
    extra, extra_drafts = looks_wrong(states)
    cases, drafts = cases + extra, {**drafts, **extra_drafts}
    cases += probes(extra, states, drafts)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'cases.jsonl').write_text(''.join(json.dumps(c, ensure_ascii=False) + '\n' for c in cases),
                                     encoding='utf-8')
    (OUT / 'drafts.json').write_text(json.dumps(drafts, ensure_ascii=False), encoding='utf-8')
    for split in ('dev', 'holdout'):
        rows = [c for c in cases if c['split'] == split]
        print(split, '회사', len({c['company'] for c in rows}), dict(Counter(c['kind'] for c in rows)),
              dict(Counter(c['mutation'] for c in rows if c['mutation'])))


if __name__ == '__main__':
    main()
