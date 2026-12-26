"""등록만으로 새 유형이 붙는지, 핵심이 호스트 코드에 기대지 않는지."""
import ast
import asyncio
from pathlib import Path
import subprocess
import sys

import pytest

from agent_guard import Action, Document, Finding, Guard, RecoveryResult, Registry

SOURCE = Path(__file__).resolve().parents[2] / 'src'
HOSTS = {'fin_research', 'sai_research_office', 'ai_world'}


class Duplicate:
    """핵심이 모르는 새 오류 유형."""
    name, error_types, needs = 'duplicate_order', ('duplicate',), ()

    async def detect(self, ledger, action):
        return [Finding(self.name, 'duplicate', '같은 주문이 이미 실행됐습니다', True)]


class Cancel:
    name, handles, needs = 'cancel', ('duplicate',), ()

    async def recover(self, findings, action, ledger, feedback):
        return RecoveryResult(failures=['취소할 수 없습니다'])


def build(*detectors, **options):
    registry = Registry()
    for detector in detectors:
        registry.add_detector(detector)
    return registry, Guard(registry, **options)


def run(guard, action):
    return asyncio.run(guard.authorize(action))


def test_new_type_needs_only_registration():
    _, guard = build(Duplicate())
    assert run(guard, Action('order')).decision == 'reject'     # 확정됐고 복구가 없다


def test_failed_recovery_holds():
    registry, guard = build(Duplicate())
    registry.add_recovery(Cancel())
    report = run(guard, Action('order'))
    assert report.decision == 'hold' and report.notes


def test_disabled_and_unrunnable_detectors():
    _, off = build(Duplicate(), enabled=set())
    assert run(off, Action('order')).decision == 'approve'

    class NeedsProxy(Duplicate):
        name, needs = 'needs_proxy', ('proxy',)

    _, optional = build(NeedsProxy())
    report = run(optional, Action('order'))
    assert (report.decision, report.unchecked) == ('approve', ['needs_proxy'])
    _, required = build(NeedsProxy(), required={'needs_proxy'})
    assert run(required, Action('order')).decision == 'hold'


def test_a_crashing_required_detector_holds():
    class Broken(Duplicate):
        name = 'broken'

        async def detect(self, ledger, action):
            raise RuntimeError('boom')

    _, guard = build(Broken(), required={'broken'})
    assert run(guard, Action('order', document=Document.parse('글.'))).decision == 'hold'


def test_names_are_unique():
    registry, _ = build(Duplicate())
    with pytest.raises(ValueError):
        registry.add_detector(Duplicate())


def test_core_does_not_import_host_code():
    for path in (SOURCE / 'agent_guard').rglob('*.py'):
        for node in ast.walk(ast.parse(path.read_text(encoding='utf-8'))):
            names = ([a.name for a in node.names] if isinstance(node, ast.Import)
                     else [node.module or ''] if isinstance(node, ast.ImportFrom) and not node.level else [])
            assert not {n.split('.')[0] for n in names} & HOSTS, path
    code = ('import sys, agent_guard, agent_guard.recovery;'
            f'sys.exit(any(m.split(".")[0] in {HOSTS!r} for m in sys.modules))')
    assert subprocess.run([sys.executable, '-c', code], env={'PYTHONPATH': str(SOURCE), 'SYSTEMROOT': 'C:\\Windows'}).returncode == 0
