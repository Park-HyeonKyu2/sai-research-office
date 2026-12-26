"""수정 방식 B·C·D의 지시문과 적용. A는 기존 작성 함수를 그대로 쓴다(run.py).

A  보고서 전체 재작성 (지금 방식)
B  오류 목록을 주고 자연어로 부분 수정 → 모델이 고친 본문을 다시 쓴다
C  위치 ID 패치 → 받은 패치를 확인 없이 적용
D  C와 같은 지시·같은 첫 응답 → 코드 확인, 다시 검사, 실패하면 한 번 재시도 후 원문 유지
"""
from __future__ import annotations

from pydantic import BaseModel, Field

from agent_guard import Action, Document, Finding, Guard, Judgement, Registry
from agent_guard.numbers import table_hint
from agent_guard.recovery import Patch, PatchRecovery, PatchRequest
from sai_research_office.guard_adapter import PROTECTED_TITLES, NumericCheck
from sai_research_office.report_parts import heading, sections

SYSTEM = '너는 보고서를 작성한 담당자다. 검사에서 확인된 오류만 고치고 다른 내용은 바꾸지 않는다.'
EVIDENCE_CHARS = 1500


class PatchList(BaseModel):
    patches: list[Patch] = Field(default_factory=list)


def error_lines(findings) -> str:
    return '\n'.join(f'{n}. 문장: {f.quote}\n   적힌 값: {f.wrong} / 확인된 값: {f.expected or "없음"}\n'
                     f'   검사 설명: {f.detail}' for n, f in enumerate(findings, start=1))


def evidence_lines(findings, evidence: dict[str, str]) -> str:
    cited = dict.fromkeys(i for f in findings for i in f.evidence)
    return '\n'.join(f'[{i}] {evidence[i][:EVIDENCE_CHARS]}' for i in cited if i in evidence) or '(인용한 근거 없음)'


def mask_protected(draft: str):
    """코드가 만드는 절은 표시 한 줄로 바꿔 보내고 돌려받은 뒤 되돌린다."""
    kept, body = {}, []
    for part in sections(draft):
        if heading(part) in PROTECTED_TITLES:
            marker = f'[[KEEP{len(kept) + 1}]]'
            kept[marker] = part
            body.append(marker + '\n\n')
        else:
            body.append(part)

    def restore(text: str) -> str:
        for marker, part in kept.items():
            text = text.replace(marker, part.rstrip() + '\n') if marker in text else text + '\n\n' + part
        return text
    return ''.join(body), restore


def natural_prompt(body: str, findings, evidence) -> str:
    return (f'아래 보고서에서 [오류 목록]의 오류만 고쳐 주세요. 같은 틀린 값이 다른 문장에도 있으면 함께 고치고, '
            f'관계없는 문장·제목·표·인용 표시는 한 글자도 바꾸지 마세요. [[KEEP번호]] 줄은 그대로 둡니다. '
            f'설명 없이 고친 보고서 전체만 출력합니다.\n\n[오류 목록]\n{error_lines(findings)}\n\n'
            f'[근거]\n{evidence_lines(findings, evidence)}\n\n[보고서]\n{body}')


def patch_request(document: Document, findings, evidence, feedback=()) -> PatchRequest:
    targets, _ = PatchRecovery(author=None, protected_titles=PROTECTED_TITLES).scope(document, list(findings))
    return PatchRequest(tuple(findings), tuple(targets.values()), evidence, tuple(feedback))


def patch_prompt(request: PatchRequest) -> str:
    reasons = {'flagged': '지적된 곳', 'same_value': '같은 값이 있는 곳', 'derived': '그 값으로 계산한 곳',
               'related': '관련 있을 수 있는 곳'}
    units = '\n'.join(f'- {t.unit.id} ({", ".join(reasons[r] for r in t.reasons)}, 절: {t.unit.section})\n'
                      f'  {t.unit.text}' for t in request.targets)
    feedback = ('\n\n[직전 패치가 거절된 이유]\n' + '\n'.join(request.feedback)) if request.feedback else ''
    return (f'보고서 전체를 다시 쓰지 말고 아래 [고칠 수 있는 단위]에 대한 패치만 답하세요.\n'
            f'operation은 replace(그 단위를 new_text로 바꿈), insert_after(그 뒤에 한 문장 추가), delete, '
            f'keep(다른 항목의 값이라 그대로 둠) 중 하나입니다. new_text는 문장 하나 또는 표 행 하나이며, '
            f'확인된 값과 근거에 없는 수치를 새로 쓰지 말고 인용 표시를 유지합니다. '
            f'지적된 곳은 반드시 고치고, 같은 값·계산한 곳은 고치거나 keep으로 답합니다.\n\n'
            f'[오류 목록]\n{error_lines(request.findings)}\n\n[고칠 수 있는 단위]\n{units}\n\n'
            f'[근거]\n{evidence_lines(request.findings, request.evidence)}{feedback}')


def apply_blind(document: Document, patches) -> str:
    """C: 확인 없이 적용한다. 없는 ID와 같은 단위의 두 번째 교체만 버린다(적용할 수 없으므로)."""
    edits, replaced = [], set()
    for patch in (Patch.model_validate(p) if isinstance(p, dict) else p for p in patches):
        if patch.operation == 'keep' or document.unit(patch.unit_id) is None:
            continue
        if patch.operation != 'insert_after':
            if patch.unit_id in replaced:
                continue
            replaced.add(patch.unit_id)
        edits.append((patch.operation, patch.unit_id, patch.new_text))
    return document.apply(edits).text


def changed_parts(before: str, after: str, findings) -> str:
    """D의 다시 검사에 넘길 부분: 바뀐 글이나 아직 남은 지적 문장이 있는 문단, 그 절 제목과 단위 표기.

    다시 검사는 바꾸지 않은 문장의 새 지적을 어차피 버리므로, 정답 실험에서는 이 부분만 검사해 호출을 줄인다.
    """
    old = {u.text for u in Document.parse(before).units}
    document = Document.parse(after)
    body = [u for u in document.units if u.kind != 'heading']
    quotes = [f.quote for f in findings]
    keys = {(u.section, u.paragraph) for u in body
            if u.text not in old or any(q in u.text or u.text in q for q in quotes)}
    keys |= {(u.section, u.paragraph) for u in body
             if table_hint(u.text) and any(section == u.section for section, _ in keys)}
    parts, current = [], None
    for section, paragraph in sorted(keys, key=lambda key: key[1]):
        units = [u for u in body if (u.section, u.paragraph) == (section, paragraph)]
        if section != current:
            current = section
            parts.append(f"## {section.split(' / ')[-1]}")
        parts.append(after[units[0].start:units[-1].end])
    return '\n\n'.join(parts)


class Given:
    """복구 실험: 주어진 지적은 맞다고 두고 수정 방식만 비교한다. 지적이 맞는지는 탐지 실험에서 따로 잰다."""
    name, handles, needs = 'given', ('numeric_mismatch',), ()

    def __init__(self, findings: list[Finding]):
        self.known = {(f.quote, f.wrong) for f in findings}

    async def validate(self, finding, action, ledger) -> Judgement:
        if (finding.quote, finding.wrong) in self.known:
            return Judgement('confirmed', 'human', '실험에서 맞다고 주어진 지적')
        return Judgement('uncertain')


async def guarded_patch(draft: str, findings: list[Finding], evidence: dict[str, str], first, ask, check):
    """D. first는 C가 받은 첫 응답, ask(prompt)는 재시도용 모델 호출, check(draft)는 다시 검사다."""
    responses = []

    async def author(request: PatchRequest):
        responses.append(first if not responses else await ask(patch_prompt(request)))
        return responses[-1]

    registry = Registry()
    registry.add_detector(NumericCheck(draft, findings, check))
    registry.add_validator(Given(findings))
    registry.add_recovery(PatchRecovery(author, protected_titles=PROTECTED_TITLES))
    report = await Guard(registry).authorize(Action('write_report', role='F', document=Document.parse(draft),
                                                    evidence=evidence))
    fixed = report.corrected_action or report.proposal
    return (fixed.document.text if fixed else draft), {
        'decision': report.decision, 'attempts': len(responses), 'notes': report.notes,
        'needs_human': report.proposal is not None,
        'confirmed_by': sorted({c.confirmed_by for c in report.changes})}
