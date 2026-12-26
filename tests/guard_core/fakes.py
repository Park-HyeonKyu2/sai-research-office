"""테스트용 탐지기와 작성 AI. 도메인 이름은 테스트 자료에만 있다."""
from agent_guard import Action, Document, Finding, Guard, Registry
from agent_guard.numbers import numbers, one, same
from agent_guard.recovery import PatchRecovery


class Truths:
    """keyword가 있는 단위에 틀린 값이 있으면 지적한다. 고친 글을 다시 검사해도 같은 규칙이다."""
    name, error_types, needs = 'truths', ('value_mismatch',), ('document',)

    def __init__(self, *rules, confirmed=True):
        self.rules, self.confirmed = rules, confirmed   # (keyword, wrong, expected)

    async def detect(self, ledger, action):
        return [Finding(self.name, 'value_mismatch', f'{keyword} 값이 {expected}와 다릅니다', self.confirmed,
                        unit_id=unit.id, wrong=wrong, expected=expected)
                for keyword, wrong, expected in self.rules for unit in action.document.units
                if keyword in unit.text and any(same(n, one(wrong)) for n in numbers(unit.text))]


class Author:
    """시도 순서대로 정해 둔 패치를 낸다. {단위의 글 일부: (operation, 새 글)}"""

    def __init__(self, *rounds):
        self.rounds, self.requests = list(rounds), []

    async def __call__(self, request):
        self.requests.append(request)
        answers = self.rounds[min(len(self.requests), len(self.rounds)) - 1]
        patches = []
        for part, answer in answers.items():
            operation, text = answer if isinstance(answer, tuple) else ('replace', answer)
            unit = next((t.unit for t in request.targets if part in t.unit.text), None)
            patches.append({'operation': operation, 'unit_id': unit.id if unit else part, 'new_text': text})
        return patches


class Reviewer:
    def __init__(self, answer='supported'):
        self.answer, self.seen = answer, []

    async def __call__(self, text, lines):
        self.seen.append((text, lines))
        return self.answer


def guard(detector, author, reviewer=None, **options):
    registry = Registry()
    registry.add_detector(detector)
    registry.add_recovery(PatchRecovery(author, reviewer))
    return Guard(registry, **options)


def action(text, evidence=None, **options):
    return Action('write', document=Document.parse(text), evidence=evidence or {}, **options)
