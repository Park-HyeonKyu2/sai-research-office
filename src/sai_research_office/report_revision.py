"""E의 권고를 F의 제한된 문장 수정으로 연결한다. 해결 판정은 후속 독립 검토가 맡는다."""
import json
import re

from langchain_core.messages import HumanMessage
from pydantic import BaseModel, ConfigDict, Field

from fin_research.llm.budget import BudgetExceeded
from fin_research.llm.output_parser import OutputParseError, ainvoke_structured
from fin_research.llm.router import get_llm_for_role
from fin_research.research.nodes.writer import check_section
from fin_research.research.text_checks import citations_in
from .models import Issue
from .report_parts import sections, heading


class SentencePatch(BaseModel):
    """현재 절의 정확한 원문과 교체 문장. 빈 replacement는 해당 문장의 삭제다."""
    model_config = ConfigDict(extra='forbid')
    title: str
    original: str = Field(min_length=1)
    replacement: str


class ReportPatches(BaseModel):
    """한 번의 보완에서 적용할 최소 문장 수정과 보류 사유를 분리한다."""
    model_config = ConfigDict(extra='forbid')
    patches: list[SentencePatch] = Field(default_factory=list, max_length=12)
    deferred: list[str] = Field(default_factory=list, max_length=12)


def revision_packet(run, target, verification):
    """해당 기업의 서술 지적·절·검증 장부만 전달한다. 조사 부족을 새 사실로 메우지 않는다."""
    review = verification.details.get('guard_llm') or {}
    excluded = {'semantic_review_required','verification_scope_partial','source_review_partial',
                'llm_numeric_objection_rejected','llm_numeric_review_required'}
    issues = [i for i in review.get('issues',[]) if i.get('found_in') != 'agent_statement'
              and i.get('target_key') in (None,'',target.key)
              and i.get('category') not in ('missing_data','unsupported','unclear_basis')
              and i.get('code') not in excluded]
    if not issues:
        return None
    topics = {s['id']:s.get('title',s['id']) for s in run.plans[target.key].get('subtopics',[])}
    titles = {topics[t] for i in issues for t in i.get('subtopic_ids',[]) if t in topics}
    if any(not i.get('subtopic_ids') for i in issues):
        titles.update(topics.values())
    titles.update(('요약','결론'))
    provided, size, omitted = [], 0, []
    for part in sections(run.drafts.get(target.key,'')):
        if heading(part) not in titles:
            continue
        # 과거 오류 로그·미해결 질문 목록은 이미 실행에 보존되어 있다. 본문 교체 입력에 재복사하지 않는다.
        part = part.split('\n확인하지 못한 내용:',1)[0]
        if size+len(part)>14000:
            omitted.append(heading(part));continue
        provided.append(part);size+=len(part)
    if not provided:
        return None
    facts = [{k:f.get(k) for k in ('label','value','unit','source_ids','verification')}
             for f in run.fact_ledger.get(target.key,[]) if f.get('verification')=='verified']
    return {'issues':issues,'sections':provided,'facts':facts,'omitted_sections':omitted,
            'rule':'검토 의견은 정답이 아니다. 검증된 장부와 본문을 대조하고 타당한 지적만 최소 수정한다. '
                   '장부에 없는 수치·인과·환율 조정을 만들지 않는다. 검사 메모를 재무 주장으로 옮기지 않는다.'}


def revision_request(packet):
    """F 호출에는 반복 지적과 장부의 포장 필드를 빼고, 값·단위·출처는 그대로 전달한다."""
    from .fact_ledger import render_fact
    unique = {}
    for issue in packet['issues']:
        key = (issue.get('code'),issue.get('subject'),tuple(issue.get('subtopic_ids',[])),issue.get('detail'))
        unique.setdefault(key,{k:issue[k] for k in ('code','subject','detail','subtopic_ids') if issue.get(k)})
    return {**packet,'issues':list(unique.values()),
            'facts':[f"{f['label']}: {render_fact(f)}" for f in packet['facts']]}


def apply_patches(original, packet, result):
    """원문이 한 곳에 정확히 있는 문장만 바꾼다. 코드 표·다른 절·새 숫자·새 출처는 보호한다."""
    updated, applied, rejected = original, [], []
    allowed = '\n'.join(packet['sections'])
    # 장부 값은 쉼표를 포함한 표시도 허용하지만 새로운 계산은 허용하지 않는다.
    from .fact_ledger import render_fact
    fact_text = '\n'.join(render_fact(f) for f in packet['facts'])
    source = allowed+'\n'+fact_text
    ids = citations_in(source)
    def amounts(text):
        """수정 중 부호·단위가 바뀐 같은 숫자를 새 근거로 허용하지 않는다."""
        pattern = r'(?<![\w\d.,])([-−△]?\s*\d[\d,]*(?:\.\d+)?)\s*(조원|억원|백만원|천원|원|%p|%)'
        return {(re.sub(r'[,\s]','',v).replace('−','-').replace('△','-'),u)
                for v,u in re.findall(pattern,text)}
    for patch in result.patches:
        parts = [p for p in sections(allowed) if heading(p)==patch.title]
        # 검사 메모에서 같은 문장을 인용하더라도 본문의 해당 절 한 곳만 바꾼다.
        matches, offset = [], 0
        for part in sections(updated):
            start = updated.find(part,offset)
            if heading(part)==patch.title:
                matches += [start+m.start() for m in re.finditer(re.escape(patch.original),part)]
            offset = start+len(part)
        reason = ''
        if (not parts or not any(patch.original in p for p in parts) or
                len(matches)!=1 or re.search(r'(?m)^\s*#',patch.original+'\n'+patch.replacement)):
            reason = '허용된 절의 단일 원문 문장이 아닙니다.'
        elif patch.replacement.strip():
            problems = check_section(patch.replacement,source,ids)
            if amounts(patch.replacement)-amounts(source):
                problems.append('입력에 없는 금액·부호·단위 조합')
            if amounts(patch.replacement) and not citations_in(patch.replacement):
                problems.append('수치를 바꾼 문장에 출처가 없습니다.')
            reason = '; '.join(problems)
        if reason:
            rejected.append({'title':patch.title,'reason':reason});continue
        if patch.original != patch.replacement:
            start = matches[0]
            updated = updated[:start]+patch.replacement+updated[start+len(patch.original):]
            applied.append({'title':patch.title,'original':patch.original,'replacement':patch.replacement})
    # 같은 절 제목을 포장과 본문이 연달아 출력한 경우만 정리한다. 표·문장 내용은 보존한다.
    duplicate = re.compile(r'(?m)^(## [^\r\n]+)\r?\n\s*(?:(부분 확인된 결과입니다\.)\s*)?\1\r?\n')
    cleaned = duplicate.sub(lambda m:m[1]+'\n\n'+(m[2]+'\n\n' if m[2] else ''),updated)
    if cleaned!=updated:
        applied.append({'method':'duplicate_heading_only'})
        updated=cleaned
    return updated, applied, rejected


async def revise_report(backend, run, verification):
    """기업별 한 번만 F에게 문장 수정을 요청한다. 예산 부족은 권고로 남기고 E 정책은 유지한다."""
    from .departments import runtime_for
    team = runtime_for(backend,run)
    for target in run.request.targets:
        packet = revision_packet(run,target,verification)
        if packet is None:
            continue
        async def call():
            model = get_llm_for_role('office_agent',budget=backend.budget)
            return await ainvoke_structured(model,[HumanMessage(
                'F 작성 담당자로서 아래 E 권고를 검증 장부와 대조해 타당한 부분만 고친다. '
                '전체 보고서를 다시 쓰지 말고 제공된 절에서 정확히 복사한 original 문장을 '
                'replacement로 바꾸는 목록만 반환한다. 제목·코드 표는 고치지 않는다. '
                '원인이나 새 수치가 필요하면 deferred에 남긴다.\n'+json.dumps(revision_request(packet),ensure_ascii=False))],
                ReportPatches,max_retries=0)
        try:
            result = await team.task('F','revise_report',call,{'target_key':target.key})
        except (BudgetExceeded,OutputParseError) as exc:
            backend.emit('report_revision_deferred',target_key=target.key,error_type=type(exc).__name__)
            verification.issues.append(Issue(code='report_revision_deferred',category='review_required',
                target_key=target.key,detail='F의 문장 보완을 완료하지 못했습니다. 기존 초안과 E의 권고를 유지합니다.'))
            continue
        before = run.drafts[target.key]
        updated,applied,rejected = apply_patches(before,packet,result)
        run.drafts[target.key] = updated
        backend.emit('report_revision_applied',target_key=target.key,applied=applied,rejected=rejected,
                     deferred=result.deferred,omitted_sections=packet['omitted_sections'],
                     e_review_required=updated!=before)
