"""프롬프트 대상 자동 선택과 이전 입력 응답의 덮어쓰기 방지를 외부 연결 없이 검사한다."""

import pytest
from fastapi.testclient import TestClient

from sai_research_office.api import create_app
from sai_research_office.models import OfficeRequest
from sai_research_office.service import OfficeService
from sai_research_office.store import Conflict,RunStore
from sai_research_office.target_resolution import resolve_prompt_targets


def _dart_not_found(prompt):
    """화면 미리보기 테스트는 OpenDART를 부르지 않는다. 미등록 기업은 OpenDART에서도 못 찾은 것으로 둔다."""
    raise ValueError('OpenDART에서 기업명을 찾지 못했습니다.')


@pytest.mark.parametrize('prompt,names,scope',[
    ('고영의 2025년 연결 기준 수익성과 재무 상태를 조사해줘.',['고영'],'consolidated'),
    ('서진시스템의 2025년 별도 기준 매출을 알려줘.',['서진시스템'],'separate'),
    ('고영과 서진시스템의 2025년 연결 실적을 비교해줘.',['고영','서진시스템'],'consolidated'),
    ('에코프로비엠의 2025년 연결 실적을 조사해줘.',['에코프로비엠'],'consolidated'),
    ('에코프로와 에코프로비엠의 2025년 연결 실적을 비교해줘.',['에코프로','에코프로비엠'],'consolidated'),
])
def test_explicit_target_resolution(prompt,names,scope):
    targets=resolve_prompt_targets(prompt)
    assert [t.company for t in targets]==names
    assert all(t.fiscal_year==2025 and t.scope==scope for t in targets)
    if names==['고영']:
        assert (targets[0].corp_code,targets[0].rcept_no)==('00579999','20260312000804')


@pytest.mark.parametrize('prompt',[
    '', '고영의 연결 실적', '고영의 2025년 실적', '고영의 2025년 연결과 별도 실적',
    '고영의 2024년과 2025년 연결 실적', '없는기업의 2025년 연결 실적',
    '고영과 없는기업의 2025년 연결 실적', '고영의 2025년 연결 1분기 실적',
    '고영의 2024년 연결 실적', '고영의 20260312000804 연결 실적',
])
def test_ambiguous_or_unconfigured_request_never_keeps_previous_target(prompt):
    with pytest.raises(ValueError):resolve_prompt_targets(prompt)


def test_preview_does_not_create_run_or_call_models(tmp_path):
    service=OfficeService(RunStore(tmp_path))
    with TestClient(create_app(service=service,dart_targets=_dart_not_found)) as client:
        result=client.post('/api/office/targets/resolve',json={'request':'고영의 2025년 연결 실적'}).json()
        assert result['status']=='ready' and result['targets'][0]['company']=='고영'
        result=client.post('/api/office/targets/resolve',json={'request':'없는기업의 2025년 연결 실적'}).json()
        assert result['status']=='needs_input' and result['targets']==[]
        assert service.store.list_runs()==[]
        assert client.post('/api/office/targets/resolve',json={'request':'a'*8001}).status_code==422


def test_server_recomputes_prompt_target_and_preserves_manual_requests(tmp_path):
    service=OfficeService(RunStore(tmp_path))
    stale=resolve_prompt_targets('서진시스템의 2025년 연결 실적')
    request=OfficeRequest(request='고영의 2025년 별도 실적',targets=stale,target_source='prompt')
    run=service.register_request(request)
    assert run.request.targets[0].company=='고영' and run.request.targets[0].scope=='separate'
    assert request.targets[0].company=='서진시스템'
    manual=service.register_request(request.model_copy(update={'target_source':'manual'}))
    assert manual.request.targets[0].company=='서진시스템'
    count=len(service.store.list_runs())
    with pytest.raises(Conflict):
        service.register_request(request.model_copy(update={'request':'알 수 없는 요청'}))
    assert len(service.store.list_runs())==count


def test_multi_company_auto_selection_keeps_budget_and_human_plan_approval(tmp_path):
    service=OfficeService(RunStore(tmp_path))
    request=OfficeRequest(request='고영과 서진시스템의 2025년 연결 실적',
        targets=resolve_prompt_targets('고영의 2025년 연결 실적'),target_source='prompt')
    run=service.register_request(request)
    assert len(run.request.targets)==2 and run.token_budget.total_tokens==1600000
    assert not run.decisions and not run.findings


# 화면 쪽 검사(늦게 온 이전 응답 무시, 사람이 고친 조건 유지)는 새 화면 기준으로
# tests/office/test_frontend_flow.js의 "conditions screen fills targets from the request" 테스트로 옮겼다.


def test_needs_input_still_suggests_the_registered_company_the_person_typed(tmp_path):
    # 연도나 연결·별도가 빠져 확정은 못 해도, 조건 화면은 다른 기업이 아니라 입력한 기업으로 채운다.
    service=OfficeService(RunStore(tmp_path))
    with TestClient(create_app(service=service,dart_targets=_dart_not_found)) as client:
        result=client.post('/api/office/targets/resolve',json={'request':'주성엔지니어링'}).json()
        assert result['status']=='needs_input' and result['targets']==[]
        assert result['suggestions']==[{'company':'주성엔지니어링','corp_code':'00252135','fiscal_year':2025,'rcept_no':'20260318000323'}]
        assert result['assumed']==['fiscal_year','scope']
        result=client.post('/api/office/targets/resolve',json={'request':'주성엔지니어링 2025년 별도 말고 연결로'}).json()
        assert result['status']=='needs_input' and result['suggestions'][0]['company']=='주성엔지니어링'
        assert 'scope' not in result['suggestions'][0] and result['assumed']==['scope']
        result=client.post('/api/office/targets/resolve',json={'request':'에코프로비엠 실적'}).json()
        assert [s['company'] for s in result['suggestions']]==['에코프로비엠']
        result=client.post('/api/office/targets/resolve',json={'request':'없는기업 실적'}).json()
        assert result['suggestions']==[] and result['assumed']==[]
        result=client.post('/api/office/targets/resolve',json={'request':'주성엔지니어링의 2025년 연결 기준 수익성 분석'}).json()
        assert result['status']=='ready' and result['targets'][0]['company']=='주성엔지니어링'
        assert service.store.list_runs()==[]
