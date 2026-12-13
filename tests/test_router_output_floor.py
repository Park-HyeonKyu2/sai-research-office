"""Office 예산 예약 경로에서 모델의 최소 출력 한도가 예약 상한을 넘지 않는지 (모델 호출 없음)."""
from types import SimpleNamespace

import pytest

from fin_research.llm import router
from fin_research.llm.budget import BudgetCallbackHandler
from fin_research.llm.client import get_chat_model


def build(monkeypatch, budget):
    monkeypatch.setenv('OPENAI_API_KEY', 'test-key')
    seen = {}

    def capture(name, **options):
        seen.update(options)
        return get_chat_model(name, **options)

    monkeypatch.setattr(router, 'get_chat_model', capture)
    model = router.get_llm_for_role('writer', budget=budget, model_key='gpt6')
    handler = next((c for c in seen.get('callbacks', []) if isinstance(c, BudgetCallbackHandler)), None)
    return model, handler


def test_reserved_call_is_not_raised_above_the_reserved_output_limit(monkeypatch):
    budget = SimpleNamespace(supports_reservations=True)
    model, handler = build(monkeypatch, budget)
    assert model.max_tokens <= handler.output_limit


@pytest.mark.parametrize('budget', [None])
def test_plain_call_keeps_the_model_minimum(monkeypatch, budget):
    model, _ = build(monkeypatch, budget)
    assert model.max_tokens >= 16000
