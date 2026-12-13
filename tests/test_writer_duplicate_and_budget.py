"""서진시스템 실행 26398cc0: 보강 단계가 절 전체를 다시 써서 같은 문단이 두 번 실리고,
'[예산 초과]' 내부 메모가 보고서에 나온 문제 (가짜 LLM)."""

import asyncio
import os
from unittest.mock import patch

from langchain_core.messages import AIMessage

os.environ.setdefault("OPENAI_API_KEY", "sk-test-dummy")

from fin_research.research.nodes import writer
from fin_research.research.nodes.outline import build_outline
from fin_research.research.nodes.writer import insufficient_text, new_sentences, writer_node
from fin_research.research.state import Brief, EvidenceRef, Finding, QuestionFinding, SubTopic

BUDGET = ("[예산 초과] D의 document_research_round_1 호출 예약이 부족합니다. 입력 예상 12,895 + 출력 상한 4,096 "
          "= 16,991토큰, 담당자 가용 0, 전체 가용 502,481토큰입니다.")
WRITTEN = ("당기말 단기차입금은 622,834,433천원, 단기사채는 42,000,000천원이며, 전기말에는 각각 412,536,505천원과 "
           "51,100,000천원입니다 [S66]. 지배기업의 제9차 전환사채 만기일은 2026.12.23입니다 [S56].")
NEW = "장기차입부채 내역에는 장기사채 85,000,000천원과 신주인수권부사채 47,062,062천원이 기재되어 있습니다 [S79]."
REWRITE = ("당기말 단기차입금은 622,834,433천원, 단기사채는 42,000,000천원으로 기재되어 있으며, 전기말 금액은 "
           "각각 412,536,505천원과 51,100,000천원입니다 [S66]. 제9차 전환사채는 2026.12.23 만기입니다 [S56]. " + NEW)


def test_new_sentences_drops_a_rewrite_of_what_is_already_written():
    assert new_sentences(REWRITE, WRITTEN) == NEW


def test_new_sentences_keeps_a_sentence_without_numbers_only_if_it_is_new():
    reason = "회사는 운전자금 수요 증가로 단기차입금이 늘었다고 설명했습니다 [S66]."
    assert new_sentences(reason, WRITTEN) == reason
    assert new_sentences(reason, WRITTEN + " " + reason) == ""


def test_a_budget_note_is_not_copied_into_an_empty_section():
    text = insufficient_text([Finding(subtopic_id="risk", status="insufficient_evidence", summary="",
                                      limitations=[BUDGET, "미해결 질문: 소송사건의 건수는?"])])
    assert "[예산 초과]" not in text and "토큰" not in text
    assert "조사 예산 안에서 이 항목을 조사하지 못했습니다" in text


def test_the_section_has_no_repeated_paragraph_and_the_gap_list_comes_last():
    subtopics = [SubTopic(id="stability", title="재무 안정성", questions=["차입금은?"])]
    brief = Brief(company="서진시스템", corp_code="00838005", years=[2025], objective="목적", subtopics=subtopics)
    finding = Finding(
        subtopic_id="stability", status="partial", summary=WRITTEN + " " + NEW, evidence_ids=["S56", "S66", "S79"],
        sources=[EvidenceRef(id=i, quote="x") for i in ("S56", "S66", "S79")],
        limitations=["차입부채 변동 사유는 확인할 수 없습니다.", BUDGET],
        question_results=[QuestionFinding(question="차입금은?", status="partial", sentence_checks=[
            {"text": WRITTEN, "passed": True}, {"text": NEW, "passed": True}])])
    answers = []

    class FakeWriter:
        async def ainvoke(self, messages):
            prompt = messages[-1].content
            answers.append(REWRITE if "[빠진 조사 내용]" in prompt else WRITTEN)
            return AIMessage(answers[-1])

    current = {"brief": brief, "findings": [finding], "outline": build_outline({"brief": brief, "findings": [finding]})}
    with patch.object(writer, "get_llm_for_role", return_value=FakeWriter()), \
            patch.object(writer, "load_prompt", return_value="SYSTEM"):
        report = asyncio.run(writer_node(current, {})).update["report"]
    body = report.split("## 재무 안정성\n\n")[1].split("\n\n## ")[0]

    assert REWRITE in answers  # 보강 단계가 실제로 절 전체를 다시 쓴 답을 받은 경우
    assert body.count("622,834,433") == 1 and body.count("85,000,000") == 1
    assert body.rstrip().endswith("- 차입부채 변동 사유는 확인할 수 없습니다.")
    assert "[예산 초과]" not in report


# 서진시스템 재실행 ba41dcd3: 한계 목록의 문장형·명사형 중복과, 보강 문장이 '확인하지 못했습니다' 뒤에 붙은 순서
from fin_research.research.nodes.writer import _INTERNAL_NOTE, distinct_notes, insert_before_gaps


def test_a_noun_form_limit_is_dropped_when_the_sentence_form_is_listed():
    notes = ["전체 차입부채의 만기 구간별 상환액 또는 상환 일정은 확인되지 않습니다.",
             "단기·장기 차입금의 금융기관별 잔액과 만기, 금리 및 상환 조건은 확인되지 않습니다.",
             "전체 차입부채의 만기 구간별 상환액 또는 상환 일정",
             "단기·장기 차입금의 금융기관별 잔액과 만기, 금리 및 상환 조건"]
    assert distinct_notes(notes) == notes[:2]
    assert distinct_notes(["감사의견 근거 없음", "소송 근거 없음"]) == ["감사의견 근거 없음", "소송 근거 없음"]


def test_a_db_lookup_miss_is_an_internal_note():
    assert _INTERNAL_NOTE.search("2025년 재무 DB 조회에서 '차입금' 계정을 찾지 못했습니다.")
    assert not _INTERNAL_NOTE.search("차입부채 변동 사유는 확인할 수 없습니다.")


PROFIT = ("부분 확인된 결과입니다.\n\n연결 당기순손실은 -102,420,702,080원 [S5]입니다. ROE는 -12.70% [S5]입니다.\n\n"
          "영업비용과 사업부문·제품별 변동 이유, 영업외손익 항목별 변동 이유는 확인하지 못했습니다.")
FX = "금융수익은 68,059,768천원으로 전기의 146,053,566천원보다 감소했습니다 [S54]."


def test_added_sentences_go_before_the_closing_gap_paragraph():
    result = insert_before_gaps(PROFIT, FX)
    assert result.index(FX) < result.index("확인하지 못했습니다")
    assert result.endswith("영업외손익 항목별 변동 이유는 확인하지 못했습니다.")
    assert "\n\n" + FX + "\n\n영업비용과" in result


def test_added_sentences_go_before_gap_sentences_inside_a_paragraph():
    text = "현금및현금성자산은 32,068,809,373원 [S27]입니다. 주요 투자 내역은 확인하지 못했습니다."
    assert insert_before_gaps(text, FX) == f"현금및현금성자산은 32,068,809,373원 [S27]입니다. {FX} 주요 투자 내역은 확인하지 못했습니다."


def test_without_a_closing_gap_sentence_it_appends_at_the_end():
    text = "현금및현금성자산은 32,068,809,373원 [S27]입니다."
    assert insert_before_gaps(text, FX) == f"{text} {FX}"
