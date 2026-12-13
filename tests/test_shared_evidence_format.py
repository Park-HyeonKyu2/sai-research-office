from fin_research.evidence.models import EvidenceCandidate
from fin_research.research.multi_tool_adapter import evidence_candidate


class Context:
    def model_dump_json(self):
        return "{}"


def test_calculated_evidence_keeps_its_format_and_needs_no_page():
    calc = {"source_file": "calc", "chunk_id": "calc:x", "text": "{}", "source_format": "calc"}
    registered = EvidenceCandidate.model_validate(evidence_candidate(calc, Context()))
    assert registered.source_format == "calc"


def test_database_account_id_survives_registration():
    row = {"source_file": "fin.dart_financial_accounts", "chunk_id": "a", "text": "t",
           "metadata": {"account_id": "ifrs-full_TradeAndOtherCurrentReceivables"}}
    registered = EvidenceCandidate.model_validate(evidence_candidate(row, Context()))
    assert registered.model_dump()["account_id"] == "ifrs-full_TradeAndOtherCurrentReceivables"
