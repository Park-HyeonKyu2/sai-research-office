"""켜진 탐지기를 돌리고, 지적이 맞는지 판단하고, 확인된 것만 복구한 뒤 다시 검사한다."""
from __future__ import annotations

from dataclasses import replace

from .models import Action, Finding, GuardReport, Judgement, Ledger
from .registry import Registry

ATTEMPTS = 2   # 첫 시도와 한 번의 재시도
Judged = list[tuple[Finding, Judgement]]


def _key(action: Action, finding: Finding) -> tuple:
    """패치로 단위 번호가 밀려도 같은 지적을 알아보도록 글로 식별한다."""
    unit = action.document.unit(finding.unit_id) if action.document and finding.unit_id else None
    return (finding.detector, finding.error_type, unit.text if unit else finding.quote, finding.wrong)


def _combine(votes: list[Judgement]) -> Judgement:
    """한쪽 판단만 있으면 따른다. 판단이 없거나 갈리면 모름이다."""
    said = {v.verdict for v in votes} - {'uncertain'}
    if len(said) != 1:
        reason = '; '.join(v.reason for v in votes if v.reason)
        return Judgement('uncertain', 'code', reason or '확인할 수단이 없습니다')
    verdict = said.pop()
    agreeing = [v for v in votes if v.verdict == verdict]
    source = next(s for s in ('human', 'code', 'ai') if any(v.by == s for v in agreeing))
    return Judgement(verdict, source, '; '.join(v.reason for v in agreeing if v.reason))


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

    async def judge(self, findings: list[Finding], action: Action, ledger: Ledger) -> Judged:
        """지적마다 확인·반박·모름을 정한다."""
        judged = []
        for finding in findings:
            votes = [Judgement('confirmed', 'code', '탐지기가 증명했습니다')] if finding.confirmed else []
            for validator in self.registry.validators_for(finding.error_type, self.available):
                try:
                    votes.append(await validator.validate(finding, action, ledger))
                except Exception:
                    votes.append(Judgement('uncertain', 'code', f'{validator.name} 검증기가 실패했습니다'))
            judged.append((finding, _combine(votes)))
        return judged

    def _repairable(self, finding: Finding, action: Action) -> bool:
        if self.registry.recovery_for(finding.error_type, self.available) is None:
            return False
        if action.document is None:
            return True
        if finding.unit_id:
            return action.document.unit(finding.unit_id) is not None
        return bool(finding.quote and action.document.locate(finding.quote))

    def decide(self, judged: Judged, unchecked: list[str], action: Action) -> str:
        unfixable = [j for f, j in judged if j.verdict == 'confirmed' and not self._repairable(f, action)]
        if any(j.by != 'ai' for j in unfixable):
            return 'reject'
        if unfixable or self.required & set(unchecked):
            return 'hold'
        if any(j.verdict == 'confirmed' for _, j in judged):
            return 'revise'
        if action.high_risk or any(j.verdict == 'uncertain' for _, j in judged):
            return 'hold'
        return 'approve'

    async def authorize(self, action: Action, ledger: Ledger | None = None) -> GuardReport:
        ledger = ledger or Ledger()
        findings, unchecked = await self.detect(ledger, action)
        judged = await self.judge(findings, action, ledger)
        decision = self.decide(judged, unchecked, action)
        report = GuardReport(decision, findings, unchecked, judgements=judged)
        uncertain = sum(j.verdict == 'uncertain' for _, j in judged)
        if uncertain:
            report.notes = [f'맞는지 확인하지 못한 지적이 {uncertain}건 있습니다.']
        if decision != 'revise':
            return report

        # AI 판단에 기댄 확인은 '증명'이 아니므로, 고친 것도 다시 AI나 사람이 확인하게 둔다.
        confirmed = [replace(f, confirmed=j.by != 'ai') for f, j in judged if j.verdict == 'confirmed']
        others = [f for f, j in judged if j.verdict != 'confirmed']   # 반박·모름은 고치지 않는다
        feedback: list[str] = []
        for _ in range(ATTEMPTS):
            fixed, targeted, changes, failures = await self._recover(confirmed, action, ledger, feedback)
            if not failures:
                after, after_unchecked = await self.detect(ledger, fixed)
                allowed = {_key(action, f) for f in others + [f for f in confirmed if f not in targeted]}
                new = [f for f in after if _key(fixed, f) not in allowed]
                failures = [f'다시 검사에서 남거나 새로 생긴 오류: {f.detail}'
                            for f, j in await self.judge(new, fixed, ledger) if j.verdict != 'refuted']
                failures += [f'다시 검사하지 못함: {n}' for n in set(after_unchecked) - set(unchecked)]
                if not failures:
                    report.changes = changes
                    needs_human = (action.high_risk or uncertain > 0
                                   or any(c.confirmed_by == 'human' for c in changes))
                    if needs_human:
                        report.decision, report.proposal = 'hold', fixed
                    else:
                        report.corrected_action = fixed
                    return report
            feedback = failures
        report.decision, report.notes = 'hold', report.notes + feedback   # 원래 산출물은 그대로 둔다.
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
