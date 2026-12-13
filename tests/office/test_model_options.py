"""AI별 모델 선택지 조회: 설정 파일의 모델만 보여 주고 API 키 값은 내보내지 않는다."""
from fastapi.testclient import TestClient

from sai_research_office.api import create_app
from sai_research_office.model_options import agent_model_options
from sai_research_office.service import OfficeService
from sai_research_office.store import RunStore

CONFIG = {'models': {
    'large': {'model': 'gpt-6-luna'},
    'gpt6': {'model': 'gpt-6-luna', 'api_key_env': 'OPENAI_API_KEY'},
    'claude': {'provider': 'anthropic', 'model': 'claude-haiku-5-5', 'model_env': 'ANTHROPIC_MODEL'},
    'gemini': {'provider': 'google', 'model': 'gemini-3.5-flash-lite'},
    'qwen': {'model': 'Qwen/Qwen3.5-4B'},
    'embedding': {'model': 'text-embedding-3-small'},
}}


def test_options_list_only_agent_models_with_key_readiness_and_no_key_values():
    env = {'OPENAI_API_KEY': 'sk-secret-value', 'ANTHROPIC_MODEL': 'claude-sonnet-5-5', 'GEMINI_API_KEY': ' '}
    result = agent_model_options(CONFIG, env)
    assert result['default'] == 'gpt6' and result['agents'] == ['B', 'C', 'D', 'E', 'F']
    assert result['options'] == [
        {'key': 'gpt6', 'label': 'GPT', 'model': 'gpt-6-luna', 'key_ready': True, 'key_env': 'OPENAI_API_KEY'},
        {'key': 'claude', 'label': 'Claude', 'model': 'claude-sonnet-5-5', 'key_ready': False, 'key_env': 'ANTHROPIC_API_KEY'},
        {'key': 'gemini', 'label': 'Gemini', 'model': 'gemini-3.5-flash-lite', 'key_ready': False, 'key_env': 'GEMINI_API_KEY'},
    ]
    assert 'sk-secret-value' not in repr(result)


def test_models_endpoint_reads_the_repository_config_without_creating_runs(tmp_path, monkeypatch):
    monkeypatch.setenv('OPENAI_API_KEY', 'sk-test-only')
    service = OfficeService(RunStore(tmp_path))
    with TestClient(create_app(service=service)) as client:
        response = client.get('/api/office/models')
    assert response.status_code == 200
    body = response.json()
    keys = [option['key'] for option in body['options']]
    assert keys[0] == 'gpt6' and set(keys) <= {'gpt6', 'claude', 'gemini', 'deepseek'}
    assert body['options'][0]['key_ready'] is True
    assert 'sk-test-only' not in response.text
    assert service.store.list_runs() == []
