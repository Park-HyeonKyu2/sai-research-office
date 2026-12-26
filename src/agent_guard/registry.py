"""탐지기와 복구 전략의 등록. 핵심은 여기 적힌 모양만 알고 오류 유형의 뜻은 모른다."""
from __future__ import annotations

from typing import Protocol

from .models import Action, Finding, Judgement, Ledger, RecoveryResult


class Detector(Protocol):
    name: str
    error_types: tuple[str, ...]
    needs: tuple[str, ...]          # 필요한 연결점·장부 항목

    async def detect(self, ledger: Ledger, action: Action) -> list[Finding]: ...


class Validator(Protocol):
    """탐지기의 지적이 맞는지 따로 확인한다. 탐지기를 다시 부르는 것은 확인이 아니다."""
    name: str
    handles: tuple[str, ...]        # 판단하는 오류 유형. '*'는 모든 유형
    needs: tuple[str, ...]

    async def validate(self, finding: Finding, action: Action, ledger: Ledger) -> Judgement: ...


class Recovery(Protocol):
    name: str
    handles: tuple[str, ...]        # 다루는 오류 유형. '*'는 전용 복구가 없는 모든 유형
    needs: tuple[str, ...]

    async def recover(self, findings: list[Finding], action: Action, ledger: Ledger,
                      feedback: list[str]) -> RecoveryResult: ...


class Registry:
    def __init__(self) -> None:
        self.detectors: dict[str, Detector] = {}
        self.recoveries: dict[str, Recovery] = {}
        self.validators: dict[str, Validator] = {}

    def add_detector(self, detector: Detector) -> None:
        self._add(self.detectors, detector)

    def add_validator(self, validator: Validator) -> None:
        self._add(self.validators, validator)

    def validators_for(self, error_type: str, available: frozenset[str]) -> list[Validator]:
        return [v for v in self.validators.values()
                if set(v.needs) <= available and {error_type, '*'} & set(v.handles)]

    def add_recovery(self, recovery: Recovery) -> None:
        self._add(self.recoveries, recovery)

    @staticmethod
    def _add(table: dict, item) -> None:
        if item.name in table:
            raise ValueError(f'이미 등록한 이름입니다: {item.name}')
        table[item.name] = item

    def recovery_for(self, error_type: str, available: frozenset[str]) -> Recovery | None:
        usable = [r for r in self.recoveries.values() if set(r.needs) <= available]
        return (next((r for r in usable if error_type in r.handles), None)
                or next((r for r in usable if '*' in r.handles), None))
