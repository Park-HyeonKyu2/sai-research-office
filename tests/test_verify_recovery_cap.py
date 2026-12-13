from fin_research.llm.client import load_model_config
from fin_research.llm.generation_policy import configure


def test_verification_retry_opens_up_to_the_single_call_maximum():
    config = load_model_config()
    model, settings = config['models']['deepseek'], config['generation']
    first = configure(model, {}, 4096, 'verify_findings', settings=settings)[1]
    retry = configure(model, {}, 4096, 'verify_findings', recovery=True, settings=settings)[1]
    assert first['request_max_tokens'] == 4096
    assert retry['request_max_tokens'] == 16000
