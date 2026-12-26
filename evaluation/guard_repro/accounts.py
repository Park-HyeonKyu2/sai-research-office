"""보고서 작성 때 쓴 것과 같은 계정 행을 가져온다. 검색 색인은 만들지 않는다(임베딩 호출 방지)."""
from __future__ import annotations

STORES: dict[str, object] = {}
SOURCES: dict[str, str] = {}


def account_store(target):
    from sai_research_office.backends import resolved
    if target.key not in STORES:
        from fin_research.api.data_source import RunAccountStore, check_structured, verify_rows
        search = resolved(target).target
        rows, state = check_structured(search)
        SOURCES[target.key] = 'Supabase'
        if state['status'] != 'loaded':
            from fin_research.ingestion.dart_client import DartClient
            from fin_research.api.data_source import fetch_target_accounts
            client = DartClient.from_environment()
            rows = verify_rows(search, fetch_target_accounts(client, search))
            SOURCES[target.key] = 'OpenDART'
        STORES[target.key] = RunAccountStore(search, rows)
    return STORES[target.key]
