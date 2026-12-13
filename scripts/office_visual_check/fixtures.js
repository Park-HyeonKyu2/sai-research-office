// 화면 비교용 모의 데이터. 실제 API·모델 호출 없음.
const target = {company: '서진시스템', corp_code: '01234567', fiscal_year: 2025, scope: 'consolidated', rcept_no: '20260312000123'};
const key = [target.corp_code, target.fiscal_year, target.scope, target.rcept_no].join('_');
const history = [
  {run_id: 'run-1', request: '서진시스템 2025 연결 재무 분석', status: 'writing', updated_at: '2026-12-12T08:18:00Z'},
  {run_id: 'run-2', request: '경쟁사 3분기 실적 비교', status: 'completed', updated_at: '2026-12-11T08:18:00Z'},
  {run_id: 'run-3', request: '우발채무 공시 근거 조사', status: 'researching', updated_at: '2026-12-10T08:18:00Z'},
  {run_id: 'run-4', request: '2024 사업보고서 점검', status: 'completed', updated_at: '2026-12-09T08:18:00Z'},
  {run_id: 'run-5', request: '리스크 요약 브리핑', status: 'completed', updated_at: '2026-12-08T08:18:00Z'}
];
const plan = {
  company: target.company, corp_code: target.corp_code, years: [2025], scope: 'consolidated',
  objective: '서진시스템의 2025년 연결 기준 수익성과 재무 상태를\n공시 원문 근거로 분석해요.',
  subtopics: [
    {title: '영업이익 변동의 주요 원인', questions: ['영업이익이 전년 대비 달라진 이유는 무엇인가요?'], metrics: ['영업이익', '매출원가']},
    {title: '영업활동현금흐름 변동', questions: ['영업활동현금흐름이 달라진 원인은 무엇인가요?'], metrics: ['영업현금흐름', '운전자본']},
    {title: '우발채무와 소송사건', questions: ['공시된 소송사건의 건수와 소송가액은 얼마인가요?'], metrics: ['소송 건수', '소송가액']},
    {title: '지급보증과 담보 제공 자산', questions: ['지급보증과 담보로 제공한 자산은 무엇인가요?'], metrics: ['지급보증', '담보 자산']}
  ],
  focus: ['원문 표·주석 대조', '추정 수치 금지'], notes: []
};
const organization = {human_manager: 'A', departments: {
  planning: {leader: 'B', members: [], name: '계획 수립'},
  research: {leader: 'C', members: ['D'], name: '재무·문서 조사'},
  verification: {leader: 'E', members: [], name: '독립 검증'},
  writing: {leader: 'F', members: [], name: '보고서 작성'}
}};
const baseEvents = [
  {seq: 1, created_at: '2026-12-12T07:43:00Z', kind: 'request_received', mode: 'mock'},
  {seq: 2, created_at: '2026-12-12T07:43:05Z', kind: 'meeting', stage: 'planning', record_type: 'system_agenda', detail: '요청 범위 검토'},
  {seq: 3, created_at: '2026-12-12T07:44:00Z', kind: 'approval_requested', stage: 'plan'},
  {seq: 4, created_at: '2026-12-12T07:50:00Z', kind: 'human_decision', stage: 'plan', approve: true},
  {seq: 5, created_at: '2026-12-12T07:51:00Z', kind: 'task_started', actor: 'C', work: '재무 수치 조사'},
  {seq: 51, created_at: '2026-12-12T07:51:30Z', kind: 'task_completed', actor: 'B', work: '조사 계획 정리'},
  {seq: 52, created_at: '2026-12-12T07:57:00Z', kind: 'agent_task_completed', agent_id: 'D', work: '주석 근거 조사'},
  {seq: 53, created_at: '2026-12-12T07:59:00Z', kind: 'task_completed', actor: 'E', work: '독립 검증'},
  {seq: 6, created_at: '2026-12-12T07:58:00Z', kind: 'task_completed', actor: 'C', work: '재무 수치 조사'},
  {seq: 7, created_at: '2026-12-12T08:00:00Z', kind: 'task_started', actor: 'F', work: '분석 해석 초안'},
  {seq: 8, created_at: '2026-12-12T08:05:00Z', kind: 'guard_checked', stage: 'research', passed: true}
];
function makeRun(status, extra = {}) {
  return {run_id: 'run-1', request: {request: '서진시스템 2025년 연결 기준 재무제표를 분석해서 보고서로 정리해줘', targets: [target], mode: 'mock'},
    status, revision: 1, plans: {[key]: plan}, decisions: {}, organization, agent_states: {},
    created_at: '2026-12-12T07:43:00Z', updated_at: '2026-12-12T08:18:00Z', ...extra};
}
module.exports = function fixtures(state) {
  switch (state) {
    case 'home': return {runs: []};
    case 'home-history': return {runs: history, search: '?run_id='};
    case 'history-fail': return {runsFail: true};
    case 'home-list': return {runs: history, run: makeRun('writing'), events: baseEvents, after: "$('new-chat').click();"};
    case 'compose-error': return {runs: [], after: "$('composer').requestSubmit();"};
    case 'settings': return {runs: history, run: makeRun('writing'), events: baseEvents, after: "$('new-chat').click(); $('settings').click();"};
    case 'conditions': return {runs: history, run: makeRun('writing'), events: baseEvents, after: "$('new-chat').click(); $('quick-seojin').click(); $('request-input').value = '서진시스템의 2025년 연결 기준\\n수익성과 재무 상태를 분석해줘'; $('composer').requestSubmit();"};
    case 'conditions-error': return {runs: history, run: makeRun('writing'), events: baseEvents, after: "$('new-chat').click(); $('quick-seojin').click(); $('request-input').value = '서진시스템의 2025년 연결 기준\\n수익성과 재무 상태를 분석해줘'; $('composer').requestSubmit(); $('rcept-no').value = '2026032300154'; $('condition-form').requestSubmit();"};
    case 'planning': return {runs: history, run: makeRun('planning'), events: baseEvents.slice(0, 2), search: '?run_id=run-1'};
    case 'plan': return {runs: history, run: makeRun('awaiting_plan_approval'), events: baseEvents.slice(0, 3), search: '?run_id=run-1'};
    case 'plan-reject': return {runs: history, run: makeRun('awaiting_plan_approval'), events: baseEvents.slice(0, 3), search: '?run_id=run-1', after: "$('plan-reject-open').click(); $('plan-reject-reason').value = '3번 항목은 소송가액뿐 아니라\\n소송 상대방과 진행 단계도 같이 조사해 주세요.'; $('plan-reject-reason').dispatchEvent(new Event('input')); $('plan-reject-reason').blur();"};
    case 'plan-uncertain': return {runs: history, run: makeRun('awaiting_plan_approval'), events: baseEvents.slice(0, 3), search: '?run_id=run-1', after: "planDecisionUncertain = true; renderRun(currentRun);"};
    case 'ready': return {runs: history, run: makeRun('ready'), events: baseEvents.slice(0, 4), search: '?run_id=run-1'};
    case 'activity-live': return {runs: history, run: makeRun('writing', {request: {request: '서진시스템 2025년 연결 기준 재무제표를 분석해서 보고서로 정리해줘', targets: [target], mode: 'live'}}), events: baseEvents, search: '?run_id=run-1'};
    case 'drawer': return {runs: history, run: makeRun('writing'), events: baseEvents, search: '?run_id=run-1', after: "document.querySelector('[data-agent-id=F].activity-agent').click();"};
    case 'log': return {runs: history, run: makeRun('writing'), events: baseEvents, search: '?run_id=run-1', after: "$('ws-tab-log').click();"};
    case 'guard': return {runs: history, run: makeRun('writing', {guard_history: [{stage: 'collection', attempt: 1, passed: false, mode: 'mock', python: {passed: false, issues: [{severity: 'blocking', category: 'numeric', message: '수치 근거 불일치'}]}, llm: {executed: true, passed: true, reviewer: 'E', review: {speech: '근거 확인'}}}, {stage: 'collection', attempt: 2, passed: true, mode: 'mock', python: {passed: true, issues: []}, llm: {executed: true, passed: true, reviewer: 'E', review: {speech: '재검증 통과', issues: [{severity: 'warning', category: 'completeness', message: '추가 확인 필요'}]}}}]}), events: baseEvents, search: '?run_id=run-1', after: "$('ws-tab-guard').click();"};
    case 'activity': return {runs: history, run: makeRun('writing'), events: baseEvents, search: '?run_id=run-1'};
    case 'final-card': return {runs: history, run: makeRun('awaiting_final_approval', {verification: {issues: [{code: 'number_not_in_source', severity: 'warning', detail: '원문 근거와 수치 연결 재확인'}, {code: '연구 불완전', severity: 'warning', detail: '추가 확인이 필요한 항목'}, {code: '의미 검토 필요', severity: 'warning', detail: '수치 해석 맥락 재검토'}]}}), events: [...baseEvents, {seq: 9, created_at: '2026-12-12T08:18:00Z', kind: 'approval_requested', stage: 'final'}], report: '# 서진시스템 2025 연결 기준 재무 분석\n\n수익성 · 현금흐름 · 재무안정성 · 리스크 관점\n\n> 저장된 보고서 Markdown의 요약과 핵심 판단이 여기에 표시돼요.\n\n## 01 영업이익 변동의 주요 원인\n\n원문 표와 주석을 기준으로 변동 요인과 계산 근거를 설명해요.\n\n## 02 영업활동현금흐름 변동\n\n현금흐름 변동의 주요 항목과 전기 대비 차이를 정리해요.', search: '?run_id=run-1'};
    case 'final-open': return {runs: history, run: makeRun('awaiting_final_approval', {verification: {issues: [{code: 'number_not_in_source', severity: 'warning', detail: '원문 근거와 수치 연결 재확인'}, {code: '연구 불완전', severity: 'warning', detail: '추가 확인이 필요한 항목'}, {code: '의미 검토 필요', severity: 'warning', detail: '수치 해석 맥락 재검토'}]}}), events: [...baseEvents, {seq: 9, created_at: '2026-12-12T08:18:00Z', kind: 'approval_requested', stage: 'final'}], report: '# 서진시스템 2025 연결 기준 재무 분석\n\n수익성 · 현금흐름 · 재무안정성 · 리스크 관점\n\n> 저장된 보고서 Markdown의 요약과 핵심 판단이 여기에 표시돼요.\n\n## 01 영업이익 변동의 주요 원인\n\n원문 표와 주석을 기준으로 변동 요인과 계산 근거를 설명해요.\n\n## 02 영업활동현금흐름 변동\n\n현금흐름 변동의 주요 항목과 전기 대비 차이를 정리해요.', search: '?run_id=run-1', after: "$('final-open-report').click();"};
    case 'final-reject': return {runs: history, run: makeRun('awaiting_final_approval', {verification: {issues: [{code: 'number_not_in_source', severity: 'warning', detail: '원문 근거와 수치 연결 재확인'}, {code: '연구 불완전', severity: 'warning', detail: '추가 확인이 필요한 항목'}, {code: '의미 검토 필요', severity: 'warning', detail: '수치 해석 맥락 재검토'}]}}), events: [...baseEvents, {seq: 9, created_at: '2026-12-12T08:18:00Z', kind: 'approval_requested', stage: 'final'}], report: '# 서진시스템 2025 연결 기준 재무 분석\n\n수익성 · 현금흐름 · 재무안정성 · 리스크 관점\n\n> 저장된 보고서 Markdown의 요약과 핵심 판단이 여기에 표시돼요.\n\n## 01 영업이익 변동의 주요 원인\n\n원문 표와 주석을 기준으로 변동 요인과 계산 근거를 설명해요.\n\n## 02 영업활동현금흐름 변동\n\n현금흐름 변동의 주요 항목과 전기 대비 차이를 정리해요.', search: '?run_id=run-1', after: "$('final-open-report').click(); setTimeout(() => { $('reject-final').click(); $('final-reject-comment').value = '3번 우발채무 섹션에 소송 상대방과\\n진행 단계를 추가해 주세요.'; $('final-reject-comment').dispatchEvent(new Event('input')); $('final-reject-comment').blur(); }, 300);"};
    case 'final-uncertain': return {runs: history, run: makeRun('awaiting_final_approval', {verification: {issues: [{code: 'number_not_in_source', severity: 'warning', detail: '원문 근거와 수치 연결 재확인'}, {code: '연구 불완전', severity: 'warning', detail: '추가 확인이 필요한 항목'}, {code: '의미 검토 필요', severity: 'warning', detail: '수치 해석 맥락 재검토'}]}}), events: [...baseEvents, {seq: 9, created_at: '2026-12-12T08:18:00Z', kind: 'approval_requested', stage: 'final'}], report: '# 서진시스템 2025 연결 기준 재무 분석\n\n수익성 · 현금흐름 · 재무안정성 · 리스크 관점\n\n> 저장된 보고서 Markdown의 요약과 핵심 판단이 여기에 표시돼요.\n\n## 01 영업이익 변동의 주요 원인\n\n원문 표와 주석을 기준으로 변동 요인과 계산 근거를 설명해요.\n\n## 02 영업활동현금흐름 변동\n\n현금흐름 변동의 주요 항목과 전기 대비 차이를 정리해요.', search: '?run_id=run-1', after: "$('final-open-report').click(); setTimeout(() => { finalDecisionUncertain = true; updateFinalDecisionUI(currentRun); }, 300);"};
    case 'revision': return {runs: history, run: makeRun('needs_revision', {decisions: {d1: {stage: 'final', approve: false, comment: '3번 우발채무 섹션에 소송 상대방과\n진행 단계를 추가해 주세요.'}}}), events: [...[...baseEvents, {seq: 9, created_at: '2026-12-12T08:18:00Z', kind: 'approval_requested', stage: 'final'}], {seq: 10, created_at: '2026-12-12T08:19:00Z', kind: 'human_decision', stage: 'final', approve: false}], search: '?run_id=run-1'};
    case 'done': return {runs: history, run: makeRun('completed', {evidences: {k: [{evidence_id: 'e1', source_file: '재무제표 원문', source_xpath: '표 · 재무 수치'}, {evidence_id: 'e2', source_file: '주석 원문', source_xpath: '세부 설명 · 약정'}, {evidence_id: 'e3', source_file: '공시 자료', source_xpath: '공시 메타데이터'}, {evidence_id: 'e4', source_file: '검증 기록', source_xpath: 'Guard · 근거 연결'}]}, verification: {issues: [{code: 'number_not_in_source', severity: 'warning', detail: '원문 근거와 수치 연결 재확인'}, {code: '연구 불완전', severity: 'warning', detail: '추가 확인이 필요한 항목'}, {code: '의미 검토 필요', severity: 'warning', detail: '수치 해석 맥락 재검토'}]}}), events: [...[...baseEvents, {seq: 9, created_at: '2026-12-12T08:18:00Z', kind: 'approval_requested', stage: 'final'}], {seq: 10, created_at: '2026-12-12T08:21:00Z', kind: 'human_decision', stage: 'final', approve: true}], report: '# 서진시스템 2025 연결 기준 재무 분석\n\n수익성 · 현금흐름 · 재무안정성 · 리스크 관점\n\n> 저장된 보고서 Markdown의 요약과 핵심 판단이 여기에 표시돼요.\n\n## 01 영업이익 변동의 주요 원인\n\n원문 표와 주석을 기준으로 변동 요인과 계산 근거를 설명해요.\n\n## 02 영업활동현금흐름 변동\n\n현금흐름 변동의 주요 항목과 전기 대비 차이를 정리해요.', search: '?run_id=run-1', after: "$('done-open-report').click();"};
    case 'final': return {runs: history, run: makeRun('awaiting_final_approval', {report: '# 서진시스템 보고서\n\n본문'}), events: baseEvents, report: '# 서진시스템 2025 연결 재무 분석\n\n## 요약\n\n수익성이 개선됐어요.', search: '?run_id=run-1'};
    case 'completed': return {runs: history, run: makeRun('completed'), events: baseEvents, report: '# 서진시스템 2025 연결 재무 분석\n\n## 요약\n\n수익성이 개선됐어요.', search: '?run_id=run-1'};
    case 'failed': return {runs: history, run: makeRun('guard_failed', {error: {code: 'GuardRejected', message: '원문에서 수치를 찾지 못했어요.'}, verification: {issues: [{code: 'number_not_in_source', severity: 'blocking'}, {code: 'number_not_in_source', severity: 'blocking'}, {code: 'number_not_in_source', severity: 'blocking'}]}}), events: [...baseEvents.slice(0, 5), {seq: 60, created_at: '2026-12-12T07:55:00Z', kind: 'guard_rollback', stage: 'collection'}, {seq: 61, created_at: '2026-12-12T07:58:00Z', kind: 'guard_rollback', stage: 'collection'}, {seq: 62, created_at: '2026-12-12T08:00:00Z', kind: 'guard_exhausted', stage: 'collection'}, {seq: 63, created_at: '2026-12-12T08:00:00Z', kind: 'execution_stopped', status: 'guard_failed'}], search: '?run_id=run-1'};
    case 'budget': return {runs: history, run: makeRun('budget_exhausted', {error: {code: 'OfficeLimit', message: '설정된 실행 예산에 도달했습니다.'}}), events: [...baseEvents, {seq: 70, created_at: '2026-12-12T08:31:00Z', kind: 'execution_stopped', status: 'budget_exhausted'}], search: '?run_id=run-1'};
    default: throw new Error('unknown state ' + state);
  }
};
