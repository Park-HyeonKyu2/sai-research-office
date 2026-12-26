"""검사기 측정 도구. 검사기와 DB를 부르지 않는 부분만 시험한다."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'evaluation' / 'gold'))

import build  # noqa: E402
import measure  # noqa: E402


def claim(number, text, token, value, item):
    return {'id': number, 'text': text, 'item': item, 'value': value, 'value_text': token, 'unit': '원'}


CLAIMS = [claim('C1', '매출은 15,250원이고', '15,250', 15250.0, '매출'),
          claim('C2', '원가는 12,750원입니다.', '12,750', -12750.0, '원가'),
          claim('C3', '전기 매출은 13,125원입니다.', '13,125', 13125.0, '매출')]
SENTENCE = '매출은 15,250원이고 원가는 12,750원입니다.'
ITEM = {'kind': 'injected', 'expected': '12,750원', 'wrong': '17,750원', 'sentence': SENTENCE,
        'edits': [{'before': SENTENCE, 'after': SENTENCE.replace('12,750', '17,750')}],
        'claim': {**CLAIMS[1], 'value': -17750.0, 'value_text': '17,750'}}


def test_claims_in_the_changed_sentence_follow_the_change():
    changed = measure.mutated_claims(build, CLAIMS, ITEM)
    assert changed[1] == {**CLAIMS[1], 'text': '원가는 17,750원입니다.', 'value_text': '17,750', 'value': -17750.0}
    assert changed[0] == CLAIMS[0] and changed[2] == CLAIMS[2]
    assert measure.mutated_claims(build, CLAIMS, {**ITEM, 'kind': 'clean'}) == CLAIMS


def test_the_claim_under_test_is_found_before_and_after():
    assert measure.target_of(CLAIMS, ITEM) == CLAIMS[1]
    detail = {'claims': [{**CLAIMS[1], 'id': 'C9', 'text': '원가는 17,750원입니다.', 'value': -17750.0}],
              'verdicts': [{'claim_id': 'C9', 'label': 'mismatch'}]}
    wanted = measure.mutated_claims(build, CLAIMS, ITEM)[1]
    found, verdict = measure.verdict_of(detail, wanted)
    assert measure.row({**ITEM, 'id': 'i', 'split': 'dev', 'mutation': 'typo'}, found, verdict)['label'] == 'mismatch'
    assert measure.verdict_of({'claims': [], 'verdicts': []}, wanted) == (None, None)


def test_a_changed_value_that_the_checker_rewrote_is_not_counted():
    rewritten = {**CLAIMS[1], 'value': -12750.0}       # 후처리가 원래 수로 되돌린 경우
    result = measure.row({**ITEM, 'id': 'i', 'split': 'dev', 'mutation': 'typo'}, rewritten, {'label': 'match'})
    assert result['label'] == 'altered'
