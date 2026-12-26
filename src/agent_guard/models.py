"""탐지기·복구·핵심이 주고받는 공통 자료."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from .document import Document


@dataclass(frozen=True)
class Finding:
    """탐지기가 낸 지적 하나."""
    detector: str
    error_type: str
    detail: str
    confirmed: bool                  # 탐지기가 AI를 거치지 않고 증명했으면 True. 아니면 검증기가 판단한다
    evidence: tuple[str, ...] = ()   # 근거 ID
    unit_id: str | None = None
    quote: str | None = None         # unit_id를 모르면 이 글이 있는 단위를 찾는다
    wrong: str | None = None         # 산출물에 적힌 틀린 값
    expected: str | None = None      # 출처·장부에서 코드가 가져온 값. 검증 AI의 문장이 아니다
    basis: tuple[str, ...] = ()      # 파생값(차이·비율) 계산에 쓰는 값


@dataclass(frozen=True)
class Judgement:
    """지적이 맞는지에 대한 판단. 모르면 모른다고 한다."""
    verdict: Literal['confirmed', 'refuted', 'uncertain']
    by: Literal['code', 'ai', 'human'] = 'code'
    reason: str = ''


@dataclass
class Action:
    """검사 대상. 산출물을 내는 행동이면 document가 있다."""
    type: str
    role: str | None = None
    document: Document | None = None
    evidence: dict[str, str] = field(default_factory=dict)   # 근거 ID -> 원문
    high_risk: bool = False


@dataclass
class Ledger:
    """요청·제약·합의의 장부. 4단계에서 채운다."""


@dataclass(frozen=True)
class Change:
    unit_id: str
    operation: str            # replace | delete | insert_after | keep
    before: str
    after: str
    confirmed_by: str         # code | ai | human


@dataclass
class RecoveryResult:
    action: Action | None = None                         # 고친 결과. 못 고쳤으면 None
    targeted: list[Finding] = field(default_factory=list)
    changes: list[Change] = field(default_factory=list)
    failures: list[str] = field(default_factory=list)    # 다시 시도할 때 알려줄 이유


@dataclass
class GuardReport:
    decision: Literal['approve', 'revise', 'reject', 'hold']
    findings: list[Finding] = field(default_factory=list)
    unchecked: list[str] = field(default_factory=list)   # 검사하지 못한 탐지기
    corrected_action: Action | None = None               # revise일 때 적용할 결과
    proposal: Action | None = None                       # hold일 때 사람에게 보여줄 수정안
    changes: list[Change] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    judgements: list[tuple[Finding, Judgement]] = field(default_factory=list)   # 지적마다의 판단
