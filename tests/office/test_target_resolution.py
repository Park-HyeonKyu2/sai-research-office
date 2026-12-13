"""프롬프트 대상 자동 선택과 이전 입력 응답의 덮어쓰기 방지를 외부 연결 없이 검사한다."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from sai_research_office.api import create_app
from sai_research_office.models import OfficeRequest
from sai_research_office.service import OfficeService
from sai_research_office.store import Conflict,RunStore
from sai_research_office.target_resolution import resolve_prompt_targets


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
    with TestClient(create_app(service=service)) as client:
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


def test_browser_ignores_out_of_order_response_and_manual_takeover():
    """빠른 입력 변경·직접 입력 전환 후에도 이전 기업의 응답이 돌아오지 않는다."""
    node=shutil.which('node')
    if not node:pytest.skip('Node.js가 없어 브라우저 함수 검사를 생략합니다.')
    path=Path('frontend/office/app.js')
    code=path.read_text(encoding='utf8').split('// 화면의 공급자 이름',1)[0]
    script='''
const vm=require('vm'), assert=require('assert');
const fields={request:{value:'첫 입력'}, targets:{value:'[]'}, 'auto-targets':{checked:true}, 'target-status':{textContent:''}};
const waiting={};
const ctx={document:{getElementById:id=>fields[id]},setTimeout:()=>1,clearTimeout:()=>{},api:(_,body)=>new Promise(resolve=>waiting[body.request]=resolve)};
vm.createContext(ctx);
vm.runInContext(CODE+';globalThis.testFns={resolveTargets};',ctx);
(async()=>{
 const first=ctx.testFns.resolveTargets('첫 입력'); fields.request.value='둘째 입력';
 const second=ctx.testFns.resolveTargets('둘째 입력');
 waiting['둘째 입력']({status:'ready',targets:[{company:'고영',fiscal_year:2025,scope:'consolidated',rcept_no:'new'}]});
 await second;
 waiting['첫 입력']({status:'ready',targets:[{company:'서진시스템'}]});
 assert.strictEqual(await first,null);assert.strictEqual(JSON.parse(fields.targets.value)[0].company,'고영');
 fields.request.value='셋째 입력';const third=ctx.testFns.resolveTargets('셋째 입력');
 fields['auto-targets'].checked=false;fields.targets.value='직접 입력';
 waiting['셋째 입력']({status:'ready',targets:[{company:'이전 대상'}]});
 assert.strictEqual(await third,null);assert.strictEqual(fields.targets.value,'직접 입력');
})().catch(error=>{console.error(error);process.exitCode=1;});
'''.replace('CODE',json.dumps(code))
    result=subprocess.run([node,'-e',script],capture_output=True,text=True,encoding='utf8')
    assert result.returncode==0,result.stderr
