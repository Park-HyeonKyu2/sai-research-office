from fin_research.research.note_coverage import is_covered, uncovered_notes


def note(text, passed=True):
    return {'text': text, 'passed': passed}


def test_number_in_report_means_the_sentence_was_used():
    assert is_covered('보증금액은 64,338,518천원입니다 [S3].', '차입금 연대보증 64338518천원을 제공했습니다.')
    assert not is_covered('보증금액은 64,338,518천원입니다 [S3].', '보증을 제공했습니다.')


def test_sentence_without_numbers_uses_wording_overlap():
    said = '자산이 늘어난 것은 증자로 취득한 공동기업투자주식이 늘었기 때문이라고 설명했습니다.'
    assert is_covered(said, '증자로 취득한 공동기업투자주식이 늘어 자산이 증가했다고 설명했습니다.')
    assert not is_covered(said, '리스크는 소송이 없습니다.')


def test_missing_notes_come_back_by_section_and_reasons_first():
    notes = [('a', note('주석 표에서 접대비는 당기 147,933천원으로 표시되어 있습니다.')),
             ('a', note('회사는 신규 계약으로 보증 5,251,159천원을 제공했다고 설명했습니다 [S1].')),
             ('a', note('확인하지 못했습니다.', False)),
             ('b', note('감사의견은 적정의견으로 기재되어 있습니다 그 밖의 말도 있습니다.'))]
    found = uncovered_notes(notes, {'a': '수익성', 'b': '리스크'}, {'수익성': '매출은 늘었습니다.', '리스크': '감사의견은 적정의견으로 기재되어 있습니다.'})
    assert [n['text'][:6] for n in found['수익성']] == ['회사는 신규', '주석 표에서']
    assert '리스크' not in found
