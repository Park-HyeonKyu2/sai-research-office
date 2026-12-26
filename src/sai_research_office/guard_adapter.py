"""Agent Guard에 기존 재무 수치 검사를 연결한다. 재무에 관한 지식은 여기에만 두고 핵심에는 넣지 않는다."""
from __future__ import annotations

from dataclasses import dataclass, field
import re

from agent_guard import Finding

from .service import audit_links
from .verification_notes import TITLE as NOTE_TITLE

# 코드가 다시 만드는 절. 지적되지 않았으면 패치 범위를 넓히지 않는다.
PROTECTED_TITLES = ('검증된 수치 장부', '재무제표 원문', NOTE_TITLE)
CITATION = re.compile(r'\bS\d+\b')


@dataclass
class CheckResult:
    findings: list[Finding] = field(default_factory=list)   # 값 불일치
    other_blocking: list[str] = field(default_factory=list)  # 그 밖의 차단 사유 코드


def wrong_text(claim: dict) -> str:
    written = claim.get('value_text') or f"{claim['value']:,.4f}".rstrip('0').rstrip('.')
    return written + (claim.get('unit') or '')


def expected_text(claim: dict, verdict: dict) -> str | None:
    value = verdict.get('db_value_won')
    if value is None:
        return None
    unit = claim.get('unit') or ''
    # 문장은 '189억원 감소'처럼 크기만 쓴다. 증감의 방향은 다시 검사가 확인한다.
    if claim.get('operation', 'level') != 'level' and value < 0 < (claim.get('value') or 0):
        value = -value
    return f'{value:.2f}{unit}' if unit.startswith('%') else f'{int(value):,}원'


def to_finding(claim: dict, verdict: dict) -> Finding:
    # 주장 추출을 AI가 하므로 비교를 코드가 했어도 확정이 아니다. 맞는지는 검증기가 따로 판단한다.
    return Finding('finance_numbers', 'numeric_mismatch', verdict.get('explanation', ''), False,
                   evidence=tuple(dict.fromkeys(CITATION.findall(claim['text']))), quote=claim['text'],
                   wrong=wrong_text(claim), expected=expected_text(claim, verdict))


async def check_report(backend, run, draft: str, cache: dict) -> CheckResult:
    """최초 보고서 검사와 같은 경로로 초안 하나를 검사한다. 주장 추출은 모델을 부른다."""
    key = run.request.targets[0].key
    trial = run.model_copy(deep=True)
    trial.drafts = {key: draft}
    trial.verification_cache = cache
    result = await backend._verify_numbers(trial, final=True)
    result.issues.extend(audit_links(trial))
    detail = result.details[key]
    claims = {claim['id']: claim for claim in detail.get('claims') or []}
    findings = [to_finding(claims[v['claim_id']], v) for v in detail.get('verdicts') or []
                if v['label'] == 'mismatch' and v['claim_id'] in claims]
    other = [i.code for i in result.issues if i.severity == 'blocking' and i.code != 'verdict_mismatch']
    return CheckResult(findings, sorted(set(other)))


def _plain(text: str) -> str:
    return ' '.join(text.split())


class NumericCheck:
    """재무 수치 검사를 Guard 탐지기로 쓴다. 처음 산출물의 지적은 이미 확보한 것을 돌려준다."""
    name, error_types, needs = 'finance_numbers', ('numeric_mismatch',), ('document',)

    def __init__(self, original: str, known: list[Finding], check):
        self.original, self.known, self.check = original, known, check   # check(draft) -> CheckResult

    async def detect(self, ledger, action) -> list[Finding]:
        text = action.document.text
        if text == self.original:
            return list(self.known)
        flagged = {_plain(f.quote) for f in self.known}
        original = _plain(self.original)
        # 바꾸지 않은 문장에서 이번에만 나온 지적은 주장 추출이 달라진 것이라 새 오류로 세지 않는다.
        return [f for f in (await self.check(text)).findings
                if _plain(f.quote) in flagged or _plain(f.quote) not in original]
