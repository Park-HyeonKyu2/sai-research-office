"""화면의 AI별 모델 선택지.

configs/models.yaml에서 구성원(B~F)에게 배정할 수 있는 공급자 모델만 골라 보여 준다.
API 키는 값을 보내지 않고, 서버 환경에 있는지만 알린다. 실제 호출 여부와 키 검사는 여전히 서버 실행 경로가 한다.
"""
import os
from collections.abc import Mapping

# 이전 화면과 같은 네 공급자. large·small은 gpt6과 같은 모델의 호환 키이고, qwen은 주장 추출 전용이라 뺀다.
AGENT_MODEL_KEYS = ('gpt6', 'claude', 'gemini', 'deepseek')
DEFAULT_AGENT_MODEL = 'gpt6'
MODEL_AGENTS = ('B', 'C', 'D', 'E', 'F')
PROVIDER_LABELS = {'openai': 'GPT', 'anthropic': 'Claude', 'google': 'Gemini', 'deepseek': 'DeepSeek'}


def agent_model_options(config: Mapping | None = None, env: Mapping[str, str] | None = None) -> dict:
    """{'default', 'agents', 'options': [{key, label, model, key_ready, key_env}]}를 돌려준다."""
    from fin_research.llm.client import PROVIDERS, load_model_config  # .env를 읽어 os.environ에 올린다.
    models = (config if config is not None else load_model_config()).get('models') or {}
    env = os.environ if env is None else env
    options = []
    for key in AGENT_MODEL_KEYS:
        cfg = models.get(key)
        if not isinstance(cfg, Mapping):
            continue
        provider = str(cfg.get('provider') or 'openai').lower()
        if provider not in PROVIDERS:
            continue
        key_env = cfg.get('api_key_env') or PROVIDERS[provider]['key_env']
        model_env = cfg.get('model_env')
        model = (str(env.get(model_env, '')).strip() if model_env else '') or str(cfg.get('model') or '')
        options.append({'key': key, 'label': PROVIDER_LABELS.get(provider, provider), 'model': model,
                        'key_ready': bool(str(env.get(key_env, '')).strip()), 'key_env': key_env})
    return {'default': DEFAULT_AGENT_MODEL, 'agents': list(MODEL_AGENTS), 'options': options}
