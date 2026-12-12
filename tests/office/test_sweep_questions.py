from fin_research.research.nodes.brief import build_brief, load_template
from fin_research.research.nodes.clarify import ClarifyResult


def test_sweep_questions_follow_the_first_two_questions():
    clarify = ClarifyResult(need_clarification=False, company='합성기업', corp_code='00000001', years=[2025])
    brief = build_brief(None, clarify, load_template())
    topics = {t.id: t.questions for t in brief.subtopics}
    assert '경영진단 및 분석의견' in topics['profitability'][2]
    assert '자본변동표' in topics['stability'][2]
    assert '재무위험관리' in topics['risk'][2]
    assert all(len(q) == len(set(q)) for q in topics.values())
