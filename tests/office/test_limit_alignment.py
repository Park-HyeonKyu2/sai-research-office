"""현재 정책을 바꾸지 않고 호출·다기업·반려 후 예산 불일치를 외부 API 없이 검사한다."""
import asyncio
from types import SimpleNamespace
from uuid import uuid4
import pytest
from pydantic import ValidationError
from langchain_core.messages import HumanMessage
from fin_research.llm import client, router
from fin_research.llm.agent_scope import AgentScope, agent_scope
from fin_research.llm.budget import BudgetCallbackHandler, BudgetExceeded
from sai_research_office.backends import LiveBackend, MockBackend
from sai_research_office.models import OfficeRequest, OfficeRun, TokenBudgetPlan, Decision, Verification
from sai_research_office.service import OfficeService
from sai_research_office.store import RunStore, Conflict
from sai_research_office.token_budget import OfficeBudget, workload_plan, execution_plan, reconcile_plan


def request(count=1, **options):
    """실제 DB 조회가 필요 없는 회사별 요청을 만든다."""
    return OfficeRequest(request='모의 조사', targets=[dict(company=f'가상회사{i}', corp_code=f'{i+1:08d}',
        fiscal_year=2025, rcept_no=f'20260301000{i+1:03d}') for i in range(count)], **options)


@pytest.mark.parametrize('key', ['gpt6', 'claude'])
@pytest.mark.parametrize('phase', ['meeting', 'research_report', 'guard_report'])
def test_actual_client_and_callback_use_same_model_floor(monkeypatch, key, phase):
    """클라이언트만 대체해 실제 생성 옵션 조합과 예약 콜백 연결을 끝까지 검사한다."""
    monkeypatch.setenv('OPENAI_API_KEY','test-key')
    monkeypatch.setenv('ANTHROPIC_API_KEY','test-key')
    monkeypatch.setattr(client, '_chat_class', lambda provider: lambda **kw: SimpleNamespace(**kw))
    budget=OfficeBudget(plan=workload_plan(800000))
    with agent_scope(AgentScope('E',key,'모의 역할',lambda *a:None,phase=phase)):
        model=router.get_llm_for_role('office_agent',budget=budget)
    actual=model.base_model
    callback=actual.callbacks[0]
    assert actual.max_tokens==callback.output_limit==model.generation_policy['request_max_tokens']==16000
    assert model.generation_policy['configured_max_call_tokens']==client.load_model_config()['generation']['max_call_tokens']
    assert model.generation_policy['max_call_tokens']==16000
    identifier=uuid4()
    callback.on_chat_model_start({},[[HumanMessage('검사')]],run_id=identifier,
        invocation_params={'max_tokens':actual.max_tokens})
    assert budget.calls==1 and sum(v['tokens'] for v in budget.inflight.values())>=16000


def test_larger_unreserved_request_is_still_rejected():
    """상한 검사 자체를 끄거나 실제 한도보다 적게 예약하지 않는다."""
    budget=OfficeBudget(plan=workload_plan(800000))
    callback=BudgetCallbackHandler(budget,'E.office_agent',16000,'guard_report')
    with pytest.raises(BudgetExceeded):
        callback.on_chat_model_start({},[[HumanMessage('검사')]],run_id=uuid4(),
            invocation_params={'max_tokens':16001})
    assert budget.calls==0 and not budget.inflight


@pytest.mark.parametrize('count,unit', [(1,800000),(2,800000),(3,600000),(2,400000),(2,7000000)])
def test_registration_planning_and_live_session_agree(tmp_path,count,unit):
    """등록·B 배분·실제 세션을 같은 총액으로 연결한다. 네트워크 호출은 하지 않는다."""
    service=OfficeService(RunStore(tmp_path),allow_live=True)
    run=service.register_request(request(count,mode='live',max_total_tokens=unit))
    assert run.token_budget.total_tokens==run.limit('max_total_tokens')==unit*count
    seed=execution_plan(run)
    assert seed.units==count and seed.contingency_tokens==workload_plan(unit).contingency_tokens*count
    async def check():
        backend=LiveBackend()
        async with backend.session(run,lambda *a,**kw:None):
            proposal=await MockBackend._allocate_budget_tools(backend,run,{})
            backend.budget.apply_plan(proposal)
            assert backend.budget.max_total_tokens==proposal.total_tokens==unit*count
    asyncio.run(check())


def test_invalid_aggregate_allocation_cannot_expand_a_single_share():
    raw=workload_plan(1600000,units=2).model_dump()
    assert raw['allocations']['E']['tokens']==940000 and raw['contingency_tokens']==60000
    with pytest.raises(ValidationError):TokenBudgetPlan.model_validate({**raw,'units':1})
    with pytest.raises(ValidationError):TokenBudgetPlan.model_validate({**raw,'unit_tokens':800001})
    with pytest.raises(ValidationError):TokenBudgetPlan.model_validate({**raw,'total_tokens':1600001})


@pytest.mark.parametrize('count',[1,2])
def test_final_rejection_extends_allocations_without_resetting_usage(tmp_path,count):
    """실제 반려 API의 서비스 경로와 복원 세션에서 지출·보호분·예비분을 보존한다."""
    service=OfficeService(RunStore(tmp_path),allow_live=True)
    run=service.register_request(request(count,mode='live'))
    budget=OfficeBudget(plan=run.token_budget)
    budget.record('E.office_agent',263015)
    budget.record('D.office_agent',109000)
    budget.topups['D']=19000
    budget.final_used=100000
    budget.final_review_used=50000
    run.usage.update(budget.summary())
    run.status='awaiting_final_approval'
    run.verification=Verification()
    service.store.save(run)
    decision=Decision(actor='사람',approve=False,comment='표현을 보완해 주세요')
    rejected=service.decide(run.run_id,'final',decision)
    assert rejected.status=='needs_revision' and rejected.token_budget.total_tokens==800000*(count+1)
    assert rejected.token_budget.allocations['E'].tokens==470000*(count+1)
    assert rejected.usage['total_tokens']==372015
    duplicate=service.decide(run.run_id,'final',decision)
    assert duplicate.budget_offset['total_tokens']==800000 and duplicate.revision==rejected.revision
    async def check():
        backend=LiveBackend()
        async with backend.session(OfficeRun.model_validate_json(rejected.model_dump_json()),lambda *a,**k:None):
            info=backend.budget.summary()
            assert backend.budget.max_total_tokens==800000*(count+1) and info['total_tokens']==372015
            assert info['by_agent']['E']['used']==263015 and info['by_agent']['D']['from_contingency']==19000
            assert info['contingency_tokens']==30000*(count+1)-19000
            assert info['final_verification_reserved_remaining']==160000*(count+1)-100000
            assert info['final_review_reserved_remaining']==80000*(count+1)-50000
    asyncio.run(check())


def test_legacy_mismatched_plan_is_extended_once():
    """버그가 있던 버전의 저장 자료도 기존 배분과 사용량을 지우지 않고 보정한다."""
    state=OfficeRun(request=request(2),token_budget=workload_plan(800000))
    state.usage['total_tokens']=12345
    assert reconcile_plan(state)
    assert state.token_budget.total_tokens==1600000 and state.usage['total_tokens']==12345
    assert not reconcile_plan(state)


def test_large_multi_company_rejection_keeps_per_share_split(tmp_path):
    """원격의 700만 선택 기능에도 기업 수·추가 회차·기존 사용량을 같은 기준으로 적용한다."""
    service=OfficeService(RunStore(tmp_path),allow_live=True)
    state=service.register_request(request(2,mode='live',max_total_tokens=7000000))
    state.token_budget=execution_plan(state)
    state.status='awaiting_final_approval'
    state.verification=Verification()
    state.usage['total_tokens']=12345
    service.store.save(state)
    revised=service.decide(state.run_id,'final',Decision(actor='사람',approve=False,comment='보완 요청'))
    assert revised.token_budget.total_tokens==21000000 and revised.token_budget.units==3
    assert revised.token_budget.allocations['D'].tokens==2100000*3
    assert revised.token_budget.allocations['E'].tokens==2800000*3
    # 80만 초과 몫의 최종 검증 보호분은 몫마다 16만으로 고정한다(총액의 20%가 E 몫 대부분을 묶지 않게)
    assert revised.token_budget.final_verification_tokens==160000*3
    assert revised.usage['total_tokens']==12345


def test_single_share_cap_and_legacy_plan_reading_are_unchanged(tmp_path):
    with pytest.raises(Conflict):OfficeService(RunStore(tmp_path)).register_request(request(max_total_tokens=7000001))
    raw=workload_plan(600000).model_dump()
    raw.pop('unit_tokens');raw.pop('units')
    restored=TokenBudgetPlan.model_validate(raw)
    assert restored.total_tokens==600000 and restored.allocations['E'].tokens==270000


def test_b_receives_aggregate_plan_and_cannot_change_unit_definition(tmp_path):
    """계획 단계 전체에서도 총액뿐 아니라 몫의 정의를 검증한다."""
    service=OfficeService(RunStore(tmp_path/'good'))
    state=asyncio.run(service.create(request(2)))
    assert state.status=='awaiting_plan_approval'
    assert state.token_budget.total_tokens==1600000 and state.token_budget.units==2
    class WrongUnits(MockBackend):
        async def _allocate_budget_tools(self,run,plans):
            return workload_plan(1600000,plans,units=4)
    service=OfficeService(RunStore(tmp_path/'bad'),lambda mode:WrongUnits())
    state=asyncio.run(service.create(request(2)))
    assert state.status=='guard_failed'
    assert state.token_budget.total_tokens==1600000 and state.token_budget.units==2
