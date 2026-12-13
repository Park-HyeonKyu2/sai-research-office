from fin_research.llm import router


class Reserving:
    supports_reservations = True

    def reserve_request(self, *args, **kwargs):
        pass


def test_model_minimum_does_not_exceed_the_reserved_output_cap(monkeypatch):
    built = {}

    def fake_model(name, **options):
        built.update(options, name=name)
        return object()

    monkeypatch.setattr(router, 'get_chat_model', fake_model)
    for key in ('claude', 'gpt6'):
        router.get_llm_for_role('clarify', budget=Reserving(), model_key=key)
        cap = built['callbacks'][0].output_limit
        assert built['name'] == key
        assert built['max_tokens'] <= cap
        assert built['min_max_tokens'] is None
