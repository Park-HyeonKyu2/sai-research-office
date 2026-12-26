"""켜진 탐지기를 돌리고, 판정하고, 복구한 뒤 다시 검사한다."""
from __future__ import annotations

from .models import Action, Finding, GuardReport, Ledger
from .registry import Registry

ATTEMPTS = 2   # 첫 시도와 한 번의 재시도


def _key(action: Action, finding: Finding) -> tuple:
    """패치로 단위 번호가 밀려도 같은 지적을 알아보도록 글로 식별한다."""
    unit = action.document.unit(finding.unit_id) if action.document and finding.unit_id else None
    return (finding.detector, finding.error_type, unit.text if unit else finding.quote, finding.wrong)


class Guard:
    def __init__(self, registry: Registry, *, enabled: set[str] | None = None, required: set[str] = frozenset(),
                 available: set[str] = frozenset({'document'})):
        self.registry = registry
        self.enabled = enabled          # None이면 등록한 탐지기를 모두 쓴다
        self.required = set(required)   # 돌지 못하면 보류해야 하는 탐지기
        self.available = frozenset(available)

    async def detect(self, ledger: Ledger, action: Action) -> tuple[list[Finding], list[str]]:
        findings, unchecked = [], []
        for name, detector in self.registry.detectors.items():
            if self.enabled is not None and name not in self.enabled:
                continue
            if not set(detector.needs) <= self.available:
                unchecked.append(name)
                continue
            try:
                findings += await detector.detect(ledger, action)
            except Exception:   # 검사하지 못한 것을 통과로 치지 않는다.
                unchecked.append(name)
        unchecked += sorted(self.required - set(self.registry.detectors))
        return findings, unchecked

    def _repairable(self, finding: Finding, action: Action) -> bool:
        if self.registry.recovery_for(finding.error_type, self.available) is None:
            return False
        if action.document is None:
            return True
        if finding.unit_id:
            return action.document.unit(finding.unit_id) is not None
        return bool(finding.quote and action.document.locate(finding.quote))

    def decide(self, findings: list[Finding], unchecked: list[str], action: Action) -> str:
        unfixable = [f for f in findings if not self._repairable(f, action)]
        if any(f.confirmed for f in unfixable):
            return 'reject'
        if unfixable or self.required & set(unchecked):
            return 'hold'
        if findings:
            return 'revise'
        return 'hold' if action.high_risk else 'approve'

    async def authorize(self, action: Action, ledger: Ledger | None = None) -> GuardReport:
        ledger = ledger or Ledger()
        findings, unchecked = await self.detect(ledger, action)
        decision = self.decide(findings, unchecked, action)
        report = GuardReport(decision, findings, unchecked)
        if decision != 'revise':
            return report
        feedback: list[str] = []
        for _ in range(ATTEMPTS):
            fixed, targeted, changes, failures = await self._recover(findings, action, ledger, feedback)
            if not failures:
                after, after_unchecked = await self.detect(ledger, fixed)
                allowed = {_key(action, f) for f in findings if f not in targeted}
                remaining = [f for f in after if _key(fixed, f) not in allowed]
                failures = [f'다시 검사에서 남거나 새로 생긴 오류: {f.detail}' for f in remaining]
                failures += [f'다시 검사하지 못함: {n}' for n in set(after_unchecked) - set(unchecked)]
                if not failures:
                    report.changes = changes
                    needs_human = action.high_risk or any(c.confirmed_by == 'human' for c in changes)
                    if needs_human:
                        report.decision, report.proposal = 'hold', fixed
                    else:
                        report.corrected_action = fixed
                    return report
            feedback = failures
        report.decision, report.notes = 'hold', feedback   # 원래 산출물은 그대로 둔다.
        return report

    async def _recover(self, findings, action, ledger, feedback):
        groups: dict[str, list[Finding]] = {}
        for finding in findings:
            groups.setdefault(self.registry.recovery_for(finding.error_type, self.available).name, []).append(finding)
        current, targeted, changes = action, [], []
        for name, group in groups.items():
            result = await self.registry.recoveries[name].recover(group, current, ledger, feedback)
            if result.action is None:
                return action, [], [], result.failures or [f'{name} 복구가 결과를 내지 못했습니다.']
            current = result.action
            targeted += result.targeted
            changes += result.changes
        return current, targeted, changes, []
