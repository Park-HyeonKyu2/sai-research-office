"""산출물을 다시 쓰지 않고 바꿀 부분만 받아 코드가 적용한다.

범위는 코드가 정하고, 작성 AI는 그 안에서만 고친다. 확인을 통과하지 못한 패치는 적용하지 않는다.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from decimal import Decimal
import re
from typing import Awaitable, Callable, Literal

from pydantic import BaseModel, ConfigDict, ValidationError

from ..document import Document, Unit
from ..models import Action, Change, Finding, Ledger, RecoveryResult
from ..numbers import Number, mask, numbers, one, same, table_hint

SUMMARY_TITLES = ('요약', '결론', '종합', 'summary', 'conclusion')
CITATION_ID = re.compile(r'[A-Za-z]+\d+')
TENTH = Decimal('0.1')            # 계산한 증감률의 반올림 자리


class Patch(BaseModel):
    model_config = ConfigDict(extra='forbid')
    operation: Literal['replace', 'delete', 'insert_after', 'keep']
    unit_id: str
    new_text: str = ''


@dataclass(frozen=True)
class Target:
    unit: Unit
    reasons: tuple[str, ...]   # flagged | same_value | derived | related
    findings: tuple[Finding, ...]

    @property
    def flagged(self) -> bool:
        return 'flagged' in self.reasons

    @property
    def must_answer(self) -> bool:
        """고치거나, 다른 항목이라 그대로 둔다고(keep) 답해야 하는 단위."""
        return any(r in self.reasons for r in ('flagged', 'same_value', 'derived'))


@dataclass(frozen=True)
class PatchRequest:
    findings: tuple[Finding, ...]
    targets: tuple[Target, ...]
    evidence: dict[str, str]
    feedback: tuple[str, ...] = ()


Author = Callable[[PatchRequest], Awaitable[list]]
# 고친 글과 근거 줄만 받아 supported | unsupported | unknown 중 하나를 답한다.
Reviewer = Callable[[str, list[str]], Awaitable[str]]


def _citations(text: str) -> set[str]:
    return {i for group in re.findall(r'\[([^\]\n]*)\]', text) for i in CITATION_ID.findall(group)}


def _values(finding: Finding) -> tuple[Number | None, Number | None]:
    return (one(finding.wrong) if finding.wrong else None), (one(finding.expected) if finding.expected else None)


def _derived(value: Number, others: list[Number]) -> list[Number]:
    """value와 다른 값으로 계산되는 차이와 증감률."""
    results = []
    for other in others:
        if other.unit != value.unit or same(other, value):
            continue
        difference = value.value - other.value
        coarse = max(value.precision, other.precision)
        results += [Number(d, coarse, value.unit, '') for d in (difference, abs(difference))]
        if other.value and value.unit != '%':
            rate = difference / abs(other.value) * 100
            results += [Number(r, TENTH, '%', '') for r in (rate, abs(rate))]
    return results


Pairs = list[tuple[Number, Number]]   # (틀린 값, 확인된 값)


def _pairs(target: Target) -> Pairs:
    return [(w, e) for f in target.findings for w, e in [_values(f)] if w and e]


def _wrong(found: list[Number], pairs: Pairs) -> int:
    """틀린 값이 몇 번 적혔는지. 확인된 값으로도 읽히는 수는 세지 않는다."""
    return sum(any(same(n, w, signed=False) for w, _ in pairs) and not any(same(n, e) for _, e in pairs)
               for n in found)


def _right(found: list[Number], pairs: Pairs) -> int:
    return sum(any(same(n, e) for _, e in pairs) for n in found)


def _how_to_answer(target: Target) -> str:
    """거절할 때 알려 주는 다음 답. 같은 수가 다른 항목의 맞는 값일 수 있다."""
    if target.flagged:
        return '틀린 값만 확인된 값으로 바꾸고, 같은 수라도 다른 항목의 맞는 값은 그대로 두세요.'
    return '다른 항목의 맞는 값이면 keep으로 답하고, 틀린 값이면 확인된 값으로 바꾸세요.'


class PatchRecovery:
    name = 'patch'
    handles = ('*',)
    needs = ('document',)

    def __init__(self, author: Author, reviewer: Reviewer | None = None,
                 summary_titles: tuple[str, ...] = SUMMARY_TITLES, protected_titles: tuple[str, ...] = ()):
        self.author = author
        self.reviewer = reviewer
        self.summary_titles = summary_titles
        self.protected_titles = protected_titles   # 코드가 만든 절. 지적되지 않았으면 범위를 넓히지 않는다

    # ── 범위 ────────────────────────────────────────────
    def scope(self, document: Document, findings: list[Finding]) -> tuple[dict[str, Target], list[str]]:
        reasons: dict[str, dict[str, list]] = {}
        missing = []

        def add(unit: Unit, reason: str, finding: Finding) -> None:
            entry = reasons.setdefault(unit.id, {'reasons': [], 'findings': []})
            if reason not in entry['reasons']:
                entry['reasons'].append(reason)
            if finding not in entry['findings']:
                entry['findings'].append(finding)

        for finding in findings:
            located = ([document.unit(finding.unit_id)] if finding.unit_id and document.unit(finding.unit_id)
                       else document.locate(finding.quote or ''))
            if not located:
                missing.append(f'위치를 찾지 못한 지적: {finding.detail}')
                continue
            for unit in located:
                add(unit, 'flagged', finding)
            wrong, _ = _values(finding)
            if wrong is None:
                paragraphs = {u.paragraph for u in located}
                for unit in document.units:
                    summary = any(t in unit.section.lower() for t in self.summary_titles)
                    protected = any(t in unit.section for t in self.protected_titles)
                    if unit.kind != 'heading' and not protected and (unit.paragraph in paragraphs or summary):
                        add(unit, 'related', finding)
                continue
            # 파생값은 출처가 준 상대 값(basis)이 있을 때만 찾는다. 문장에 적힌 수로 짐작하면
            # '당기 - 전기 = 증감'에서 멀쩡한 당기·전기 값까지 파생값으로 잡힌다.
            derived = _derived(wrong, [n for text in finding.basis for n in numbers(text)])
            for unit in document.units:
                if any(t in unit.section for t in self.protected_titles):
                    continue
                found = numbers(unit.text, self._hint(document, unit))
                if any(same(n, wrong, signed=False) for n in found):
                    add(unit, 'same_value', finding)
                elif any(same(n, d, signed=False) for n in found for d in derived):
                    add(unit, 'derived', finding)
        return ({unit_id: Target(document.unit(unit_id), tuple(e['reasons']), tuple(e['findings']))
                 for unit_id, e in reasons.items()}, missing)

    @staticmethod
    def _hint(document: Document, unit: Unit):
        """표 행은 같은 절 앞쪽의 '단위: 백만원' 표기를 따른다."""
        if unit.kind != 'row':
            return None
        before = [u for u in document.units if u.section == unit.section and u.start < unit.start and u.kind != 'row']
        return next((h for u in reversed(before) if (h := table_hint(u.text))), None)

    # ── 확인 ────────────────────────────────────────────
    def check(self, document: Document, targets: dict[str, Target], patches: list[Patch],
              evidence: dict[str, str]) -> list[str]:
        failures = []
        answered: dict[str, list[str]] = {}
        for patch in patches:
            target = targets.get(patch.unit_id)
            if target is None:
                failures.append(f'{patch.unit_id}: 허용 범위 밖입니다.')
                continue
            operations = answered.setdefault(patch.unit_id, [])
            if operations and (patch.operation != 'insert_after' or set(operations) & {'insert_after', 'keep'}):
                failures.append(f'{patch.unit_id}: 같은 단위에 패치가 겹칩니다.')
            operations.append(patch.operation)
            if patch.operation in ('replace', 'insert_after'):
                failures += self._check_text(document, target, patch, evidence)
            elif patch.new_text:
                failures.append(f'{patch.unit_id}: {patch.operation}에는 새 글을 적지 않습니다.')
            elif patch.operation == 'delete' and _wrong(
                    numbers(target.unit.text, self._hint(document, target.unit)), _pairs(target)):
                failures.append(f'{patch.unit_id}: 지울 수 없습니다. {_how_to_answer(target)}')
        for unit_id, target in targets.items():
            operations = answered.get(unit_id, [])
            if target.must_answer and not operations:
                failures.append(f'{unit_id}: 고치거나 keep으로 답해야 합니다: {target.unit.text}')
            if target.flagged and operations == ['keep']:
                failures.append(f'{unit_id}: 지적된 단위는 그대로 둘 수 없습니다.')
        return failures

    def _check_text(self, document: Document, target: Target, patch: Patch, evidence: dict[str, str]) -> list[str]:
        unit, text, name = target.unit, patch.new_text, patch.unit_id
        if not text.strip() or '\n' in text or text != text.strip() or text.startswith(('#', '```')):
            return [f'{name}: 새 글은 한 줄의 문장이나 표 행이어야 합니다.']
        parsed = Document.parse(text).units
        expected_kind = 'sentence' if unit.kind == 'heading' else unit.kind
        if len(parsed) != 1 or parsed[0].text != text or parsed[0].kind != expected_kind:
            return [f'{name}: 새 글은 같은 종류의 단위 하나여야 합니다.']
        if unit.kind == 'row' and text.count('|') != unit.text.count('|'):
            return [f'{name}: 표의 칸 수가 바뀌었습니다.']
        failures = []
        unknown = _citations(text) - set(evidence) - _citations(unit.text)
        if unknown:
            failures.append(f'{name}: 근거에 없는 인용입니다: {sorted(unknown)}')

        hint = self._hint(document, unit)
        original = numbers(unit.text, hint)
        written = numbers(text, hint)
        pairs = [(w, e, [n for t in f.basis for n in numbers(t)])
                 for f in target.findings for w, e in [_values(f)]]
        wrongs = [w for w, _, _ in pairs if w]
        expecteds = [e for _, e, _ in pairs if e]
        # 파생값은 '그대로 남은 값'이나 근거 값(basis)을 상대로 계산한 것만 인정한다.
        preserved = [n for n in original if any(same(n, m) for m in written)
                     and not any(same(n, w, signed=False) for w in wrongs)]
        recalculated = [d for _, e, basis in pairs if e for d in _derived(e, preserved + basis)]
        cited = _citations(unit.text) | _citations(text) | {i for f in target.findings for i in f.evidence}
        sources = [n for i in cited if i in evidence for n in numbers(evidence[i], table_hint(evidence[i]))]

        # 틀린 값은 지워서 없애면 안 되고 확인된 값으로 바뀌어야 한다. 같은 수가 다른 항목의 값일 수 있어,
        # 일부를 바꾸고 남긴 것은 거절하지 않고 사람에게 확인받는다(_confirm).
        confirmed = _pairs(target)
        removed = _wrong(original, confirmed) - _wrong(written, confirmed)
        if patch.operation == 'replace' and removed > _right(written, confirmed) - _right(original, confirmed):
            failures.append(f'{name}: 수치를 지우면 안 됩니다. {_how_to_answer(target)}')

        for number in written:
            if any(same(number, w, signed=False) for w in wrongs) and not any(same(number, e) for e in expecteds):
                if patch.operation != 'replace' or removed <= 0:
                    failures.append(f'{name}: 틀린 값이 남아 있습니다: {number.text}')
            elif not any(same(number, s) for s in expecteds + recalculated + preserved + sources):
                failures.append(f'{name}: 근거에 없는 수치입니다: {number.text}')
        if patch.operation == 'replace':
            for number in original:
                if number in preserved or any(same(number, w, signed=False) for w in wrongs):
                    continue
                # 틀린 값으로 계산했던 수는, 같은 상대 값으로 다시 계산한 수가 들어왔을 때만 빠질 수 있다.
                recomputed = any(
                    any(same(number, d, signed=False) for d in _derived(w, [other]))
                    and any(same(n, d, signed=False) for n in written for d in _derived(e, [other]))
                    for w, e, basis in pairs if w and e for other in preserved + basis)
                if not recomputed:
                    failures.append(f'{name}: 고칠 필요 없던 수치가 빠졌습니다: {number.text}')
            if target.flagged and wrongs and expecteds and not any(same(n, e) for n in written for e in expecteds):
                failures.append(f'{name}: 확정된 값이 들어가지 않았습니다.')
        return failures

    # ── 확인 주체 ───────────────────────────────────────
    async def _confirm(self, target: Target, patch: Patch, evidence: dict[str, str], hint=None) -> str:
        unit = target.unit
        if patch.operation == 'delete':
            return 'human'   # 말없이 지우지 않는다.
        if patch.operation == 'replace':
            if _wrong(numbers(patch.new_text, hint), _pairs(target)):
                return 'human'   # 남은 수가 다른 항목의 값인지 코드도 AI 검토도 정할 수 없다.
            if (all(f.confirmed and f.wrong and f.expected for f in target.findings)
                    and self._only_values_changed(unit.text, patch.new_text, _pairs(target), hint)):
                return 'code'    # 숫자만 확정된 값으로 바꿨다.
        if self.reviewer is None:
            return 'human'
        text = unit.text if patch.operation == 'keep' else patch.new_text
        cited = _citations(text) | {i for f in target.findings for i in f.evidence}
        lines = [f'[{i}] {evidence[i]}' for i in sorted(cited) if i in evidence]
        if not lines:
            return 'human'
        return 'ai' if await self.reviewer(text, lines) == 'supported' else 'human'

    @staticmethod
    def _only_values_changed(before: str, after: str, pairs: Pairs, hint) -> bool:
        """말과 단위는 그대로인지. 부호가 달라진 것은 새 수가 모두 확인된 값(부호 포함)일 때만 인정한다."""
        if mask(before) == mask(after):
            return True
        if mask(before, signs=False) != mask(after, signs=False):
            return False
        original = numbers(before, hint)
        return all(any(same(n, e) for _, e in pairs)
                   for n in numbers(after, hint) if not any(same(n, m) for m in original))

    # ── 실행 ────────────────────────────────────────────
    async def recover(self, findings: list[Finding], action: Action, ledger: Ledger,
                      feedback: list[str]) -> RecoveryResult:
        document = action.document
        targets, failures = self.scope(document, findings)
        if failures:
            return RecoveryResult(failures=failures)
        request = PatchRequest(tuple(findings), tuple(targets.values()), action.evidence, tuple(feedback))
        try:
            patches = [p if isinstance(p, Patch) else Patch.model_validate(p) for p in await self.author(request)]
        except ValidationError as error:
            return RecoveryResult(failures=[f'패치 형식이 맞지 않습니다: {error.error_count()}건'])
        failures = self.check(document, targets, patches, action.evidence)
        if failures:
            return RecoveryResult(failures=failures)

        changes = []
        for patch in patches:
            target = targets[patch.unit_id]
            after = {'keep': target.unit.text, 'delete': ''}.get(patch.operation, patch.new_text)
            changes.append(Change(patch.unit_id, patch.operation, target.unit.text, after,
                                  await self._confirm(target, patch, action.evidence,
                                                      self._hint(document, target.unit))))
        edits = [(p.operation, p.unit_id, p.new_text) for p in patches if p.operation != 'keep']
        fixed = document.apply(edits)
        if not outside_unchanged(document, fixed, edits):
            return RecoveryResult(failures=['허용 범위 밖의 글이 바뀌었습니다.'])
        return RecoveryResult(replace(action, document=fixed), list(findings), changes)


def outside_unchanged(before: Document, after: Document, edits: list[tuple[str, str, str]]) -> bool:
    """패치하지 않은 단위가 순서대로 그대로이고, 단위 수가 삭제·추가만큼만 달라졌는지 확인한다."""
    touched = {unit_id for operation, unit_id, _ in edits if operation in ('replace', 'delete')}
    operations = [operation for operation, _, _ in edits]
    if len(after.units) != len(before.units) - operations.count('delete') + operations.count('insert_after'):
        return False
    remaining = iter(u.text for u in after.units)
    return all(any(text == unit.text for text in remaining) for unit in before.units if unit.id not in touched)


__all__ = ['Patch', 'PatchRecovery', 'PatchRequest', 'Target', 'outside_unchanged']
