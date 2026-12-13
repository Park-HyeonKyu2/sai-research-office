"""계산 근거 재사용·D 문맥 축소·F 문장 보완을 외부 API 없이 검증한다."""
import asyncio
from copy import deepcopy
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from fin_research.evidence.registry import EvidenceRegistry
from fin_research.llm.agent_scope import AgentScope,agent_scope
from fin_research.llm.budget import BudgetExceeded
from fin_research.research.loop.evaluator import evidence_packet
from fin_research.research.multi_tool_adapter import evidence_candidate
from fin_research.tools.financial_models import FinancialContext
from sai_research_office.context_material import for_agent
from sai_research_office.models import OfficeRequest,OfficeRun,Verification
from sai_research_office.report_revision import ReportPatches,revision_packet,apply_patches,revise_report


def run_state():
    """본문·코드 표·별도 검사 메모가 함께 있는 작은 합성 보고서를 만든다."""
    run=OfficeRun(request=OfficeRequest(request='합성 조사',targets=[dict(company='합성기업',
        corp_code='99999999',fiscal_year=2025,rcept_no='20260101000000')]))
    target=run.request.targets[0]
    run.plans[target.key]={'subtopics':[{'id':'profitability','title':'수익성'}, {'id':'stability','title':'재무 안정성'}]}
    run.drafts[target.key]='## 재무제표 원문\n매출액 1,000원 [S1]\n\n## 수익성\n이익률은 아직 미확정입니다.\n\n## 재무 안정성\n기존 설명입니다.\n\n## 검토 메모 (재무 주장 아님)\n기존 의견\n'
    run.fact_ledger[target.key]=[dict(id='f1',label='매출액',value='1000',unit='원',source_ids=['S1'],verification='verified')]
    issue=dict(code='verified_value_downgraded',detail='검증 장부와 설명을 맞추세요.',category='review_required',
               target_key=target.key,subtopic_ids=['profitability'])
    verification=Verification(details={'guard_llm':{'issues':[issue]}})
    return run,target,verification


@pytest.mark.parametrize('kind',['db','calc'])
def test_shared_non_document_evidence_keeps_kind_and_no_fake_location(kind):
    """계산·DB 형식을 재등록 때 유지하고 가짜 페이지를 만들지 않는다."""
    context=FinancialContext(company='합성기업',corp_code='99999999',year=2025,scope='consolidated',rcept_no='20260101000000')
    original=dict(source_file='코드 계산' if kind=='calc' else 'fin.dart_financial_accounts',
                  chunk_id='calc:roe' if kind=='calc' else 'dart:revenue',text='계산식과 입력 출처',source_format=kind)
    candidate=evidence_candidate(original,context)
    registry=EvidenceRegistry();identifier=registry.register(candidate)
    assert registry.require(identifier).source_format==kind
    assert registry.require(identifier).pdf_page is None and registry.require(identifier).source_xpath is None
    assert original['source_format']==kind
    with pytest.raises(ValidationError):
        registry.register({**candidate,'source_format':'xml','chunk_id':'document'})


def test_d_packet_reduces_context_without_cutting_source_or_losing_history():
    """전달된 청크는 그대로이며 생략은 기록하고 전체 입력·지난 판정은 보존한다."""
    cards=[dict(evidence_id=f'S{i}',source_file='report.xml',chunk_id=str(i),source_xpath=f'/P[{i}]',
                source_format='xml',text=('원문 표 금액 1,000천원\n'*100)) for i in range(1,6)]
    previous={'reason':'긴 과거 설명'*1000,'evidence_ids':['S1'],'missing_items':['차입금 만기'],'sufficient':False}
    snapshot=deepcopy(cards)
    regular=evidence_packet(cards,{'previous':previous,'new_ids':['S5']})
    with agent_scope(AgentScope('D','claude','문서 조사',lambda *a:None)):
        small=evidence_packet(cards,{'previous':previous,'new_ids':['S5']})
    assert len(small['items'])<len(regular['items'])
    assert small['items'][0]['evidence_id']=='S5' and small['coverage']['omitted']>0
    assert all(c['text']==snapshot[int(c['evidence_id'][1:])-1]['text'] for c in small['items'])
    assert small['previous_evaluation']['missing_items']==['차입금 만기']
    assert 'reason' not in small['previous_evaluation'] and 'reason' in previous
    assert cards==snapshot


def test_d_status_report_does_not_repeat_raw_sources():
    run,target,_=run_state()
    run.findings[target.key]=[dict(subtopic_id='profitability',status='partial',summary='매우 긴 원문'*5000,
        evidence_ids=['S1'],limitations=['미확인 질문'],question_results=[{'question':'원인은?','status':'partial'}])]
    material={'source_cards':[{'id':'S1','text':'원문'*10000}]}
    run.correction_requests=[dict(revision=run.revision,status='pending',responsible_agents=['D'],
                                  issue={'code':'missing_source','detail':'문서 근거를 보완하세요.'})]
    material['correction_request']='정정된 상태를 보고한다.'
    slim,coverage=for_agent(run,'D','research_report',material)
    assert 'summary' not in slim['findings'][target.key][0]
    assert '원문'*100 not in str(slim) and coverage['omitted_source_count']==1
    assert slim['findings'][target.key][0]['questions'][0]['question']=='원인은?'
    assert slim['assigned_corrections'][0]['code']=='missing_source'
    assert slim['correction_request']==material['correction_request']


def test_d_large_single_table_is_preserved_within_original_limit():
    """작은 문맥 목표 때문에 기존에 읽던 큰 표 한 개를 무조건 버리지 않는다."""
    card=dict(evidence_id='S1',source_file='report.xml',chunk_id='c',source_xpath='/TABLE',text='표 원문'*1800)
    with agent_scope(AgentScope('D','claude','문서 조사',lambda *a:None)):
        packet=evidence_packet([card])
    assert packet['items'][0]['text']==card['text'] and packet['coverage']['omitted']==0


def test_patch_scope_numbers_units_and_code_tables_are_protected():
    run,target,verification=run_state();packet=revision_packet(run,target,verification)
    before=run.drafts[target.key]
    result=ReportPatches.model_validate({'patches':[
        {'title':'수익성','original':'이익률은 아직 미확정입니다.','replacement':'매출액은 1,000원입니다. [S1]'},
        {'title':'재무제표 원문','original':'매출액 1,000원 [S1]','replacement':'잘못된 값'},
        {'title':'재무 안정성','original':'기존 설명입니다.','replacement':'새 해석입니다.'}]})
    updated,applied,rejected=apply_patches(before,packet,result)
    assert len(applied)==1 and len(rejected)==2
    assert '매출액은 1,000원입니다. [S1]' in updated and '## 재무제표 원문\n매출액 1,000원 [S1]' in updated
    assert '## 재무 안정성\n기존 설명입니다.' in updated and '기존 의견' in updated
    for value in ('2,000원','1,000천원','-1,000원','1,000원 [S99]'):
        changed,applied,rejected=apply_patches(before,packet,ReportPatches.model_validate({'patches':[
            dict(title='수익성',original='이익률은 아직 미확정입니다.',replacement=value)]}))
        assert changed==before and not applied and rejected


def test_missing_data_and_unproven_numeric_objections_do_not_trigger_rewrite():
    run,target,verification=run_state()
    verification.details['guard_llm']['issues'][0]['category']='missing_data'
    assert revision_packet(run,target,verification) is None
    verification.details['guard_llm']['issues'][0].update(category='review_required',code='llm_numeric_objection_rejected')
    assert revision_packet(run,target,verification) is None


def test_body_patch_does_not_replace_same_quote_in_review_memo():
    """본문 수정이 과거 검토 메모의 원문 인용을 덮어쓰지 않는다."""
    run,target,verification=run_state()
    run.drafts[target.key]+='이익률은 아직 미확정입니다.\n'
    before=run.drafts[target.key];packet=revision_packet(run,target,verification)
    result=ReportPatches.model_validate({'patches':[dict(title='수익성',original='이익률은 아직 미확정입니다.',replacement='검증 장부를 확인했습니다.')]})
    updated,applied,rejected=apply_patches(before,packet,result)
    assert len(applied)==1 and not rejected and updated.count('이익률은 아직 미확정입니다.')==1
    assert '검토 메모 (재무 주장 아님)\n기존 의견\n이익률은 아직 미확정입니다.' in updated


def test_adjacent_duplicate_headings_only_are_cleaned():
    packet={'sections':['## 수익성\n\n부분 확인된 결과입니다.\n\n## 수익성\n본문 유지.\n'],'facts':[]}
    updated,applied,_=apply_patches(packet['sections'][0],packet,ReportPatches())
    assert updated.count('## 수익성')==1 and '부분 확인된 결과입니다.' in updated and '본문 유지.' in updated
    assert applied==[{'method':'duplicate_heading_only'}]


def test_meeting_json_is_not_silently_accepted_as_an_empty_revision():
    """회의용 JSON을 수정 없음으로 잘못 해석하지 않고 파싱 보류 경로로 보낸다."""
    with pytest.raises(ValidationError):
        ReportPatches.model_validate({'speech':'수정했습니다.','questions':[],'evidence_ids':[]})


def test_f_revision_calls_actual_patch_path_once_and_requests_e_review(monkeypatch):
    """F 호출을 가짜 클라이언트로 대체하고 변경·이력만 확인한다. E의 통과 판정은 만들지 않는다."""
    from sai_research_office import report_revision as module,departments
    run,target,verification=run_state();events=[];calls=[]
    class Team:
        async def task(self,aid,phase,fn,material):
            assert (aid,phase)==('F','revise_report')
            return await fn()
    async def invoke(model,messages,schema,max_retries):
        calls.append(messages);assert max_retries==0
        return ReportPatches.model_validate({'patches':[dict(title='수익성',original='이익률은 아직 미확정입니다.',replacement='매출액은 1,000원입니다. [S1]')]})
    monkeypatch.setattr(departments,'runtime_for',lambda *a:Team())
    monkeypatch.setattr(module,'get_llm_for_role',lambda *a,**kw:object())
    monkeypatch.setattr(module,'ainvoke_structured',invoke)
    backend=SimpleNamespace(budget=object(),emit=lambda kind,**kw:events.append((kind,kw)))
    asyncio.run(revise_report(backend,run,verification))
    assert len(calls)==1 and events[-1][1]['e_review_required']
    assert not verification.issues  # 해결·통과를 임의 선언하지 않고 후속 service.recheck에 맡긴다.
    before=deepcopy(run.drafts)
    async def fail(*a,**kw):raise BudgetExceeded('예산 부족')
    monkeypatch.setattr(module,'ainvoke_structured',fail)
    asyncio.run(revise_report(backend,run,verification))
    assert run.drafts==before and verification.issues[-1].code=='report_revision_deferred'
