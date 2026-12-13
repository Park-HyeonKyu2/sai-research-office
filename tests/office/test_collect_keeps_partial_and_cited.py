import inspect

from sai_research_office.backends import LiveBackend


def test_office_collection_keeps_partial_answers_and_checks_sentences():
    source = inspect.getsource(LiveBackend._collect_tools)
    assert 'keep_partial=True' in source
    assert 'with cited_findings():' in source


def test_collection_check_trusts_sentences_verified_while_writing():
    source = inspect.getsource(LiveBackend._verify_numbers)
    assert 'cited_detail(checks)' in source and 'checks = [] if final' in source
