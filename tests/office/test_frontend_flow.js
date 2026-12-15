const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

class Element {
  constructor(id = '', dataset = {}) {
    this.id = id;
    this.dataset = dataset;
    this.value = '';
    this.textContent = '';
    this.innerHTML = '';
    this.hidden = false;
    this.disabled = false;
    this.attributes = {};
    this.children = [];
    this.listeners = {};
    this.classes = new Set();
    this.classList = {
      add: (...names) => names.forEach(name => this.classes.add(name)),
      remove: (...names) => names.forEach(name => this.classes.delete(name)),
      toggle: (name, force) => {
        if (force === undefined ? !this.classes.has(name) : force) this.classes.add(name);
        else this.classes.delete(name);
      }
    };
  }
  addEventListener(type, listener) { this.listeners[type] = listener; }
  setAttribute(name, value) { this.attributes[name] = value; if (name === 'class') this.className = value; }
  getBoundingClientRect() {
    if (this.id === 'agent-canvas') return {left: 0, top: 0, width: 600, height: 400};
    const centers = {A: [300, 48], B: [90, 168], C: [230, 168], D: [230, 300], E: [370, 168], F: [510, 168]};
    const [x, y] = centers[this.dataset.agentId] || [0, 0];
    return {left: x - 32, top: y - 32, width: 64, height: 64};
  }
  querySelectorAll(selector) {
    const className = selector.startsWith('.') ? selector.slice(1) : '';
    const matches = [];
    const visit = node => {
      for (const child of node.children || []) {
        if (className && String(child.className || '').split(/\s+/).includes(className)) matches.push(child);
        visit(child);
      }
    };
    visit(this);
    return matches;
  }
  querySelector(selector) { return this.querySelectorAll(selector)[0] || null; }
  append(...children) { this.children.push(...children); }
  replaceChildren(...children) { this.children = children; }
  focus() { this.focused = true; }
  reset() {}
  click() { this.clicked = true; }
}

function loadOfficeApp(options = {}) {
  const config = options;
  const elements = new Map();
  const element = id => {
    if (!elements.has(id)) elements.set(id, new Element(id));
    return elements.get(id);
  };
  const years = [new Element('year-2025', {year: '2025'}), new Element('year-2024', {year: '2024'}), new Element('custom-year')];
  const scopes = [new Element('scope-consolidated', {scope: 'consolidated'}), new Element('scope-separate', {scope: 'separate'})];
  const quickCards = [
    new Element('quick-seojin', {requestId: 'seojin-2025'}),
    new Element('quick-comparison', {request: '기업별 주요 재무 지표와 재무 건전성을 비교해줘.'}),
    new Element('quick-report', {request: '보고서의 주요 주장과 공시 근거를 대조해 검증해줘.'})
  ];
  const detailTabs = ['organization', 'reports', 'meetings', 'verification', 'errors', 'events', 'final-report'].map(tab => new Element('detail-' + tab, {detailTab: tab}));
  const detailSections = detailTabs.map(tab => new Element('section-' + tab.dataset.detailTab, {detailSection: tab.dataset.detailTab}));
  const eventFilters = ['all', 'task', 'report', 'verification', 'approval'].map(filter => new Element('filter-' + filter, {eventFilter: filter}));
  const calls = [];
  const timers = [];
  let nextTimerId = 0;
  let createdRun = options.run || null;
  const events = config.events || [
    {seq: 1, created_at: '2026-01-02T03:04:05Z', kind: 'request_received', mode: 'mock'},
    {seq: 2, created_at: '2026-01-02T03:04:06Z', kind: 'meeting', stage: 'planning', record_type: 'system_agenda', detail: '요청 범위 검토'},
    {seq: 3, created_at: '2026-01-02T03:04:07Z', kind: 'approval_requested', stage: 'plan'}
  ];
  const makePlan = target => ({
    company: target.company, corp_code: target.corp_code, years: [target.fiscal_year], scope: target.scope,
    objective: '영업이익과 현금흐름 원인을 확인합니다.',
    subtopics: [{id: 'profitability', title: '수익성 분석', questions: ['영업이익 변동 원인은 무엇인가?'], metrics: ['영업이익'], db_items: [], db_ratios: [], account_items: []}],
    focus: ['연결 재무제표 기준'], notes: ['원문 주석을 함께 확인']
  });
  const documentListeners = {};
  const document = {
    body: new Element('body'),
    addEventListener(type, listener) { documentListeners[type] = listener; },
    getElementById: element,
    createElement: tag => { const node = new Element(tag); node.tagName = tag.toUpperCase(); return node; },
    createElementNS: (namespace, tag) => { const node = new Element(tag); node.tagName = tag.toUpperCase(); return node; },
    querySelectorAll(selector) {
      if (selector === 'img[data-icon]') return [];
      if (selector === '.quick-card') return quickCards;
      if (selector === '.year-option[data-year]') return years.slice(0, 2);
      if (selector === '.year-option') return years;
      if (selector === '.scope-option') return scopes;
      if (selector === '[data-detail-tab]') return detailTabs;
      if (selector === '[data-detail-section]') return detailSections;
      if (selector === '[data-event-filter]') return eventFilters;
      return [];
    }
  };
  const fetch = async (url, options = {}) => {
    calls.push({url, options});
    if (typeof config.fetch === 'function') return config.fetch(url, options);
    if (options.method === 'POST' && url === '/api/office/runs') {
      const payload = JSON.parse(options.body);
      const target = payload.targets[0];
      const key = [target.corp_code, target.fiscal_year, target.scope, target.rcept_no].join('_');
      createdRun = {
        run_id: 'mock-run-id', request: payload, status: 'awaiting_plan_approval',
        revision: 1, plans: {[key]: makePlan(target)}, decisions: {},
        organization: {departments: {
          planning: {leader: 'B', members: [], name: '계획 수립'},
          research: {leader: 'C', members: ['D'], name: '재무·문서 조사'},
          verification: {leader: 'E', members: [], name: '독립 검증'},
          writing: {leader: 'F', members: [], name: '보고서 작성'}
        }}, agent_states: {}
      };
      return {ok: true, status: 201, json: async () => createdRun};
    }
    if (url === '/api/office/runs' && options.method !== 'POST') {
      return {ok: true, status: 200, json: async () => config.runs || []};
    }
    if (options.method === 'POST' && url.endsWith('/decisions/plan')) {
      const payload = JSON.parse(options.body);
      if (config.decisionFailure) return {ok: false, status: 409, json: async () => ({detail: 'decision failed'})};
      createdRun.status = payload.approve ? 'ready' : 'planning';
      createdRun.decisions[payload.decision_id] = {stage: 'plan', ...payload};
      return {ok: true, status: 200, json: async () => createdRun};
    }
    if (options.method === 'POST' && url.endsWith('/advance')) {
      if (config.advanceFailure) return {ok: false, status: 409, json: async () => ({detail: 'advance failed'})};
      // 실제 서버처럼 반려 뒤에는 계획 재작성, 보완 요청 뒤에는 새 초안 작성으로 이어진다.
      createdRun.status = createdRun.status === 'planning' ? 'awaiting_plan_approval' : createdRun.status === 'needs_revision' ? 'writing' : 'researching';
      events.push({seq: 4, created_at: '2026-01-02T03:04:08Z', kind: 'task_started', work: '자료 조사'});
      return {ok: true, status: 202, json: async () => ({run_id: createdRun.run_id, accepted: true})};
    }
    if (url === '/api/office/models') {
      if (!config.modelOptions) return {ok: false, status: 404, json: async () => ({detail: 'Not Found'})};
      return {ok: true, status: 200, json: async () => ({default: 'gpt6', agents: ['B', 'C', 'D', 'E', 'F'], options: config.modelOptions})};
    }
    if (url === '/api/office/health') {
      // 서버가 --allow-live로 켜졌는지. config.allowLive는 값 또는 호출할 때마다 읽는 함수.
      const allowLive = typeof config.allowLive === 'function' ? config.allowLive() : Boolean(config.allowLive);
      return {ok: true, status: 200, json: async () => ({status: 'ok', allow_live: allowLive, human_approval_required: true})};
    }
    if (options.method === 'POST' && url === '/api/office/targets/resolve' && config.resolveTargets) {
      return config.resolveTargets(JSON.parse(options.body).request);
    }
    if (options.method === 'POST' && url.endsWith('/resume')) {
      if (config.resumeFailure) return {ok: false, status: 409, json: async () => ({detail: 'resume failed'})};
      // 실제 서버처럼 같은 실행 ID에서 마지막 저장 지점부터 다시 진행한다.
      createdRun.status = 'researching';
      createdRun.updated_at = '2026-01-02T03:05:00Z';
      events.push({seq: 90, created_at: '2026-01-02T03:05:00Z', kind: 'resume_started'});
      return {ok: true, status: 202, json: async () => ({run_id: createdRun.run_id, accepted: true, resume: true})};
    }
    if (url.includes('/report.pdf?final=')) {
      if (config.pdfFailure) return {ok: false, status: 503, json: async () => ({detail: 'Chrome을 찾지 못했습니다.'})};
      return {ok: true, status: 200, blob: async () => ({type: 'application/pdf'})};
    }
    if (url.includes('/report?final=')) {
      if (config.reportFailure || createdRun?.status === 'needs_revision') return {ok: false, status: 409, text: async () => 'report unavailable'};
      return {ok: true, status: 200, text: async () => config.reportText || '# Stored report draft'};
    }
    if (options.method === 'POST' && url.endsWith('/decisions/final')) {
      if (config.finalDecisionFailure) return {ok: false, status: 409, json: async () => ({detail: 'final decision failed'})};
      const payload = JSON.parse(options.body);
      createdRun.status = payload.approve ? 'completed' : 'needs_revision';
      if (!payload.approve) { createdRun.report = ''; createdRun.verification = null; }
      createdRun.decisions = {...createdRun.decisions, [payload.decision_id]: {stage: 'final', ...payload}};
      return {ok: true, status: 200, json: async () => createdRun};
    }
    if (url.includes('/events?after=')) return {ok: true, status: 200, json: async () => events.filter(event => event.seq > Number(new URLSearchParams(url.split('?')[1]).get('after') || 0))};
    if (createdRun && url === '/api/office/runs/' + createdRun.run_id) return {ok: true, status: 200, json: async () => createdRun};
    return {ok: true, status: 200, json: async () => []};
  };
  const urlWrites = [];
  const windowObject = {scrollTo() {}, location: {search: options.search || '', pathname: '/'}, history: {replaceState(_state, _title, url) { urlWrites.push(url); }}};
  if (options.localStorage) windowObject.localStorage = options.localStorage;
  if (options.innerWidth) windowObject.innerWidth = options.innerWidth;
  const context = {document, fetch, URLSearchParams, window: windowObject, console,
    URL: {createObjectURL: () => 'blob:office-report', revokeObjectURL() {}},
    setTimeout(fn, delay) { const timer = {id: ++nextTimerId, fn, delay, cleared: false}; timers.push(timer); return timer.id; },
    clearTimeout(id) { const timer = timers.find(item => item.id === id); if (timer) timer.cleared = true; }};
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../../frontend/office/app.js'), 'utf8'), context);
  return {element, years, scopes, quickCards, detailTabs, detailSections, eventFilters, calls, timers, documentListeners, document, urlWrites, getRun: () => createdRun};
}

function deferred() {
  let resolve;
  let reject;
  const promise = new Promise((resolvePromise, rejectPromise) => { resolve = resolvePromise; reject = rejectPromise; });
  return {promise, resolve, reject};
}

function jsonResponse(value, status = 200) {
  return {ok: status >= 200 && status < 300, status, json: async () => value};
}

function textResponse(value, status = 200) {
  return {ok: status >= 200 && status < 300, status, text: async () => value};
}

function qaRun(runId, status, extra = {}) {
  const target = {company: 'QA 회사 ' + runId, corp_code: '12345678', fiscal_year: 2025,
    scope: 'consolidated', rcept_no: '20260101000000'};
  const key = [target.corp_code, target.fiscal_year, target.scope, target.rcept_no].join('_');
  return {
    run_id: runId, status, revision: 1, request: {mode: 'mock', request: '검수 요청 ' + runId, targets: [target]},
    organization: {departments: {}}, agent_states: {}, department_reports: [], meetings: [],
    guard_history: [], guard_retries: {}, verification_history: [], verification: {issues: []},
    plans: {[key]: {objective: '검수 계획', subtopics: [], focus: [], notes: []}}, decisions: {},
    findings: {}, evidences: {}, drafts: {}, report: '', ...extra,
  };
}

function qaFetch({runs, events, reports, detailHandlers = {}, eventHandlers = {}, reportHandlers = {}}) {
  return async (url, options = {}) => {
    if (url === '/api/office/runs' && options.method !== 'POST') return jsonResponse(runs.map(run => ({run_id: run.run_id, status: run.status, updated_at: run.updated_at || ''})));
    const match = url.match(/^\/api\/office\/runs\/([^/?]+)(?:\/events(?:\?after=(\d+))?|\/report\?final=(true|false))?$/);
    if (!match) return jsonResponse({});
    const [, runId, after, final] = match;
    if (url.includes('/report?final=')) {
      if (reportHandlers[runId]) return reportHandlers[runId](url, options);
      return reports?.[runId] ? textResponse(reports[runId][final === 'true' ? 'final' : 'draft']) : textResponse('report not found', 409);
    }
    if (url.includes('/events?after=')) {
      if (eventHandlers[runId]) return eventHandlers[runId](url, options);
      return jsonResponse((events?.[runId] || []).filter(event => Number(event.seq) > Number(after || 0)));
    }
    if (detailHandlers[runId]) return detailHandlers[runId](url, options);
    const run = runs.find(item => item.run_id === runId);
    return run ? jsonResponse(run) : jsonResponse({detail: 'missing'}, 404);
  };
}

async function settleUi() {
  await new Promise(resolve => setImmediate(resolve));
  await new Promise(resolve => setImmediate(resolve));
}

test('chat request is preserved, invalid conditions do not POST, and valid mock payload follows the API contract', async () => {
  // 대상 자동 조회(POST /targets/resolve)는 실행을 만들지 않는 읽기 전용 조회라 실행 생성 POST에서 뺀다.
  const {element, years, scopes, calls} = loadOfficeApp();
  await new Promise(resolve => setImmediate(resolve));

  const request = '삼성전자의 재무 상태와 수익성을 분석해줘.';
  element('request-input').value = request;
  await element('composer').listeners.submit({preventDefault() {}});
  assert.equal(element('screen-new-chat').hidden, true);
  assert.equal(element('screen-conditions').hidden, false);
  assert.equal(element('prompt-summary').value, request);

  await element('condition-form').listeners.submit({preventDefault() {}});
  assert.equal(calls.filter(call => call.options.method === 'POST' && !call.url.endsWith('/targets/resolve')).length, 0);
  assert.match(element('condition-feedback').textContent, /회사명을 입력/);

  element('company').value = '삼성전자';
  element('corp-code').value = '123';
  years[0].listeners.click();
  element('rcept-no').value = '20260312000711';
  await element('condition-form').listeners.submit({preventDefault() {}});
  assert.match(element('condition-feedback').textContent, /corp_code.*8자리/);
  assert.equal(calls.filter(call => call.options.method === 'POST' && !call.url.endsWith('/targets/resolve')).length, 0);

  element('corp-code').value = '00126380';
  element('rcept-no').value = '20260312';
  await element('condition-form').listeners.submit({preventDefault() {}});
  assert.match(element('condition-feedback').textContent, /rcept_no.*14자리/);
  assert.equal(calls.filter(call => call.options.method === 'POST' && !call.url.endsWith('/targets/resolve')).length, 0);

  element('rcept-no').value = '20260312000711';
  scopes[1].listeners.click();
  await element('condition-form').listeners.submit({preventDefault() {}});

  const postCalls = calls.filter(call => call.options.method === 'POST' && !call.url.endsWith('/targets/resolve'));
  assert.equal(element('screen-progress').hidden, false);
  assert.equal(element('screen-conditions').hidden, true);
  assert.equal(element('run-company').textContent, element('company').value);
  assert.match(element('run-status').textContent, /계획 승인 대기/);
  // 03-I 배너: 시안 문구("모의 실행이에요" / 모의 데이터 안내)로 바뀌어 한국어 문구를 확인한다.
  assert.equal(element('run-mode-banner').hidden, false);
  assert.match(element('run-mode-note').textContent, /모의 데이터예요/);
  // AGENTS.md: 회의 안건·모의 기록을 실제 모델 발화로 보이지 않게 하는 핵심 문장
  assert.match(element('run-mode-note').textContent, /실제 자료 조사나 모델 응답이 아니에요/);
  assert.equal(element('agent-grid').children.length, 5);
  assert.equal(element('agent-grid').children[2].children.length, 3);
  assert.equal(element('event-list').children.length, 3);
  assert.match(element('event-list').children[1].children[0].textContent, /시스템 회의 안건/);
  assert.match(element('event-list').children[1].children[1].textContent, /시스템이 기록한 안건/);
  assert.equal(calls.some(call => call.url === '/api/office/runs/mock-run-id'), true);
  assert.equal(calls.some(call => call.url === '/api/office/runs/mock-run-id/events?after=0'), true);
  assert.equal(postCalls.length, 1);
  assert.equal(postCalls[0].url, '/api/office/runs');
  assert.deepEqual(JSON.parse(postCalls[0].options.body), {
    request,
    targets: [{company: '삼성전자', corp_code: '00126380', fiscal_year: 2025, scope: 'separate', rcept_no: '20260312000711'}],
    mode: 'mock'
  });
  assert.match(element('condition-feedback').textContent, /요청이 등록되었습니다/);

  await element('condition-form').listeners.submit({preventDefault() {}});
  assert.equal(calls.filter(call => call.options.method === 'POST' && !call.url.endsWith('/targets/resolve')).length, 1);
  await element('back-to-chat').listeners.click();
  assert.equal(element('screen-progress').hidden, true);
  assert.equal(element('screen-new-chat').hidden, false);
  assert.equal(element('request-input').value, '');
});

test('root starts a new chat and only lists stored runs in the sidebar', async () => {
  const run = {
    run_id: 'latest-saved-run', status: 'completed',
    request: {mode: 'mock', request: '실제 저장 요청', targets: [{company: '저장 기업'}]},
    organization: {departments: {}}, agent_states: {},
  };
  const {element, calls} = loadOfficeApp({
    run, events: [{seq: 1, kind: 'task_completed', agent_id: 'C'}],
    runs: [{run_id: run.run_id, status: run.status, updated_at: '2026-12-12T07:00:00Z'}],
  });
  await new Promise(resolve => setImmediate(resolve));
  // index.html에서 실행 화면(screen-progress)은 처음부터 hidden이고, 저장된 실행을 스스로 열지 않는다.
  assert.equal(element('screen-new-chat').hidden, false);
  assert.equal(calls.some(call => call.url === '/api/office/runs/' + run.run_id), false, 'no stored run opens by itself');
  assert.equal(element('run-company').textContent, '');
  assert.equal(element('history-list').children.length, 1);
  await element('history-list').children[0].listeners.click();
  assert.equal(element('run-company').textContent, '저장 기업');
  assert.equal(element('screen-progress').hidden, false);
  element('new-chat').listeners.click();
  assert.equal(element('screen-new-chat').hidden, false);
  assert.equal(element('screen-progress').hidden, true);
});

test('run id in the URL reopens the stored run and its events without creating another run', async () => {
  const run = {
    run_id: 'reload-run-id', request: {request: '재진입 분석 요청', mode: 'mock', targets: [{company: '테스트 기업', fiscal_year: 2025, scope: 'consolidated', rcept_no: '20260101000001'}]},
    status: 'planning', organization: {departments: {planning: {leader: 'B', members: [], name: '계획 수립'}}}, agent_states: {}
  };
  const {element, calls} = loadOfficeApp({run, search: '?run_id=reload-run-id'});
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(element('screen-progress').hidden, false);
  assert.equal(element('run-company').textContent, '테스트 기업');
  assert.equal(element('run-status').textContent, '계획 수립 중');
  assert.equal(calls.filter(call => call.options.method === 'POST').length, 0);
  assert.equal(calls.some(call => call.url === '/api/office/runs/reload-run-id/events?after=0'), true);
});

test('Seojin quick request fills editable company and filing fields and submits edited values', async () => {
  const {element, years, scopes, quickCards, calls} = loadOfficeApp();
  quickCards[0].listeners.click();

  assert.match(element('request-input').value, /서진시스템의 2025년 연결 기준 수익성과 재무 상태/);
  assert.match(element('request-input').value, /우발채무 및 약정사항에 공시된 소송사건의 건수와 소송가액/);
  assert.equal(element('company').value, '서진시스템');
  assert.equal(element('corp-code').value, '00838005');
  assert.equal(element('fiscal-year').value, '2025');
  assert.equal(years[0].attributes['aria-pressed'], 'true');
  assert.equal(scopes[0].attributes['aria-pressed'], 'true');
  assert.equal(element('rcept-no').value, '20260323001543');

  await element('composer').listeners.submit({preventDefault() {}});
  assert.equal(element('prompt-summary').value, element('request-input').value);
  element('prompt-summary').value = '수정한 분석 요청';
  element('company').value = '수정 기업';
  element('corp-code').value = '12345678';
  years[1].listeners.click();
  element('rcept-no').value = '20251231000001';
  scopes[1].listeners.click();
  await element('condition-form').listeners.submit({preventDefault() {}});

  const payload = JSON.parse(calls.find(call => call.options.method === 'POST').options.body);
  assert.equal(payload.request, '수정한 분석 요청');
  assert.deepEqual(payload.targets[0], {
    company: '수정 기업', corp_code: '12345678', fiscal_year: 2024,
    scope: 'separate', rcept_no: '20251231000001'
  });
});

test('choosing another quick request clears the Seojin preset and new chat clears all inputs', () => {
  const {element, quickCards, scopes} = loadOfficeApp();
  quickCards[0].listeners.click();
  quickCards[1].listeners.click();
  assert.equal(element('request-input').value, quickCards[1].dataset.request);
  assert.equal(element('company').value, '');
  assert.equal(element('corp-code').value, '');
  assert.equal(element('fiscal-year').value, '');
  assert.equal(element('rcept-no').value, '');
  assert.equal(scopes[0].attributes['aria-pressed'], 'true');
  element('new-chat').listeners.click();
  assert.equal(element('request-input').value, '');
  assert.equal(element('company').value, '');
  assert.equal(element('corp-code').value, '');
  assert.equal(element('fiscal-year').value, '');
  assert.equal(element('rcept-no').value, '');
});

function approvalRun(status = 'awaiting_plan_approval') {
  const target = {company: '테스트 기업', corp_code: '12345678', fiscal_year: 2025, scope: 'consolidated', rcept_no: '20260101000001'};
  const key = [target.corp_code, target.fiscal_year, target.scope, target.rcept_no].join('_');
  return {
    run_id: 'approval-run-id', status, revision: 1,
    request: {request: '계획 확인', mode: 'mock', targets: [target]},
    plans: {[key]: {objective: '실제 계획 목적', years: [2025], scope: 'consolidated', focus: ['영업이익'], notes: ['공시 주석 확인'], subtopics: [{id: 'profitability', title: '수익성', questions: ['변동 원인은?'], metrics: ['영업이익']}]}},
    organization: {departments: {planning: {leader: 'B', members: [], name: '계획 수립'}}},
    agent_states: {}, decisions: {}
  };
}

function reportFixture() {
  const run = approvalRun('researching');
  run.organization.human_manager = 'A';
  run.organization.departments.research = {leader: 'C', members: ['D'], name: '재무·문서 조사'};
  run.organization.departments.writing = {leader: 'F', members: [], name: '보고서 작성'};
  run.agent_states = {C: {status: 'standby', completed_tasks: 2}, D: {status: 'standby', completed_tasks: 2}, F: {status: 'working', completed_tasks: 0}};
  const cSpeech = 'C 구성원 보고: 매출과 영업이익 변동 수치를 대조했습니다.';
  const dSpeech = 'D 구성원 보고: 주석에서 소송 및 담보 설명을 확인했습니다.';
  const fSpeech = 'F 작성 보고: 확인된 자료와 한계를 초안에 반영합니다.';
  const bSpeech = 'B 검토: 자료 보고의 연결성과 추가 조사가 필요한 항목을 검토했습니다.';
  run.department_reports = [
    {agent_id: 'C', revision: 1, round: 1, worker_reports: [
      {agent_id: 'C', task_kind: 'numeric', speech: cSpeech, questions: [], evidence_ids: ['S1']},
      {agent_id: 'D', task_kind: 'document', speech: dSpeech, questions: [], evidence_ids: ['S2']}
    ]},
    {agent_id: 'F', revision: 1, round: 1, speech: fSpeech, questions: [], evidence_ids: ['S1', 'S2']}
  ];
  run.agent_reviews = [{agent_id: 'B', phase: 'meeting_research_recommendations', revision: 1, research_round: 1,
    speech: bSpeech, questions: [], evidence_ids: [], issues: [{detail: '소송 관련 후속 근거를 확인해야 합니다.'}]}];
  run.meetings = [{phase: 'intermediate', completed_at: '2026-05-01T10:05:00Z', transcript: [
    {agent_id: 'C', speech: '중간 회의에서 C가 수치 조사 내용을 공유했습니다.'},
    {agent_id: 'B', speech: '중간 회의에서 B가 공유 내용을 검토했습니다.'}
  ]}];
  const events = [
    {seq: 10, created_at: '2026-05-01T10:00:00Z', kind: 'agent_message', agent_id: 'C', department: 'research', phase: 'research_report', revision: 1, origin: 'mock', message: {speech: cSpeech, evidence_ids: ['S1']}},
    {seq: 11, created_at: '2026-05-01T10:01:00Z', kind: 'agent_message', agent_id: 'D', department: 'research', phase: 'research_report', revision: 1, origin: 'mock', message: {speech: dSpeech, evidence_ids: ['S2']}},
    {seq: 12, created_at: '2026-05-01T10:02:00Z', kind: 'agent_message', agent_id: 'F', department: 'writing', phase: 'writing_report', revision: 1, origin: 'mock', message: {speech: fSpeech, evidence_ids: ['S1', 'S2']}},
    {seq: 13, created_at: '2026-05-01T10:04:00Z', kind: 'agent_message', agent_id: 'B', department: 'planning', phase: 'meeting_research_recommendations', revision: 1, origin: 'mock', message: {speech: bSpeech}},
    {seq: 14, created_at: '2026-05-01T10:05:00Z', kind: 'meeting_completed', phase: 'intermediate', speakers: ['C', 'B']},
    {seq: 15, created_at: '2026-05-01T09:00:00Z', kind: 'task_started', department: 'research', actor: 'C', assignees: ['D'], work: '재무 수치·설명 문서와 근거 수집'},
    {seq: 16, created_at: '2026-05-01T09:01:00Z', kind: 'agent_task_completed', agent_id: 'D', task_id: 'approval-run-id:r1:document_research_round_1:D:1', department: 'research'},
    {seq: 17, created_at: '2026-05-01T10:06:00Z', kind: 'research_requested', targets: {reportFixture: ['litigation']}}
  ];
  return {run, events, cSpeech, dSpeech, fSpeech, bSpeech};
}

function collectNodes(root, predicate, results = []) {
  if (predicate(root)) results.push(root);
  for (const child of root.children || []) collectNodes(child, predicate, results);
  return results;
}

function treeText(root) {
  return [root.textContent || '', ...(root.children || []).map(treeText)].join(' ');
}

test('plan approval screen renders stored brief and organization assignments from the run', async () => {
  const {element} = loadOfficeApp({run: approvalRun(), search: '?run_id=approval-run-id'});
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(element('plan-review').hidden, false);
  assert.equal(element('run-layout').hidden, true);
  assert.equal(element('plan-objective').textContent, '실제 계획 목적');
  assert.equal(element('plan-topics').children.length, 1);
  // 조사 항목 행은 시안대로 [번호, 제목·질문, 지표] 구조라 질문은 행 안 어딘가에 있으면 된다.
  assert.match(treeText(element('plan-topics').children[0]), /변동 원인은\?/);
  assert.match(element('plan-departments').children[0].children[0].textContent, /계획 수립/);
  assert.equal(element('approve-plan').disabled, false);
});

test('approval posts plan decision before advance and resumes the existing progress view', async () => {
  const {element, calls, getRun} = loadOfficeApp({run: approvalRun(), search: '?run_id=approval-run-id'});
  await new Promise(resolve => setImmediate(resolve));
  await element('approve-plan').listeners.click();
  const decisionIndex = calls.findIndex(call => call.url.endsWith('/decisions/plan'));
  const advanceIndex = calls.findIndex(call => call.url.endsWith('/advance'));
  assert.ok(decisionIndex >= 0);
  assert.ok(advanceIndex > decisionIndex);
  const decision = JSON.parse(calls[decisionIndex].options.body);
  assert.equal(decision.actor, 'A');
  assert.equal(decision.approve, true);
  assert.equal(getRun().status, 'researching');
  assert.equal(element('plan-review').hidden, true);
  assert.equal(element('run-layout').hidden, false);
  assert.equal(element('event-list').children.length, 4);
});

test('approval failure does not call advance', async () => {
  const {element, calls} = loadOfficeApp({run: approvalRun(), search: '?run_id=approval-run-id', decisionFailure: true});
  await new Promise(resolve => setImmediate(resolve));
  await element('approve-plan').listeners.click();
  assert.equal(calls.filter(call => call.url.endsWith('/decisions/plan')).length, 1);
  assert.equal(calls.filter(call => call.url.endsWith('/advance')).length, 0);
  assert.equal(element('plan-review').hidden, false);
});

test('rapid duplicate approval clicks are serialized into one decision request', async () => {
  const {element, calls} = loadOfficeApp({run: approvalRun(), search: '?run_id=approval-run-id'});
  await new Promise(resolve => setImmediate(resolve));
  await Promise.all([element('approve-plan').listeners.click(), element('approve-plan').listeners.click()]);
  assert.equal(calls.filter(call => call.url.endsWith('/decisions/plan')).length, 1);
  assert.equal(calls.filter(call => call.url.endsWith('/advance')).length, 1);
});

test('advance failure keeps approved status and retry only calls advance', async () => {
  const config = {run: approvalRun(), search: '?run_id=approval-run-id', advanceFailure: true};
  const {element, calls, getRun} = loadOfficeApp(config);
  await new Promise(resolve => setImmediate(resolve));
  await element('approve-plan').listeners.click();
  assert.equal(getRun().status, 'ready');
  assert.match(element('plan-feedback').textContent, /승인 상태는 유지됩니다/);
  config.advanceFailure = false;
  await element('resume-run').listeners.click();
  assert.equal(calls.filter(call => call.url.endsWith('/decisions/plan')).length, 1);
  assert.equal(calls.filter(call => call.url.endsWith('/advance')).length, 2);
  assert.equal(getRun().status, 'researching');
});

test('already approved run is restored without resending decision and offers resume', async () => {
  const {element, calls} = loadOfficeApp({run: approvalRun('ready'), search: '?run_id=approval-run-id'});
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(element('plan-resume-actions').hidden, false);
  assert.equal(calls.filter(call => call.url.endsWith('/decisions/plan')).length, 0);
});

test('plan rejection requires a reason and uses the supported decisions endpoint', async () => {
  const {element, calls, getRun} = loadOfficeApp({run: approvalRun(), search: '?run_id=approval-run-id'});
  await new Promise(resolve => setImmediate(resolve));
  await element('reject-plan').listeners.click();
  assert.equal(calls.filter(call => call.url.endsWith('/decisions/plan')).length, 0);
  element('plan-reject-reason').value = '조사 범위를 보완해 주세요.';
  await element('reject-plan').listeners.click();
  const decisionCall = calls.find(call => call.url.endsWith('/decisions/plan'));
  assert.equal(JSON.parse(decisionCall.options.body).approve, false);
  assert.equal(JSON.parse(decisionCall.options.body).comment, '조사 범위를 보완해 주세요.');
  // 반려가 저장(planning)된 뒤 계획 재작성을 위해 /advance를 정확히 한 번 부른다.
  const decisionIndex = calls.indexOf(decisionCall);
  const advanceCalls = calls.filter(call => call.url.endsWith('/advance'));
  assert.equal(advanceCalls.length, 1);
  assert.ok(calls.indexOf(advanceCalls[0]) > decisionIndex);
  assert.equal(getRun().status, 'awaiting_plan_approval');
});

test('actual worker reports are selectable and preserve the stored speech and event timestamp', async () => {
  const fixture = reportFixture();
  const {element} = loadOfficeApp({run: fixture.run, events: fixture.events, search: '?run_id=approval-run-id'});
  await new Promise(resolve => setImmediate(resolve));
  const memberButtons = collectNodes(element('report-directory'), node => node.className === 'report-member-button');
  const dButton = memberButtons.find(button => button.children[0]?.textContent.startsWith('D ·'));
  assert.ok(dButton);
  dButton.listeners.click();
  assert.equal(element('report-detail-title').textContent, 'D · 문서 조사 일꾼');
  assert.equal(element('report-detail-body').textContent, fixture.dSpeech);
  assert.match(element('report-detail-meta').textContent, /문서 조사 개별 보고/);
  assert.doesNotMatch(element('report-detail-meta').textContent, /시각 데이터 없음/);
  assert.match(treeText(element('report-detail-meta-list')), /S2/);
});

test('department worker_reports remain distinct from separate department summary and are rendered only when present', async () => {
  const fixture = reportFixture();
  const {element} = loadOfficeApp({run: fixture.run, events: fixture.events, search: '?run_id=approval-run-id'});
  await new Promise(resolve => setImmediate(resolve));
  const text = treeText(element('compiled-report-list'));
  assert.match(text, /C · 재무 조사 반장 취합 기록/);
  assert.match(text, /저장된 구성원 보고 2건/);
  assert.match(text, /별도 반장 요약문 필드가 없습니다/);
  assert.ok(text.includes(fixture.cSpeech));
  assert.ok(text.includes(fixture.dSpeech));
  assert.doesNotMatch(text, /취합 완료/);
});

test('leader panel shows actual B review, meeting transcript, and delivery or follow-up events', async () => {
  const fixture = reportFixture();
  const {element} = loadOfficeApp({run: fixture.run, events: fixture.events, search: '?run_id=approval-run-id'});
  await new Promise(resolve => setImmediate(resolve));
  const reviewText = treeText(element('leader-review-list'));
  const flowText = treeText(element('leader-flow'));
  assert.ok(reviewText.includes(fixture.bSpeech));
  assert.match(reviewText, /소송 관련 후속 근거/);
  assert.match(reviewText, /회의 transcript/);
  assert.match(reviewText, /중간 회의에서 B가 공유 내용을 검토했습니다/);
  assert.match(flowText, /담당 · D · 문서 조사 일꾼/);
  assert.match(flowText, /문서 조사 · 1회차/);
  assert.match(flowText, /추가 조사 대상/);
});

test('no stored reports shows explicit empty states and does not call report or human-message APIs', async () => {
  const run = approvalRun('researching');
  run.department_reports = [];
  run.agent_reviews = [];
  run.meetings = [];
  const {element, calls} = loadOfficeApp({run, search: '?run_id=approval-run-id'});
  await new Promise(resolve => setImmediate(resolve));
  assert.match(element('report-detail-body').textContent, /실제 구성원 보고가 저장되면/);
  assert.match(treeText(element('compiled-report-list')), /저장된 부서 취합 기록이 없습니다/);
  assert.match(treeText(element('leader-review-list')), /저장된 B 반장의 검토 산출물이 없습니다/);
  assert.equal(calls.some(call => /\/report(?:\?|$)/.test(call.url)), false);
  assert.equal(calls.some(call => /\/messages$/.test(call.url)), false);
});

test('new report event appears during polling and report data restores from the run snapshot after reload', async () => {
  const fixture = reportFixture();
  const first = loadOfficeApp({run: fixture.run, events: fixture.events, search: '?run_id=approval-run-id'});
  await new Promise(resolve => setImmediate(resolve));
  const newSpeech = 'D 추가 보고: 보완 요청에 따른 원문을 추가 확인했습니다.';
  fixture.events.push({seq: 18, created_at: '2026-05-01T10:07:00Z', kind: 'agent_message', agent_id: 'D',
    department: 'research', phase: 'research_report', revision: 1, origin: 'mock',
    message: {speech: newSpeech, questions: [], evidence_ids: ['S3']}});
  const poll = first.timers.find(timer => timer.delay === 2500);
  assert.ok(poll);
  await poll.fn();
  assert.match(treeText(first.element('report-directory')), /보고 2건/);

  const second = loadOfficeApp({run: fixture.run, events: fixture.events, search: '?run_id=approval-run-id'});
  await new Promise(resolve => setImmediate(resolve));
  const dButton = collectNodes(second.element('report-directory'), node => node.className === 'report-member-button')
    .find(button => button.children[0]?.textContent.startsWith('D ·'));
  dButton.listeners.click();
  assert.equal(second.element('report-detail-body').textContent, newSpeech);
  assert.equal(second.calls.filter(call => call.options.method === 'POST').length, 0);
});

test('activity canvas uses organization and latest stored event, and does not invent directed transfers', async () => {
  const run = {
    run_id: 'activity-run', status: 'researching', request: {mode: 'live', targets: [{company: '기업', fiscal_year: 2025}]},
    organization: {human_manager: 'A', departments: {research: {name: '재무 조사', leader: 'C', members: ['D']}}}, agent_states: {},
  };
  const events = [
    {seq: 1, kind: 'agent_task_started', agent_id: 'D', department: 'research', task_id: 'doc_task'},
    {seq: 2, kind: 'agent_message', agent_id: 'D', department: 'research', phase: 'research_report', message: {speech: '저장된 조사 발언'}, origin: 'live'},
  ];
  const {element} = loadOfficeApp({run, events, search: '?run_id=activity-run'});
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(element('activity-main').hidden, false);
  assert.equal(element('agent-canvas').children.length, 2);
  assert.equal(collectNodes(element('agent-canvas'), node => node.dataset.agentId === 'D' && /is-active/.test(node.className)).length, 1);
  assert.equal(collectNodes(element('agent-canvas'), node => node.className === 'agent-node-circle').length, 3);
  const departments = element('agent-canvas').children[1];
  assert.equal(departments.children[0].className, 'org-department');
  assert.equal(departments.children[0].children[1].children[0].className, 'activity-agent');
  assert.equal(departments.children[0].children[1].children[1].className, 'org-member-list');
  assert.equal(element('activity-stages').children.length, 4);
  assert.match(element('activity-stages').children[1].className, /is-current/);
  assert.equal(element('current-stage-title').textContent, '수집 결과 취합·보고');
  assert.match(treeText(element('activity-feed')), /저장된 조사 발언/);
  assert.equal(element('activity-transfer').hidden, true);
  assert.equal(element('playback-panel').hidden, false);
  assert.equal(element('event-timeline').children.length, 2);
  assert.deepEqual(element('activity-history').children.map(item => item.children[1].textContent), [
    '#01 · 일꾼 작업 시작', '#02 · 에이전트 보고',
  ]);
  const {element: filteredElement, eventFilters} = loadOfficeApp({run, events, search: '?run_id=activity-run'});
  await new Promise(resolve => setImmediate(resolve));
  eventFilters.find(button => button.dataset.eventFilter === 'report').listeners.click();
  assert.equal(filteredElement('activity-history').children.length, 1);
  assert.match(filteredElement('activity-history').children[0].children[1].textContent, /에이전트 보고/);
});

test('agent selection shows stored details and filters the log to that agent', async () => {
  const run = {
    run_id: 'agent-detail-run', status: 'verifying', request: {mode: 'mock', targets: []},
    organization: {human_manager: 'A', departments: {
      planning: {name: '계획 수립', leader: 'B', members: []},
      research: {name: '재무·문서 조사', leader: 'C', members: ['D']},
      verification: {name: '독립 검증', leader: 'E', members: []},
      writing: {name: '보고서 작성', leader: 'F', members: []},
    }},
    agent_states: {B: {status: 'working'}, F: {status: 'standby'}},
    department_reports: [
      {agent_id: 'C', report: '저장된 C 취합 보고'},
      {agent_id: 'C', worker_reports: [{agent_id: 'D', task_kind: 'document', speech: '저장된 D 보고'}]},
    ],
    agent_reviews: [{agent_id: 'E', phase: 'guard_collection', passed: false, review: 'E 검토에서 확인 필요'}],
  };
  const events = [
    {seq: 1, created_at: '2026-02-01T00:00:01Z', kind: 'task_started', actor: 'B', assignees: ['D'], work: '주석 원문 조사'},
    {seq: 2, created_at: '2026-02-01T00:00:02Z', kind: 'human_message', actor: 'A', recipient: 'D', text: '우발채무 주석을 우선 확인'},
    {seq: 3, created_at: '2026-02-01T00:00:03Z', kind: 'agent_message', agent_id: 'D', recipient: 'C', message: {speech: '소송 주석을 확인했습니다.'}},
    {seq: 4, created_at: '2026-02-01T00:00:04Z', kind: 'guard_checked', agent_id: 'E', stage: 'collection', passed: false, detail: '확인 필요'},
  ];
  const {element, eventFilters} = loadOfficeApp({run, events, search: '?run_id=agent-detail-run'});
  await new Promise(resolve => setImmediate(resolve));
  const nodes = collectNodes(element('agent-canvas'), node => node.dataset.agentId);
  assert.deepEqual(['A', 'B', 'C', 'D', 'E', 'F'].map(id => nodes.some(node => node.dataset.agentId === id)), [true, true, true, true, true, true]);
  for (const id of ['A', 'B', 'C', 'D', 'E', 'F']) {
    nodes.find(node => node.dataset.agentId === id).listeners.click();
    assert.equal(element('agent-detail-panel').hidden, false);
    assert.equal(element('agent-detail-id').textContent, 'ID · ' + id);
  }

  nodes.find(node => node.dataset.agentId === 'D').listeners.click();
  assert.match(element('agent-detail-department').textContent, /재무·문서 조사 · 구성원/);
  assert.equal(element('agent-detail-task').textContent, '주석 원문 조사');
  assert.equal(element('agent-detail-instruction').textContent, '우발채무 주석을 우선 확인');
  assert.equal(element('agent-detail-report').textContent, '소송 주석을 확인했습니다.');
  assert.equal(element('activity-history').children.length, 3);
  eventFilters.find(button => button.dataset.eventFilter === 'report').listeners.click();
  assert.equal(element('activity-history').children.length, 2);
  assert.equal(element('activity-log-scope').textContent, 'D · 문서 조사 일꾼 관련');

  nodes.find(node => node.dataset.agentId === 'E').listeners.click();
  assert.equal(element('agent-detail-verification').children.length, 2);
  assert.match(element('agent-detail-verification').children[0].textContent, /검증 결과 기록.*이슈/);
  assert.match(element('agent-detail-verification').children[1].textContent, /E 검토에서 확인 필요/);
  nodes.find(node => node.dataset.agentId === 'C').listeners.click();
  assert.match(element('agent-detail-report').textContent, /저장된 C 취합 보고/);
  nodes.find(node => node.dataset.agentId === 'F').listeners.click();
  assert.equal(element('agent-detail-report').textContent, '기록 없음');
  assert.equal(element('agent-detail-verification').children[0].textContent, '기록 없음');
  element('clear-agent-selection').listeners.click();
  assert.equal(element('agent-detail-panel').hidden, true);
  assert.equal(element('activity-log-scope').textContent, '전체 에이전트');
});

test('terminal stored events can be replayed and replay state is distinct from the run status', async () => {
  const run = {
    run_id: 'replay-run', status: 'completed', request: {mode: 'mock', targets: [{company: '기업'}]},
    organization: {human_manager: 'A', departments: {research: {name: '조사', leader: 'C', members: ['D']}}}, agent_states: {},
  };
  const events = [
    {seq: 1, created_at: '2026-01-01T00:00:00Z', kind: 'task_started', actor: 'C', assignees: ['D'], work: '원문 자료 확인'},
    {seq: 2, created_at: '2026-01-01T00:00:01Z', kind: 'agent_message', agent_id: 'D', recipient: 'C', message: {speech: '근거를 보고합니다.'}},
  ];
  const {element, timers} = loadOfficeApp({run, events, search: '?run_id=replay-run'});
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(element('playback-panel').hidden, false);
  element('playback-first').listeners.click();
  assert.equal(element('activity-mode').textContent, '기록 재생 · 실제 실행 아님');
  assert.equal(element('playback-position').textContent, '1 / 2');
  assert.equal(element('agent-detail-id').textContent, 'ID · C');
  assert.equal(collectNodes(element('agent-canvas'), node => node.dataset.agentId && /is-active/.test(node.className)).length, 2);
  assert.equal(collectNodes(element('agent-canvas'), node => node.className === 'agent-route-line').length, 1);
  element('playback-speed').value = '500';
  element('playback-speed').listeners.change();
  assert.equal(element('playback-mode-label').textContent, '기록 재생 · 실제 실행 아님');
  assert.equal(timers.at(-1).delay, 500);
  assert.match(element('activity-transfer').children[0].textContent, /C.*D/);
  element('playback-toggle').listeners.click();
  assert.equal(element('playback-toggle').textContent, '재생');
  assert.equal(element('playback-position').textContent, '1 / 2');
  element('playback-toggle').listeners.click();
  assert.equal(element('playback-toggle').textContent, '일시정지');
  element('playback-next').listeners.click();
  assert.equal(element('playback-position').textContent, '2 / 2');
  assert.equal(element('agent-detail-id').textContent, 'ID · D');
  assert.equal(collectNodes(element('agent-canvas'), node => node.className === 'agent-route-line').length, 1);
  element('playback-live').listeners.click();
  assert.match(element('activity-mode').textContent, /Mock 실행/);
  assert.equal(element('playback-position').textContent, '2 / 2');
  assert.equal(element('agent-detail-report').textContent, '근거를 보고합니다.');
});

test('detail tabs render saved meetings, Python and E checks, errors, and the ordered event payloads', async () => {
  const run = {
    run_id: 'detail-run', status: 'guard_failed', request: {mode: 'mock', targets: []},
    organization: {departments: {verification: {leader: 'E', members: []}}}, agent_states: {},
    meetings: [{phase: 'intermediate_review', completed_at: '2026-01-01T00:00:00Z', transcript: [{agent_id: 'B', speech: '회의 발언'}]}],
    guard_history: [{stage: 'report', attempt: 1, passed: false, checked_at: '2026-01-01T00:00:01Z', mode: 'mock',
      python: {passed: true, issues: []},
      llm: {enabled: true, executed: true, passed: false, reviewer: 'E', origin: 'mock', review: {speech: '검토 메모', issues: [{code: 'E-CHECK', severity: 'blocking', detail: '근거 불일치'}]}}}],
    verification: {issues: [{code: 'CHECK', severity: 'warning', detail: '확인 항목'}]},
  };
  const events = [{seq: 3, created_at: '2026-01-01T00:00:02Z', kind: 'guard_rollback', agent_id: 'E', feedback: '수정 요청', payload_value: 'preserved'}];
  const {element, detailTabs, detailSections} = loadOfficeApp({run, events, search: '?run_id=detail-run'});
  await new Promise(resolve => setImmediate(resolve));
  element('view-run-details').listeners.click();
  assert.equal(element('run-detail-view').hidden, false);
  assert.equal(element('activity-main').hidden, true);
  detailTabs.find(tab => tab.dataset.detailTab === 'meetings').listeners.click();
  assert.match(element('meeting-records').children[1].children[2].textContent, /회의 발언/);
  detailTabs.find(tab => tab.dataset.detailTab === 'verification').listeners.click();
  const guardText = treeText(element('verification-records'));
  assert.match(guardText, /전체 검증 현황/);
  assert.match(guardText, /Python 검증/);
  assert.match(guardText, /E 독립 LLM 검토/);
  assert.match(guardText, /검토 메모/);
  assert.match(guardText, /근거 불일치/);
  assert.match(guardText, /상태 불일치/);
  assert.match(guardText, /수정 요청/);
  assert.match(guardText, /오류 처리 및 재검증 이력/);
  detailTabs.find(tab => tab.dataset.detailTab === 'events').listeners.click();
  assert.match(element('all-event-records').children[1].children[0].textContent, /#3/);
  assert.match(element('all-event-records').children[1].children[3].textContent, /preserved/);
  assert.equal(detailSections.find(section => section.dataset.detailSection === 'events').hidden, false);
});

test('Guard summary exposes nested E warnings separately from passed verdicts and final report', async () => {
  const warning = {code: 'number_not_in_source', severity: 'warning', detail: '원문 수치 근거를 추가 확인해야 합니다.'};
  const check = {
    stage: 'report', attempt: 2, passed: true, mode: 'live',
    python: {passed: true, issues: []},
    llm: {enabled: true, executed: true, passed: true, reviewer: 'E', origin: 'live',
      review: {speech: '검토문에서 일부 수치 확인이 필요하다고 언급했습니다.', issues: [warning]}},
  };
  const run = {
    run_id: 'guard-nested-warning', status: 'awaiting_final_approval', request: {mode: 'live', targets: []},
    organization: {departments: {}}, agent_states: {}, guard_history: [check],
    verification: {issues: [warning]},
  };
  const {element, detailTabs} = loadOfficeApp({run, events: [], search: '?run_id=guard-nested-warning'});
  await new Promise(resolve => setImmediate(resolve));
  element('view-run-details').listeners.click();
  detailTabs.find(tab => tab.dataset.detailTab === 'verification').listeners.click();
  const guardText = treeText(element('verification-records'));
  assert.match(guardText, /통과 · 잔여 경고 있음/);
  assert.match(guardText, /현재 잔여 경고/);
  assert.match(guardText, /number_not_in_source/);
  assert.match(guardText, /검토문에서 일부 수치 확인이 필요/);
  assert.doesNotMatch(guardText, /저장된 E 이슈 없음/);
  await element('review-final-button').listeners.click();
  const finalGuard = treeText(element('final-report-guard'));
  assert.match(finalGuard, /전체 Guard · 통과 · 잔여 경고 있음/);
  assert.match(finalGuard, /비차단 경고 · 1건/);
  assert.match(finalGuard, /차단 이슈 · 없음/);
  assert.match(finalGuard, /number_not_in_source/);
  assert.match(treeText(element('final-report-meta')), /Live 실행/);
});

test('Guard keeps Python failure, E pass, blocking issues, and missing E execution distinct', async () => {
  const run = {
    run_id: 'guard-independent-verdicts', status: 'guard_failed', request: {mode: 'mock', targets: []},
    organization: {departments: {}}, agent_states: {}, guard_history: [{
      stage: 'collection', attempt: 2, passed: false, mode: 'mock',
      python: {passed: false, issues: [{code: 'PY-NUMBER', severity: 'blocking', detail: '수치가 원문과 다릅니다.'}]},
      llm: {enabled: true, executed: true, passed: true, review: {speech: '텍스트 검토 의견', issues: [{code: 'E-NUMBER', severity: 'warning', detail: '수치 확인 권고'}]}},
    }, {
      stage: 'plan', attempt: 1, passed: null, mode: 'mock',
      python: {passed: null, issues: []}, llm: {enabled: true, executed: false},
    }],
    verification: {issues: [{code: 'PY-NUMBER', severity: 'blocking', detail: '수치가 원문과 다릅니다.'}]},
  };
  const {element, detailTabs} = loadOfficeApp({run, events: [], search: '?run_id=guard-independent-verdicts'});
  await new Promise(resolve => setImmediate(resolve));
  element('view-run-details').listeners.click();
  detailTabs.find(tab => tab.dataset.detailTab === 'verification').listeners.click();
  const guardText = treeText(element('verification-records'));
  assert.match(guardText, /실패/);
  assert.match(guardText, /통과 · 잔여 경고 있음/);
  assert.match(guardText, /차단 이슈/);
  assert.match(guardText, /수치가 원문과 다릅니다/);
  assert.match(guardText, /미실행/);
  assert.match(guardText, /Mock/);
});

test('Guard summary opens the verification tab and missing checks stay an explicit empty state', async () => {
  const run = {run_id: 'guard-empty', status: 'completed', request: {mode: 'mock', targets: []}, organization: {departments: {}}, agent_states: {}};
  const {element, detailTabs, detailSections} = loadOfficeApp({run, events: [], search: '?run_id=guard-empty'});
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(element('activity-guard-summary').attributes.role, 'button');
  element('activity-guard-summary').listeners.click();
  assert.equal(element('run-detail-view').hidden, false);
  assert.equal(detailTabs.find(tab => tab.dataset.detailTab === 'verification').attributes['aria-selected'], 'true');
  assert.equal(detailSections.find(section => section.dataset.detailSection === 'verification').hidden, false);
  const guardText = treeText(element('verification-records'));
  assert.match(guardText, /검증 기록 없음/);
  assert.doesNotMatch(guardText, /통과 항목.*0/);
});

test('Guard details follow the replay event position and restore live saved checks', async () => {
  const run = {
    run_id: 'guard-replay', status: 'completed', request: {mode: 'mock', targets: []}, organization: {departments: {}}, agent_states: {},
    guard_history: [{stage: 'report', attempt: 2, passed: true, python: {passed: true, issues: []}, llm: {executed: true, passed: true, reviewer: 'E', review: {speech: '최종 검토 통과'}}}],
  };
  const events = [
    {seq: 1, kind: 'guard_checked', stage: 'report', attempt: 1, passed: false, python: {passed: false, issues: [{code: 'P1', detail: '첫 검증 실패'}]}, llm: {executed: false}},
    {seq: 2, kind: 'guard_checked', stage: 'report', attempt: 2, passed: true, python: {passed: true, issues: []}, llm: {executed: true, passed: true, reviewer: 'E', review: {speech: '최종 검토 통과'}}},
  ];
  const {element} = loadOfficeApp({run, events, search: '?run_id=guard-replay'});
  await new Promise(resolve => setImmediate(resolve));
  element('playback-first').listeners.click();
  let guardText = treeText(element('verification-records'));
  assert.match(guardText, /첫 검증 실패/);
  assert.doesNotMatch(guardText, /최종 검토 통과/);
  element('playback-live').listeners.click();
  guardText = treeText(element('verification-records'));
  assert.match(guardText, /최종 검토 통과/);
});

test('final approval uses the stored draft and actual final decision contract with issue acknowledgement', async () => {
  const run = {
    run_id: 'final-run', status: 'awaiting_final_approval', revision: 2,
    request: {mode: 'mock', targets: [{company: '기업', fiscal_year: 2025}]},
    organization: {departments: {}}, agent_states: {}, verification: {issues: [{code: 'WARN', severity: 'warning', detail: '확인 필요'}]},
  };
  const {element, calls, getRun} = loadOfficeApp({run, events: [{seq: 1, kind: 'guard_checked', passed: true}], search: '?run_id=final-run'});
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(element('review-final-button').hidden, false);
  element('review-final-button').listeners.click();
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(calls.some(call => call.url.endsWith('/report?final=false')), true);
  assert.equal(treeText(element('final-report-content')).trim(), 'Stored report draft');
  assert.equal(element('final-review-state').textContent, '검증 이슈 확인 및 인지가 필요합니다.');
  assert.equal(element('approve-final').disabled, true);
  element('final-acknowledge').checked = true;
  element('final-acknowledge').listeners.change();
  assert.equal(element('approve-final').disabled, false);
  element('approve-final').listeners.click();
  element('approve-final').listeners.click();
  await new Promise(resolve => setImmediate(resolve));
  const approval = calls.find(call => call.options.method === 'POST' && call.url.endsWith('/decisions/final'));
  assert.ok(approval);
  assert.equal(calls.filter(call => call.options.method === 'POST' && call.url.endsWith('/decisions/final')).length, 1);
  const payload = JSON.parse(approval.options.body);
  assert.deepEqual({...payload, decision_id: 'stable-id-omitted'}, {
    decision_id: 'stable-id-omitted', actor: 'A', approve: true, comment: '', acknowledge_partial: true,
  });
  assert.equal(typeof payload.decision_id, 'string');
  assert.equal(getRun().status, 'completed');
  assert.equal(calls.some(call => call.url.endsWith('/report?final=true')), true);
  assert.match(treeText(element('final-report-approval')), /최종 승인 완료/);
  assert.equal(element('final-review-state').textContent, '완료 상태 · 최종 보고서');
});

test('final Markdown renders safe document blocks, source anchors, outline, and linked Guard summary', async () => {
  const target = {company: '한빛전자', corp_code: '00123456', fiscal_year: 2025, scope: 'consolidated', rcept_no: '20260312000711'};
  const targetKey = [target.corp_code, target.fiscal_year, target.scope, target.rcept_no].join('_');
  const run = {
    run_id: 'markdown-report', status: 'awaiting_final_approval', request: {mode: 'mock', targets: [target]},
    organization: {departments: {}}, agent_states: {}, guard_history: [{stage: 'report', passed: true, python: {passed: true, issues: []}, llm: {executed: true, passed: true}}],
    verification: {issues: [{code: 'WARN', severity: 'warning', detail: '설명 보완 필요'}]}, guard_retries: {'r1:report': 1},
    evidences: {[targetKey]: [{evidence_id: 'S1', source_file: '사업보고서.pdf', pdf_page: 32, text: '영업이익 관련 주석 원문'}]},
  };
  const reportText = [
    '# 한빛전자 재무 분석', '', '2025년 연결 기준 **영업이익**은 `120억원`입니다.', '',
    '## 핵심 지표', '', '| 항목 | 금액 |', '| --- | ---: |', '| 매출 | 1,000억원 |', '',
    '1. 전년 대비 변동 원인', '2. 현금흐름', '', '- 위험 요인', '- 개선 사항', '',
    '> 원문 주석 기준으로 확인했습니다.', '', '### 근거', '', `- [${targetKey}.S1] 사업보고서.pdf / PDF 32쪽`, '',
    '```html', '<script>alert(1)</script>', '```'
  ].join('\n');
  const {element, calls, detailTabs} = loadOfficeApp({run, reportText, events: [{seq: 4, kind: 'approval_requested', stage: 'final'}], search: '?run_id=markdown-report'});
  const meta = element('final-report-meta');
  const replaceMeta = meta.replaceChildren.bind(meta);
  meta.replaceChildren = (...children) => {
    replaceMeta(...children);
    Object.defineProperty(meta.children, 'find', {value: undefined, configurable: true});
  };
  await new Promise(resolve => setImmediate(resolve));
  await element('review-final-button').listeners.click();
  assert.ok(calls.some(call => call.url.endsWith('/report?final=false')));
  const doc = element('final-report-content');
  assert.equal(doc.children[0].tagName, 'H1');
  assert.equal(collectNodes(doc, node => node.tagName === 'TABLE').length, 1);
  assert.equal(collectNodes(doc, node => node.tagName === 'OL').length, 1);
  assert.equal(collectNodes(doc, node => node.tagName === 'UL').length, 2);
  assert.equal(collectNodes(doc, node => node.tagName === 'BLOCKQUOTE').length, 1);
  assert.equal(collectNodes(doc, node => node.tagName === 'PRE').length, 1);
  assert.equal(collectNodes(doc, node => node.tagName === 'SCRIPT').length, 0);
  assert.match(treeText(doc), /<script>alert\(1\)<\/script>/);
  assert.match(treeText(element('final-report-meta')), /한빛전자.*2025년.*연결.*실행 ID/);
  assert.match(treeText(element('final-report-guard')), /통과.*설명 보완 필요.*보완 횟수/);
  assert.match(treeText(element('final-report-sources')), /사업보고서\.pdf.*PDF 32쪽/);
  assert.equal(collectNodes(element('final-report-toc'), node => node.className === 'report-toc-button').length, 3);
  assert.equal(collectNodes(doc, node => node.className === 'report-evidence-link').length, 1);
  element('final-report-guard-link').listeners.click();
  assert.equal(detailTabs.find(tab => tab.dataset.detailTab === 'verification').attributes['aria-selected'], 'true');
});

test('final report rejection requires a reason and uses the supported final decision contract', async () => {
  const run = {
    run_id: 'reject-final-run', status: 'awaiting_final_approval', revision: 3,
    request: {mode: 'mock', targets: [{company: '기업', fiscal_year: 2025}]}, organization: {departments: {}}, agent_states: {},
  };
  const {element, calls, getRun} = loadOfficeApp({run, reportText: '# 검토할 초안', search: '?run_id=reject-final-run'});
  await new Promise(resolve => setImmediate(resolve));
  element('review-final-button').listeners.click();
  await new Promise(resolve => setImmediate(resolve));
  element('reject-final').listeners.click();
  assert.equal(element('final-reject-wrap').hidden, false);
  element('submit-final-reject').listeners.click();
  assert.equal(calls.some(call => call.options.method === 'POST' && call.url.endsWith('/decisions/final')), false);
  element('final-reject-comment').value = '영업이익 산식의 원문 근거를 보완해 주세요.';
  element('submit-final-reject').listeners.click();
  await new Promise(resolve => setImmediate(resolve));
  const rejection = calls.find(call => call.options.method === 'POST' && call.url.endsWith('/decisions/final'));
  assert.ok(rejection);
  assert.deepEqual(JSON.parse(rejection.options.body), {
    decision_id: JSON.parse(rejection.options.body).decision_id,
    actor: 'A', approve: false, comment: '영업이익 산식의 원문 근거를 보완해 주세요.', acknowledge_partial: false,
  });
  // 보완 요청이 저장(needs_revision)된 뒤 새 초안 작성을 위해 /advance를 정확히 한 번 부른다.
  assert.equal(calls.filter(call => call.url.endsWith('/advance')).length, 1);
  assert.ok(calls.findIndex(call => call.url.endsWith('/advance')) > calls.indexOf(rejection));
  assert.equal(getRun().status, 'writing');
  assert.equal(element('approve-final').hidden, true);
  assert.match(element('final-review-state').textContent, /보고서 작성 중/, 'the state follows the restarted draft');
  assert.match(element('final-feedback').textContent, /보완 요청이 저장/);
});

test('missing draft and unsupported PDF output are reported without creating a fake document', async () => {
  const run = {run_id: 'missing-report', status: 'awaiting_final_approval', request: {mode: 'mock', targets: []}, organization: {departments: {}}, agent_states: {}};
  const {element, calls} = loadOfficeApp({run, reportFailure: true, search: '?run_id=missing-report'});
  await new Promise(resolve => setImmediate(resolve));
  element('review-final-button').listeners.click();
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(element('final-review-state').textContent, '보고서 조회 실패');
  assert.equal(element('approve-final').disabled, true);
  assert.equal(collectNodes(element('final-report-section'), node => node.id === 'download-report-pdf').length, 0);
  assert.ok(calls.some(call => call.url.endsWith('/report?final=false')));
});

test('blocking verification issues prevent a final decision request and failed approval remains pending', async () => {
  const blockedRun = {
    run_id: 'blocked-final-run', status: 'awaiting_final_approval', request: {targets: []}, organization: {departments: {}},
    verification: {issues: [{code: 'BLOCK', severity: 'blocking', detail: '차단 이슈'}]},
  };
  const blocked = loadOfficeApp({run: blockedRun, events: [], search: '?run_id=blocked-final-run'});
  await new Promise(resolve => setImmediate(resolve));
  blocked.element('review-final-button').listeners.click();
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(blocked.element('approve-final').disabled, true);
  blocked.element('approve-final').listeners.click();
  assert.equal(blocked.calls.some(call => call.options.method === 'POST' && call.url.endsWith('/decisions/final')), false);

  const failedRun = {...blockedRun, run_id: 'failed-final-run', verification: {issues: []}};
  const failed = loadOfficeApp({run: failedRun, events: [], finalDecisionFailure: true, search: '?run_id=failed-final-run'});
  await new Promise(resolve => setImmediate(resolve));
  failed.element('review-final-button').listeners.click();
  await new Promise(resolve => setImmediate(resolve));
  failed.element('approve-final').listeners.click();
  await new Promise(resolve => setImmediate(resolve));
  assert.match(failed.element('final-feedback').textContent, /final decision failed/);
  assert.equal(failed.getRun().status, 'awaiting_final_approval');
});

test('switching between completed runs replaces the report and returning restores the matching report', async () => {
  const runA = qaRun('completed-A', 'completed');
  const runB = qaRun('completed-B', 'completed');
  const runs = [runA, runB];
  const reports = {[runA.run_id]: {final: '# final-report-A'}, [runB.run_id]: {final: '# final-report-B'}};
  const {element} = loadOfficeApp({runs, reports, fetch: qaFetch({runs, events: {}, reports})});
  await settleUi();
  await element('history-list').children[0].listeners.click();
  await settleUi();
  await element('view-final-report').listeners.click();
  assert.match(treeText(element('final-report-content')), /final-report-A/);
  assert.match(treeText(element('final-report-meta')), /completed-A/);

  await element('history-list').children[1].listeners.click();
  await settleUi();
  assert.match(treeText(element('final-report-content')), /final-report-B/);
  assert.doesNotMatch(treeText(element('final-report-content')), /final-report-A/);
  assert.match(treeText(element('final-report-meta')), /completed-B/);

  await element('history-list').children[0].listeners.click();
  await settleUi();
  assert.match(treeText(element('final-report-content')), /final-report-A/);
  assert.doesNotMatch(treeText(element('final-report-content')), /final-report-B/);
  assert.match(treeText(element('final-report-meta')), /completed-A/);
});

test('an open report panel follows the new run status and loads its draft instead of the previous final report', async () => {
  const completed = qaRun('completed-run', 'completed');
  const awaiting = qaRun('awaiting-run', 'awaiting_final_approval');
  const runs = [completed, awaiting];
  const reports = {[completed.run_id]: {final: '# completed-final'}, [awaiting.run_id]: {draft: '# awaiting-draft'}};
  const {element, calls} = loadOfficeApp({runs, reports, fetch: qaFetch({runs, events: {}, reports})});
  await settleUi();
  await element('history-list').children[0].listeners.click();
  await settleUi();
  await element('view-final-report').listeners.click();
  assert.match(treeText(element('final-report-content')), /completed-final/);

  await element('history-list').children[1].listeners.click();
  await settleUi();
  assert.match(treeText(element('final-report-content')), /awaiting-draft/);
  assert.doesNotMatch(treeText(element('final-report-content')), /completed-final/);
  assert.ok(calls.some(call => call.url.endsWith('/report?final=false')));
  assert.equal(element('approve-final').hidden, false);
  assert.equal(element('approve-final').disabled, false);
});

test('switching from a report to a run without a report clears it and closes the report panel', async () => {
  const completed = qaRun('completed-with-report', 'completed');
  const noReport = qaRun('failed-without-report', 'failed');
  const runs = [completed, noReport];
  const reports = {[completed.run_id]: {final: '# private-report-A'}};
  const {element} = loadOfficeApp({runs, reports, fetch: qaFetch({runs, events: {}, reports})});
  await settleUi();
  await element('history-list').children[0].listeners.click();
  await settleUi();
  await element('view-final-report').listeners.click();
  assert.match(treeText(element('final-report-content')), /private-report-A/);

  await element('history-list').children[1].listeners.click();
  await settleUi();
  assert.equal(element('run-detail-view').hidden, true);
  assert.doesNotMatch(treeText(element('final-report-content')), /private-report-A/);
  assert.match(treeText(element('final-report-content')), /새 실행의 보고서를 확인/);
});

test('a late report response from the previous run cannot replace current report text or metadata', async () => {
  const runA = qaRun('late-report-A', 'completed');
  const runB = qaRun('current-report-B', 'completed');
  const runs = [runA, runB];
  const pendingA = deferred();
  const reports = {[runB.run_id]: {final: '# report-B'}};
  const reportHandlers = {[runA.run_id]: () => pendingA.promise};
  const {element} = loadOfficeApp({runs, fetch: qaFetch({runs, events: {}, reports, reportHandlers})});
  await settleUi();
  await element('history-list').children[0].listeners.click();
  await settleUi();
  const oldReportRequest = element('view-final-report').listeners.click();
  await settleUi();

  await element('history-list').children[1].listeners.click();
  await settleUi();
  assert.match(treeText(element('final-report-content')), /report-B/);
  pendingA.resolve(textResponse('# late-report-A'));
  await oldReportRequest;
  await settleUi();
  assert.match(treeText(element('final-report-content')), /report-B/);
  assert.doesNotMatch(treeText(element('final-report-content')), /late-report-A/);
  assert.match(treeText(element('final-report-meta')), /current-report-B/);
});

test('late run-detail and event responses from another run are ignored', async () => {
  const runA = qaRun('late-detail-A', 'completed');
  const runB = qaRun('detail-B', 'completed');
  const runs = [runA, runB];
  const pendingA = deferred();
  const pendingEventsA = deferred();
  const {element} = loadOfficeApp({runs, fetch: qaFetch({runs, events: {[runB.run_id]: [{seq: 1, kind: 'agent_message', message: {speech: 'only-B-event'}}]}, reports: {},
    detailHandlers: {[runA.run_id]: () => pendingA.promise}, eventHandlers: {[runA.run_id]: () => pendingEventsA.promise}})});
  await settleUi();
  const oldLoad = element('history-list').children[0].listeners.click();
  await settleUi();
  await element('history-list').children[1].listeners.click();
  await settleUi();
  pendingA.resolve(jsonResponse(runA));
  pendingEventsA.resolve(jsonResponse([{seq: 9, kind: 'agent_message', message: {speech: 'stale-A-event'}}]));
  await oldLoad;
  await settleUi();
  assert.equal(element('run-id').textContent.includes(runB.run_id), true);
  assert.match(element('run-company').textContent, new RegExp(runB.request.targets[0].company));
  assert.match(treeText(element('event-list')), /only-B-event/);
  assert.doesNotMatch(treeText(element('event-list')), /stale-A-event/);
});

test('a late failure from the previous run cannot change current error state or schedule another retry', async () => {
  const runA = qaRun('late-error-A', 'completed');
  const runB = qaRun('error-B', 'completed');
  const runs = [runA, runB];
  const pendingA = deferred();
  const {element, timers} = loadOfficeApp({runs, fetch: qaFetch({runs, events: {}, reports: {}, detailHandlers: {[runA.run_id]: () => pendingA.promise}})});
  await settleUi();
  const oldLoad = element('history-list').children[0].listeners.click();
  await settleUi();
  await element('history-list').children[1].listeners.click();
  await settleUi();
  const retriesBefore = timers.filter(timer => timer.delay === 5000 && !timer.cleared).length;
  pendingA.reject(new Error('stale run A failure'));
  await oldLoad;
  assert.equal(element('run-error').hidden, true);
  assert.doesNotMatch(element('run-error').textContent, /stale run A/);
  assert.equal(timers.filter(timer => timer.delay === 5000 && !timer.cleared).length, retriesBefore);
});

test('fast run switches discard earlier polls and do not append old run events', async () => {
  const runA = qaRun('rapid-A', 'researching');
  const runB = qaRun('rapid-B', 'researching');
  const runC = qaRun('rapid-C', 'completed');
  runA.updated_at = '2026-01-01T00:00:00Z';
  runB.updated_at = '2026-01-02T00:00:00Z';
  runC.updated_at = '2026-01-03T00:00:00Z';
  const runs = [runA, runB, runC];
  const lateA = deferred();
  const lateB = deferred();
  let aLoads = 0;
  let bLoads = 0;
  const detailHandlers = {
    [runA.run_id]: () => ++aLoads === 1 ? jsonResponse(runA) : lateA.promise,
    [runB.run_id]: () => ++bLoads === 1 ? lateB.promise : jsonResponse(runB),
  };
  const eventHandlers = {[runA.run_id]: () => jsonResponse([{seq: 1, kind: 'agent_message', speech: 'A-event'}])};
  const reports = {[runC.run_id]: {final: '# report-C'}};
  const {element, timers} = loadOfficeApp({runs, fetch: qaFetch({runs, events: {[runB.run_id]: [{seq: 1, kind: 'agent_message', speech: 'B-event'}]}, reports, detailHandlers, eventHandlers})});
  await settleUi();
  await element('history-list').children[0].listeners.click();
  const pollA = timers.find(timer => timer.delay === 2500 && !timer.cleared);
  assert.ok(pollA);
  pollA.cleared = true;
  const pollPromise = pollA.fn();
  await settleUi();

  const loadB = element('history-list').children[1].listeners.click();
  await settleUi();
  await element('history-list').children[2].listeners.click();
  await settleUi();
  lateB.resolve(jsonResponse(runB));
  lateA.resolve(jsonResponse(runA));
  await Promise.all([loadB, pollPromise]);
  await settleUi();
  assert.equal(element('run-id').textContent.includes(runC.run_id), true);
  assert.doesNotMatch(treeText(element('event-list')), /A-event|B-event/);
  assert.equal(timers.filter(timer => timer.delay === 2500 && !timer.cleared).length, 0);
});

test('ordinary polling preserves selected agent and log filter for the same run', async () => {
  const run = qaRun('stable-poll-run', 'researching', {organization: {departments: {
    research: {leader: 'C', members: ['D'], name: '조사'},
  }}});
  let detailCalls = 0;
  let eventCalls = 0;
  const nextEvents = deferred();
  const {element, timers, eventFilters} = loadOfficeApp({runs: [run], search: '?run_id=stable-poll-run', fetch: qaFetch({runs: [run], events: {}, reports: {},
    detailHandlers: {[run.run_id]: () => { detailCalls += 1; return jsonResponse(run); }},
    eventHandlers: {[run.run_id]: () => { eventCalls += 1; return eventCalls === 1 ? jsonResponse([{seq: 1, kind: 'agent_message', agent_id: 'C', speech: 'initial'}]) : nextEvents.promise; }},
  })});
  await settleUi();
  const node = collectNodes(element('agent-canvas'), item => item.dataset.agentId === 'C')[0];
  assert.ok(node);
  node.listeners.click();
  eventFilters.find(filter => filter.dataset.eventFilter === 'report').listeners.click();
  const poll = timers.find(timer => timer.delay === 2500 && !timer.cleared);
  assert.ok(poll);
  poll.cleared = true;
  const refresh = poll.fn();
  await settleUi();
  nextEvents.resolve(jsonResponse([{seq: 2, kind: 'agent_message', agent_id: 'C', speech: 'next'}]));
  await refresh;
  assert.equal(eventFilters.find(filter => filter.dataset.eventFilter === 'report').attributes['aria-pressed'], 'true');
  assert.equal(collectNodes(element('agent-canvas'), item => item.dataset.agentId === 'C' && /is-selected/.test(item.className)).length, 1);
  assert.match(element('activity-log-scope').textContent, /C/);
});

test('final approval stays disabled until the current run draft is rendered and cannot target the prior report', async () => {
  const runA = qaRun('approval-report-A', 'awaiting_final_approval');
  const runB = qaRun('approval-report-B', 'awaiting_final_approval');
  const runs = [runA, runB];
  const pendingB = deferred();
  const reports = {[runA.run_id]: {draft: '# draft-A'}};
  const {element, calls} = loadOfficeApp({runs, fetch: qaFetch({runs, events: {}, reports, reportHandlers: {[runB.run_id]: () => pendingB.promise}})});
  await settleUi();
  await element('history-list').children[0].listeners.click();
  await settleUi();
  await element('review-final-button').listeners.click();
  assert.match(treeText(element('final-report-content')), /draft-A/);
  assert.equal(element('approve-final').disabled, false);

  await element('history-list').children[1].listeners.click();
  await settleUi();
  assert.match(treeText(element('final-report-meta')), /approval-report-B/);
  assert.equal(element('approve-final').disabled, true);
  await element('approve-final').listeners.click();
  assert.equal(calls.some(call => call.options.method === 'POST' && call.url.endsWith('/decisions/final')), false);

  pendingB.resolve(textResponse('# draft-B'));
  await settleUi();
  assert.match(treeText(element('final-report-content')), /draft-B/);
  assert.doesNotMatch(treeText(element('final-report-content')), /draft-A/);
  assert.equal(element('approve-final').disabled, false);
});


test('execution recovery is included after the failed task in the error and recovery tab', async () => {
  const run = {
    run_id: 'recovery-detail-run', status: 'interrupted', request: {mode: 'mock', targets: []},
    organization: {departments: {writing: {leader: 'F', members: [], name: 'writing'}}}, agent_states: {F: {status: 'failed'}},
  };
  const events = [
    {seq: 675, created_at: '2026-12-10T14:46:31.394927Z', kind: 'agent_task_failed', agent_id: 'F', task_id: 'writing:F:2', error_type: 'CancelledError'},
    {seq: 676, created_at: '2026-12-10T14:47:32.653938Z', kind: 'execution_recovered', task: {task_id: 'writing:F:2', department: 'writing', actor: 'F', work: 'writing_report'}},
  ];
  const {element, detailTabs} = loadOfficeApp({run, events, search: '?run_id=recovery-detail-run'});
  await new Promise(resolve => setImmediate(resolve));
  element('view-run-details').listeners.click();
  detailTabs.find(tab => tab.dataset.detailTab === 'errors').listeners.click();
  const text = treeText(element('error-records'));
  assert.ok(text.indexOf('#675') >= 0);
  assert.ok(text.indexOf('#676') > text.indexOf('#675'));
  assert.match(text, /CancelledError/);
  assert.ok(text.includes('\uC2E4\uD589 \uBCF5\uAD6C\u00B7\uC7AC\uAC1C'));
  assert.match(text, /writing_report/);
});

test('Guard rollback and exhausted events remain visible in the error and recovery tab', async () => {
  const run = {run_id: 'guard-recovery-detail', status: 'guard_failed', request: {mode: 'mock', targets: []}, organization: {departments: {}}, agent_states: {}};
  const events = [
    {seq: 20, created_at: '2026-12-10T14:00:00Z', kind: 'guard_rollback', stage: 'collection', attempt: 1, feedback: 'repair requested'},
    {seq: 21, created_at: '2026-12-10T14:01:00Z', kind: 'guard_exhausted', stage: 'collection', attempt: 2},
  ];
  const {element, detailTabs} = loadOfficeApp({run, events, search: '?run_id=guard-recovery-detail'});
  await new Promise(resolve => setImmediate(resolve));
  element('view-run-details').listeners.click();
  detailTabs.find(tab => tab.dataset.detailTab === 'errors').listeners.click();
  const text = treeText(element('error-records'));
  assert.ok(text.indexOf('#20') >= 0);
  assert.ok(text.indexOf('#21') > text.indexOf('#20'));
  assert.match(text, /guard_rollback/);
  assert.match(text, /guard_exhausted/);
});

test('normal execution shows no fabricated recovery record', async () => {
  const run = {run_id: 'no-recovery-detail', status: 'completed', request: {mode: 'mock', targets: []}, organization: {departments: {}}, agent_states: {}};
  const events = [{seq: 1, created_at: '2026-01-01T00:00:00Z', kind: 'task_completed', work: 'normal task'}];
  const {element, detailTabs} = loadOfficeApp({run, events, search: '?run_id=no-recovery-detail'});
  await new Promise(resolve => setImmediate(resolve));
  element('view-run-details').listeners.click();
  detailTabs.find(tab => tab.dataset.detailTab === 'errors').listeners.click();
  const text = treeText(element('error-records'));
  assert.equal(element('error-records').children.length, 2);
  assert.ok(!text.includes('\uC2E4\uD589 \uBCF5\uAD6C\u00B7\uC7AC\uAC1C'));
});

test('error and recovery events in the detail tab follow the replay cursor and latest position', async () => {
  const run = {run_id: 'recovery-replay-detail', status: 'interrupted', request: {mode: 'mock', targets: []}, organization: {departments: {}}, agent_states: {}};
  const events = [
    {seq: 675, kind: 'agent_task_failed', agent_id: 'F', error_type: 'CancelledError'},
    {seq: 676, kind: 'execution_recovered', task: {actor: 'F', department: 'writing', work: 'writing_report'}},
  ];
  const {element, detailTabs} = loadOfficeApp({run, events, search: '?run_id=recovery-replay-detail'});
  await new Promise(resolve => setImmediate(resolve));
  element('playback-first').listeners.click();
  element('view-run-details').listeners.click();
  detailTabs.find(tab => tab.dataset.detailTab === 'errors').listeners.click();
  let text = treeText(element('error-records'));
  assert.match(text, /#675/);
  assert.doesNotMatch(text, /#676/);
  element('playback-next').listeners.click();
  text = treeText(element('error-records'));
  assert.ok(text.indexOf('#676') > text.indexOf('#675'));
  element('playback-live').listeners.click();
  text = treeText(element('error-records'));
  assert.ok(text.indexOf('#676') > text.indexOf('#675'));
});

function memoryStorage(initial = {}) {
  const values = new Map(Object.entries(initial));
  return {values, getItem: key => (values.has(key) ? values.get(key) : null), setItem: (key, value) => values.set(key, String(value))};
}

test('sidebar collapse toggles the shell state, updates the button, and persists the choice', () => {
  const storage = memoryStorage();
  const {element} = loadOfficeApp({localStorage: storage});
  const shell = element('app-shell');
  const toggle = element('sidebar-toggle');
  assert.equal(shell.classes.has('is-sidebar-collapsed'), false);
  assert.equal(toggle.attributes['aria-expanded'], 'true');

  toggle.listeners.click();
  assert.equal(shell.classes.has('is-sidebar-collapsed'), true);
  assert.equal(toggle.attributes['aria-expanded'], 'false');
  assert.equal(toggle.attributes['aria-label'], '사이드바 펼치기');
  assert.equal(storage.values.get('jjaiya.sidebarCollapsed'), '1');

  element('sidebar-toggle').listeners.click();
  assert.equal(shell.classes.has('is-sidebar-collapsed'), false);
  assert.equal(storage.values.get('jjaiya.sidebarCollapsed'), '0');

  toggle.listeners.click();
  element('sidebar-history').listeners.click();
  assert.equal(shell.classes.has('is-sidebar-collapsed'), false, 'the collapsed history button expands the sidebar');
});

test('sidebar restores the saved state, auto-collapses below 1280px, and survives storage errors', () => {
  const saved = loadOfficeApp({localStorage: memoryStorage({'jjaiya.sidebarCollapsed': '1'})});
  assert.equal(saved.element('app-shell').classes.has('is-sidebar-collapsed'), true);

  const narrow = loadOfficeApp({localStorage: memoryStorage(), innerWidth: 1200});
  assert.equal(narrow.element('app-shell').classes.has('is-sidebar-collapsed'), true);

  const wideWithSavedOpen = loadOfficeApp({localStorage: memoryStorage({'jjaiya.sidebarCollapsed': '0'}), innerWidth: 1200});
  assert.equal(wideWithSavedOpen.element('app-shell').classes.has('is-sidebar-collapsed'), false, 'an explicit saved choice wins');

  const broken = {getItem() { throw new Error('blocked'); }, setItem() { throw new Error('blocked'); }};
  const blocked = loadOfficeApp({localStorage: broken});
  assert.equal(blocked.element('app-shell').classes.has('is-sidebar-collapsed'), false);
  assert.doesNotThrow(() => blocked.element('sidebar-toggle').listeners.click());
  assert.equal(blocked.element('app-shell').classes.has('is-sidebar-collapsed'), true);
});

test('Ctrl or Cmd + backslash toggles the sidebar and other keys are ignored', () => {
  const {element, documentListeners} = loadOfficeApp({localStorage: memoryStorage()});
  let prevented = 0;
  const key = (init) => documentListeners.keydown({preventDefault() { prevented += 1; }, ...init});
  key({key: '\\', ctrlKey: true});
  assert.equal(element('app-shell').classes.has('is-sidebar-collapsed'), true);
  key({key: '\\', metaKey: true});
  assert.equal(element('app-shell').classes.has('is-sidebar-collapsed'), false);
  key({key: '\\'});
  key({key: 'a', ctrlKey: true});
  assert.equal(element('app-shell').classes.has('is-sidebar-collapsed'), false);
  assert.equal(prevented, 2);
});

test('workspace toggle and close button switch the closed state', () => {
  const {element} = loadOfficeApp();
  const shell = element('app-shell');
  assert.equal(shell.classes.has('is-workspace-closed'), false);
  element('workspace-toggle').listeners.click();
  assert.equal(shell.classes.has('is-workspace-closed'), true);
  assert.equal(element('workspace-toggle').attributes['aria-pressed'], 'false');
  element('workspace-toggle').listeners.click();
  assert.equal(shell.classes.has('is-workspace-closed'), false);
  element('workspace-close').listeners.click();
  assert.equal(shell.classes.has('is-workspace-closed'), true);
});

test('on a mock-only server the settings and conditions keep live mode unavailable and runs stay mock', async () => {
  const storage = memoryStorage({'jjaiya.settings': JSON.stringify({scope: 'consolidated', runMode: 'live'})});
  const {element, scopes, calls} = loadOfficeApp({localStorage: storage});
  const settle = () => new Promise(resolve => setImmediate(resolve));
  element('settings-modal').hidden = true;
  element('settings').listeners.click();
  await settle();
  assert.equal(element('settings-modal').hidden, false);
  assert.ok(calls.some(call => call.url === '/api/office/health'), 'the server is asked whether live runs are allowed');
  assert.equal(element('settings-mode-live').disabled, true, 'live mode stays unavailable');
  assert.equal(element('settings-mode-mock').attributes['aria-pressed'], 'true');
  assert.match(element('settings-mode-help').textContent, /--allow-live/);
  element('settings-mode-live').listeners.click();
  assert.equal(element('settings-mode-mock').attributes['aria-pressed'], 'true', 'a disabled live choice cannot be picked');

  element('settings-scope-separate').listeners.click();
  element('settings-notify-email').checked = true;
  element('settings-save').listeners.click();
  assert.equal(element('settings-modal').hidden, true);
  const saved = JSON.parse(storage.values.get('jjaiya.settings'));
  assert.deepEqual(saved, {scope: 'separate', runMode: 'mock', notifyApproval: true, notifyEmail: true,
    agentModels: {B: 'deepseek', C: 'claude', D: 'claude', E: 'deepseek', F: 'claude'}}, 'what was shown (mock) is saved');
  assert.equal(scopes[1].attributes['aria-pressed'], 'true', 'the default scope applies to the empty new request');

  element('request-input').value = '서진시스템 재무 분석';
  await element('composer').listeners.submit({preventDefault() {}});
  await settle();
  assert.equal(element('run-mode-live').disabled, true);
  assert.equal(element('run-mode-mock').attributes['aria-pressed'], 'true');
  assert.match(element('run-mode-help').textContent, /모의 실행 전용/);
  assert.equal(element('start-analysis').textContent, '조건 확정하고 분석 시작');
  element('company').value = '서진시스템';
  element('corp-code').value = '00838005';
  element('fiscal-year').value = '2025';
  element('rcept-no').value = '20260323001543';
  await element('condition-form').listeners.submit({preventDefault() {}});
  const create = calls.find(call => call.options.method === 'POST' && call.url === '/api/office/runs');
  const payload = JSON.parse(create.options.body);
  assert.equal(payload.mode, 'mock');
  assert.equal(payload.targets[0].scope, 'separate');
});

test('on a server started with --allow-live the person can pick a real run per request', async () => {
  const storage = memoryStorage();
  const {element, calls} = loadOfficeApp({localStorage: storage, allowLive: true});
  const settle = () => new Promise(resolve => setImmediate(resolve));
  const fill = () => {
    element('company').value = '서진시스템';
    element('corp-code').value = '00838005';
    element('fiscal-year').value = '2025';
    element('rcept-no').value = '20260323001543';
  };
  const createdModes = () => calls.filter(call => call.options.method === 'POST' && call.url === '/api/office/runs').map(call => JSON.parse(call.options.body).mode);

  // 설정에서 실제 실행을 기본값으로 저장한다.
  element('settings-modal').hidden = true;
  element('settings').listeners.click();
  await settle();
  assert.equal(element('settings-mode-live').disabled, false);
  element('settings-mode-live').listeners.click();
  assert.equal(element('settings-mode-live').attributes['aria-pressed'], 'true');
  element('settings-save').listeners.click();
  assert.equal(JSON.parse(storage.values.get('jjaiya.settings')).runMode, 'live');

  // 새 요청의 조건 화면은 실제 실행이 골라진 채로 열리고, 비용 안내와 버튼 문구로 알린다.
  element('request-input').value = '서진시스템 실제 분석';
  await element('composer').listeners.submit({preventDefault() {}});
  await settle();
  assert.equal(element('run-mode-live').disabled, false);
  assert.equal(element('run-mode-live').attributes['aria-pressed'], 'true');
  assert.ok(element('run-mode-help').classes.has('is-warning'));
  assert.match(element('run-mode-help').textContent, /비용이 발생해요/);
  assert.equal(element('start-analysis').textContent, '조건 확정하고 실제 실행 시작');
  fill();
  const healthChecksBefore = calls.filter(call => call.url === '/api/office/health').length;
  await element('condition-form').listeners.submit({preventDefault() {}});
  assert.ok(calls.filter(call => call.url === '/api/office/health').length > healthChecksBefore, 'a live run re-checks the server right before it is created');
  assert.deepEqual(createdModes(), ['live']);

  // 이번 요청만 모의로 바꿀 수 있다.
  element('back-to-chat').listeners.click();
  element('request-input').value = '서진시스템 연습 분석';
  await element('composer').listeners.submit({preventDefault() {}});
  await settle();
  element('run-mode-mock').listeners.click();
  assert.equal(element('start-analysis').textContent, '조건 확정하고 분석 시작');
  assert.ok(!element('run-mode-help').classes.has('is-warning'));
  fill();
  await element('condition-form').listeners.submit({preventDefault() {}});
  assert.deepEqual(createdModes(), ['live', 'mock']);
});

const testModelOptions = ({claudeReady = true, deepseekReady = true} = {}) => [
  {key: 'gpt6', label: 'GPT', model: 'gpt-6-luna', key_ready: true, key_env: 'OPENAI_API_KEY'},
  {key: 'claude', label: 'Claude', model: 'claude-haiku-5-5', key_ready: claudeReady, key_env: 'ANTHROPIC_API_KEY'},
  {key: 'gemini', label: 'Gemini', model: 'gemini-3.5-flash-lite', key_ready: false, key_env: 'GEMINI_API_KEY'},
  {key: 'deepseek', label: 'DeepSeek', model: 'deepseek-flash', key_ready: deepseekReady, key_env: 'DEEPSEEK_API_KEY'}
];

async function openFilledConditions(element, request) {
  element('request-input').value = request;
  await element('composer').listeners.submit({preventDefault() {}});
  await new Promise(resolve => setImmediate(resolve));
  element('company').value = '서진시스템';
  element('corp-code').value = '00838005';
  element('fiscal-year').value = '2025';
  element('rcept-no').value = '20260323001543';
}

async function openSettingsModels(element) {
  element('settings-modal').hidden = true;
  element('settings').listeners.click();
  await new Promise(resolve => setImmediate(resolve));
  return element('agent-model-list').children;
}

test('settings lists the five leads with their first models and saves the choice used by real runs', async () => {
  const storage = memoryStorage({'jjaiya.settings': JSON.stringify({scope: 'consolidated', runMode: 'live'})});
  const {element, calls} = loadOfficeApp({localStorage: storage, allowLive: true, modelOptions: testModelOptions()});
  const rows = await openSettingsModels(element);
  assert.ok(calls.some(call => call.url === '/api/office/models'), 'the choices come from the server model config');
  assert.deepEqual(rows.map(row => row.children[0].textContent), ['계획 반장', '재무 조사 반장', '문서 조사 반장', '독립 검증 반장', '보고서 작성 반장']);
  const selects = rows.map(row => row.children[1]);
  assert.deepEqual(selects.map(select => select.value), ['deepseek', 'claude', 'claude', 'deepseek', 'claude'], 'first models: DeepSeek, Claude, Claude, DeepSeek, Claude');
  assert.deepEqual(selects[0].children.map(option => [option.value, option.textContent]), [
    ['gpt6', 'GPT · gpt-6-luna'], ['claude', 'Claude · claude-haiku-5-5'], ['gemini', 'Gemini · gemini-3.5-flash-lite (API 키 없음)'], ['deepseek', 'DeepSeek · deepseek-flash']]);

  selects[1].value = 'gpt6';
  selects[1].listeners.change();
  element('settings-save').listeners.click();
  assert.deepEqual(JSON.parse(storage.values.get('jjaiya.settings')).agentModels, {B: 'deepseek', C: 'gpt6', D: 'claude', E: 'deepseek', F: 'claude'});

  await openFilledConditions(element, '서진시스템 실제 분석');
  assert.match(element('run-mode-help').textContent, /반장별 모델은 설정에서 바꿔요/);
  await element('condition-form').listeners.submit({preventDefault() {}});
  const payload = JSON.parse(calls.find(call => call.options.method === 'POST' && call.url === '/api/office/runs').options.body);
  assert.equal(payload.mode, 'live');
  assert.deepEqual(payload.agent_models, {B: 'deepseek', C: 'gpt6', D: 'claude', E: 'deepseek', F: 'claude'});
});

test('cancelling settings discards a model change', async () => {
  const storage = memoryStorage();
  const {element} = loadOfficeApp({localStorage: storage, modelOptions: testModelOptions()});
  let selects = (await openSettingsModels(element)).map(row => row.children[1]);
  selects[0].value = 'gpt6';
  selects[0].listeners.change();
  element('settings-cancel').listeners.click();
  assert.equal(storage.values.has('jjaiya.settings'), false);
  selects = (await openSettingsModels(element)).map(row => row.children[1]);
  assert.equal(selects[0].value, 'deepseek');
});

test('a real run is not started with a lead model whose API key is missing on the server', async () => {
  const storage = memoryStorage({'jjaiya.settings': JSON.stringify({scope: 'consolidated', runMode: 'live'})});
  const {element, calls} = loadOfficeApp({localStorage: storage, allowLive: true, modelOptions: testModelOptions({deepseekReady: false})});
  const selects = (await openSettingsModels(element)).map(row => row.children[1]);
  assert.ok(selects[0].classes.has('is-missing-key') && selects[3].classes.has('is-missing-key'));
  assert.ok(element('agent-model-help').classes.has('is-warning'));
  assert.match(element('agent-model-help').textContent, /계획 반장, 독립 검증 반장의 DeepSeek 모델은 서버에 API 키가 없어요\. \.env에 DEEPSEEK_API_KEY/);
  element('settings-cancel').listeners.click();

  await openFilledConditions(element, '서진시스템 실제 분석');
  await element('condition-form').listeners.submit({preventDefault() {}});
  assert.equal(calls.filter(call => call.options.method === 'POST' && call.url === '/api/office/runs').length, 0);
  assert.match(element('condition-feedback').textContent, /DEEPSEEK_API_KEY를 넣고 서버를 다시 켜거나, 설정에서 모델을 바꿔 주세요/);

  // 설정에서 GPT로 바꾸면 시작할 수 있다.
  const again = (await openSettingsModels(element)).map(row => row.children[1]);
  for (const index of [0, 3]) { again[index].value = 'gpt6'; again[index].listeners.change(); }
  assert.ok(!element('agent-model-help').classes.has('is-warning'));
  element('settings-save').listeners.click();
  await element('condition-form').listeners.submit({preventDefault() {}});
  const create = calls.filter(call => call.options.method === 'POST' && call.url === '/api/office/runs');
  assert.equal(create.length, 1);
  assert.deepEqual(JSON.parse(create[0].options.body).agent_models, {B: 'gpt6', C: 'claude', D: 'claude', E: 'gpt6', F: 'claude'});
});

test('a mock run does not send lead models', async () => {
  const {element, calls} = loadOfficeApp({localStorage: memoryStorage(), modelOptions: testModelOptions()});
  await openFilledConditions(element, '서진시스템 연습 분석');
  await element('condition-form').listeners.submit({preventDefault() {}});
  const payload = JSON.parse(calls.find(call => call.options.method === 'POST' && call.url === '/api/office/runs').options.body);
  assert.equal(payload.mode, 'mock');
  assert.equal('agent_models' in payload, false);
});

test('without a model list from the server the four usual providers are offered in settings', async () => {
  const {element} = loadOfficeApp({localStorage: memoryStorage()});
  const rows = await openSettingsModels(element);
  assert.deepEqual(rows[0].children[1].children.map(option => option.value), ['gpt6', 'claude', 'gemini', 'deepseek']);
  assert.deepEqual(rows.map(row => row.children[1].value), ['deepseek', 'claude', 'claude', 'deepseek', 'claude']);
});

test('a live choice is not sent when the server turned live runs off after the screen opened', async () => {
  let allowLive = true;
  const storage = memoryStorage({'jjaiya.settings': JSON.stringify({scope: 'consolidated', runMode: 'live'})});
  const {element, calls} = loadOfficeApp({localStorage: storage, allowLive: () => allowLive});
  const settle = () => new Promise(resolve => setImmediate(resolve));
  element('request-input').value = '서진시스템 실제 분석';
  await element('composer').listeners.submit({preventDefault() {}});
  await settle();
  assert.equal(element('run-mode-live').attributes['aria-pressed'], 'true');
  element('company').value = '서진시스템';
  element('corp-code').value = '00838005';
  element('fiscal-year').value = '2025';
  element('rcept-no').value = '20260323001543';

  allowLive = false;
  await element('condition-form').listeners.submit({preventDefault() {}});
  assert.equal(calls.filter(call => call.options.method === 'POST' && call.url === '/api/office/runs').length, 0, 'no run is created with a mode the person did not see');
  assert.match(element('condition-feedback').textContent, /모의 실행으로 바꿨어요/);
  assert.equal(element('run-mode-mock').attributes['aria-pressed'], 'true');
  assert.equal(element('run-mode-live').disabled, true);
  assert.equal(element('start-analysis').textContent, '조건 확정하고 분석 시작');

  await element('condition-form').listeners.submit({preventDefault() {}});
  const create = calls.filter(call => call.options.method === 'POST' && call.url === '/api/office/runs');
  assert.equal(create.length, 1);
  assert.equal(JSON.parse(create[0].options.body).mode, 'mock');
});

test('a live default is not sent before the screen has shown it as a real run', async () => {
  // 서버 확인이 끝나기 전에는 모의 실행으로 보인다. 그 사이에 누르면 실제 실행으로 만들지 않고 바뀐 화면을 먼저 보여 준다.
  let answerHealth;
  const storage = memoryStorage({'jjaiya.settings': JSON.stringify({scope: 'consolidated', runMode: 'live'})});
  const {element, calls} = loadOfficeApp({localStorage: storage, fetch: (url, options) => {
    if (url === '/api/office/health') return new Promise(resolve => { answerHealth = () => resolve({ok: true, status: 200, json: async () => ({allow_live: true})}); });
    return {ok: true, status: 200, json: async () => (url === '/api/office/runs' && options.method === 'POST' ? {run_id: 'x'} : [])};
  }});
  const settle = () => new Promise(resolve => setImmediate(resolve));
  element('request-input').value = '서진시스템 실제 분석';
  await element('composer').listeners.submit({preventDefault() {}});
  assert.equal(element('run-mode-mock').attributes['aria-pressed'], 'true', 'live is not shown before the server answers');
  element('company').value = '서진시스템';
  element('corp-code').value = '00838005';
  element('fiscal-year').value = '2025';
  element('rcept-no').value = '20260323001543';
  const pending = element('condition-form').listeners.submit({preventDefault() {}});
  await settle();
  answerHealth();
  await pending;
  await settle();
  assert.equal(calls.filter(call => call.options.method === 'POST' && call.url === '/api/office/runs').length, 0);
  assert.equal(element('run-mode-live').attributes['aria-pressed'], 'true');
  assert.match(element('condition-feedback').textContent, /실제 실행을 골랐어요/);
});

test('settings cancel and Escape discard the draft', () => {
  const storage = memoryStorage();
  const {element, documentListeners} = loadOfficeApp({localStorage: storage});
  element('settings').listeners.click();
  element('settings-scope-separate').listeners.click();
  element('settings-cancel').listeners.click();
  assert.equal(element('settings-modal').hidden, true);
  assert.equal(storage.values.has('jjaiya.settings'), false);

  element('settings').listeners.click();
  element('settings-scope-separate').listeners.click();
  documentListeners.keydown({key: 'Escape', preventDefault() {}});
  assert.equal(element('settings-modal').hidden, true);
  element('settings').listeners.click();
  assert.equal(element('settings-scope-consolidated').attributes['aria-pressed'], 'true');
});

test('start screen uses the single voice-name constant and marks empty requests and invalid fields', async () => {
  const {element} = loadOfficeApp();
  assert.match(element('welcome-intro').children.join(''), /JJAIYA가 계획을 세우고/);
  assert.doesNotMatch(element('welcome-intro').children.join(''), /AI 리더/);

  await element('composer').listeners.submit({preventDefault() {}});
  assert.match(element('feedback').textContent, /분석할 내용을 먼저 입력해 주세요/);
  assert.equal(element('composer').classes.has('is-error'), true);
  assert.equal(element('feedback').classes.has('is-error'), true);

  element('request-input').value = '분석 요청';
  element('request-input').listeners.input();
  assert.equal(element('composer').classes.has('is-error'), false);
  await element('composer').listeners.submit({preventDefault() {}});

  element('company').value = '서진시스템';
  element('corp-code').value = '00838005';
  element('fiscal-year').value = '2025';
  element('rcept-no').value = '2026032300154';
  await element('condition-form').listeners.submit({preventDefault() {}});
  assert.match(element('condition-feedback').textContent, /rcept_no.*14자리.*지금은 13자리/);
  assert.equal(element('rcept-no').attributes['aria-invalid'], 'true');
  assert.equal(element('rcept-no-help').textContent, '접수번호 14자리를 입력해 주세요');
  element('rcept-no').listeners.input();
  assert.equal(element('rcept-no').attributes['aria-invalid'], 'false');
});

test('history list shows the first-use and load-failure notices', async () => {
  const empty = loadOfficeApp({runs: []});
  await new Promise(resolve => setImmediate(resolve));
  const notice = empty.element('history-list').children[0];
  assert.equal(notice.children[0].textContent, '아직 채팅 기록이 없어요');
  assert.equal(notice.children[1].textContent, '첫 요청을 보내면 여기에 쌓여요');

  const failed = loadOfficeApp({fetch: async url => url === '/api/office/runs' ? {ok: false, status: 500, json: async () => ({})} : {ok: true, status: 200, json: async () => []}});
  await new Promise(resolve => setImmediate(resolve));
  const error = failed.element('history-list').children[0];
  assert.equal(error.className, 'history-empty is-error');
  assert.equal(error.children[0].textContent, '기록을 불러오지 못했어요');
});


function chatMessages(element) {
  return element('chat-messages').children;
}

function noInnerHtml(root) {
  return collectNodes(root, node => Boolean(node.innerHTML)).length === 0;
}

test('chat column renders the planning state with a typing panel and the workspace loading cards', async () => {
  const {element} = loadOfficeApp({run: approvalRun('planning'), search: '?run_id=approval-run-id'});
  await new Promise(resolve => setImmediate(resolve));
  const [user, agent] = chatMessages(element);
  assert.equal(user.className, 'msg-user');
  assert.equal(user.children[0].textContent, '계획 확인');
  assert.equal(agent.className, 'msg-agent');
  assert.equal(agent.children[0].children[1].textContent, 'JJAIYA');
  assert.match(agent.children[1].textContent, /B가 계획을 세우고 있어요/);
  assert.equal(agent.children[2].className, 'typing-panel');
  // J 글자 대신 JJAIYA 심볼: 대화 기록의 아바타는 멈춘 심볼, 계획 수립 중 표시는 빠르게 도는 심볼.
  const avatar = agent.children[0].children[0];
  assert.equal(avatar.className, 'jj-orb msg-agent-avatar is-compact is-still');
  assert.equal(avatar.textContent, '');
  assert.equal(avatar.attributes['aria-hidden'], 'true');
  assert.deepEqual(avatar.children.map(part => part.className), ['jj-orb-core', 'jj-orb-ring', 'jj-orb-orbit is-a', 'jj-orb-orbit is-b', 'jj-orb-dot', 'jj-orb-dot', 'jj-orb-dot', 'jj-orb-dot']);
  assert.equal(agent.children[2].children[0].className, 'jj-orb is-compact is-busy');
  assert.equal(agent.children[2].children[1].textContent, '계획 수립 중이에요');
  assert.equal(element('chat-plan-card').hidden, true);
  assert.equal(element('plan-skeleton').hidden, false);
  assert.equal(element('activity-main').hidden, true);
  assert.equal(element('chat-title').textContent, '테스트 기업 2025 연결 재무 분석');
});

test('plan approval card follows the old plan-review visibility in every plan state', async () => {
  const awaiting = loadOfficeApp({run: approvalRun(), search: '?run_id=approval-run-id'});
  await new Promise(resolve => setImmediate(resolve));
  let element = awaiting.element;
  assert.equal(element('chat-plan-card').hidden, false);
  assert.equal(element('plan-review').hidden, false);
  assert.equal(element('plan-decision-actions').hidden, false);
  assert.equal(element('plan-resume-actions').hidden, true);
  assert.equal(element('plan-recheck-actions').hidden, true);
  assert.equal(element('plan-card-badge').textContent, '승인 필요');
  const planPanel = chatMessages(element)[1].children[2];
  assert.equal(planPanel.className, 'chat-panel');
  assert.deepEqual(planPanel.children.slice(1).map(step => step.className), ['plan-step is-done', 'plan-step is-waiting', 'plan-step is-waiting', 'plan-step is-waiting']);

  element('plan-reject-open').listeners.click();
  assert.equal(element('plan-decision-actions').classes.has('is-rejecting'), true);
  assert.equal(element('plan-card-badge').textContent, '반려 사유 작성');
  assert.equal(element('plan-card-badge').className, 'badge badge-danger');
  element('plan-reject-reason').value = '범위 보완';
  element('plan-reject-reason').listeners.input();
  assert.equal(element('plan-reject-count').textContent, '5 / 4000');
  element('plan-reject-cancel').listeners.click();
  assert.equal(element('plan-decision-actions').classes.has('is-rejecting'), false);
  assert.equal(element('plan-card-badge').textContent, '승인 필요');

  const ready = loadOfficeApp({run: approvalRun('ready'), search: '?run_id=approval-run-id'});
  await new Promise(resolve => setImmediate(resolve));
  element = ready.element;
  assert.equal(element('chat-plan-card').hidden, false);
  assert.equal(element('plan-decision-actions').hidden, true);
  assert.equal(element('plan-resume-actions').hidden, false);
  assert.equal(element('plan-card-badge').textContent, '계획 승인 완료');
  assert.equal(element('plan-ready-banner').hidden, false);

  const running = loadOfficeApp({run: approvalRun('researching'), search: '?run_id=approval-run-id'});
  await new Promise(resolve => setImmediate(resolve));
  element = running.element;
  assert.equal(element('chat-plan-card').hidden, true, 'the card hides with the old parent outside plan states');
  assert.equal(element('plan-review').hidden, true);
});

test('empty rejection opens the reason form instead of sending a decision', async () => {
  const {element, calls} = loadOfficeApp({run: approvalRun(), search: '?run_id=approval-run-id'});
  await new Promise(resolve => setImmediate(resolve));
  await element('reject-plan').listeners.click();
  assert.equal(calls.filter(call => call.url.endsWith('/decisions/plan')).length, 0);
  assert.equal(element('plan-decision-actions').classes.has('is-rejecting'), true);
  assert.equal(element('plan-reject-reason').focused, true);
});

test('plan card switches to the recheck state when the decision result cannot be confirmed', async () => {
  const run = approvalRun();
  let snapshotFails = false;
  const fetch = async (url, options = {}) => {
    if (url.endsWith('/decisions/plan')) { snapshotFails = true; return {ok: false, status: 504, json: async () => ({detail: '응답 지연'})}; }
    if (url === '/api/office/runs/' + run.run_id) {
      if (snapshotFails) throw new Error('network');
      return {ok: true, status: 200, json: async () => run};
    }
    return {ok: true, status: 200, json: async () => []};
  };
  const {element, calls} = loadOfficeApp({fetch, search: '?run_id=' + run.run_id});
  await new Promise(resolve => setImmediate(resolve));
  await element('approve-plan').listeners.click();
  assert.equal(calls.filter(call => call.url.endsWith('/advance')).length, 0);
  assert.equal(element('chat-plan-card').hidden, false);
  assert.equal(element('plan-recheck-actions').hidden, false);
  assert.equal(element('plan-card-badge').textContent, '확인 필요');
  assert.equal(element('plan-card-title').textContent, '승인 결과를 확인하지 못했어요');
  assert.equal(element('approve-plan').disabled, true);
});

test('chat column writes user and stored text with textContent only', async () => {
  const run = approvalRun();
  run.request.request = '<img src=x onerror="alert(1)"> 분석해줘';
  const {element} = loadOfficeApp({run, search: '?run_id=approval-run-id'});
  await new Promise(resolve => setImmediate(resolve));
  const bubble = chatMessages(element)[0].children[0];
  assert.equal(bubble.textContent, '<img src=x onerror="alert(1)"> 분석해줘');
  assert.equal(noInnerHtml(element('chat-messages')), true);
});

test('unknown plan decision hides decision buttons until a recheck confirms the state', async () => {
  const run = approvalRun();
  let snapshotFails = false;
  const fetch = async (url, options = {}) => {
    if (url.endsWith('/decisions/plan')) { snapshotFails = true; return {ok: false, status: 504, json: async () => ({detail: '응답 지연'})}; }
    if (url === '/api/office/runs/' + run.run_id) {
      if (snapshotFails) throw new Error('network');
      return {ok: true, status: 200, json: async () => run};
    }
    return {ok: true, status: 200, json: async () => []};
  };
  const {element, calls} = loadOfficeApp({fetch, search: '?run_id=' + run.run_id});
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(element('plan-decision-actions').hidden, false);
  await element('approve-plan').listeners.click();

  // 결과 모름: 계획 승인·수정 요청을 숨기고 다시 확인만 보이며, 반려도 비활성
  assert.equal(element('plan-decision-actions').hidden, true);
  assert.equal(element('plan-recheck-actions').hidden, false);
  assert.equal(element('reject-plan').disabled, true);
  assert.equal(element('plan-reject-open').disabled, true);
  assert.equal(element('approve-plan').disabled, true);
  element('plan-reject-reason').value = '사유';
  await element('reject-plan').listeners.click();
  assert.equal(calls.filter(call => call.url.endsWith('/decisions/plan')).length, 1, 'no decision is sent while the result is unknown');

  // 다시 확인 성공: 서버가 아직 승인 대기라고 알려 주면 원래 조건으로 돌아간다
  snapshotFails = false;
  await element('recheck-plan-status').listeners.click();
  assert.equal(element('plan-recheck-actions').hidden, true);
  assert.equal(element('plan-decision-actions').hidden, false);
  assert.equal(element('reject-plan').disabled, false);
  assert.equal(element('plan-reject-open').disabled, false);
  assert.equal(element('approve-plan').disabled, false);
  assert.equal(element('plan-card-badge').textContent, '승인 필요');
});

function activityRun(status = 'writing') {
  return {
    run_id: 'activity-run', status, request: {request: '활동 확인', mode: 'mock', targets: [{company: '테스트 기업', fiscal_year: 2025, scope: 'consolidated'}]},
    organization: {human_manager: 'A', departments: {
      planning: {leader: 'B', members: [], name: '계획 수립'},
      research: {leader: 'C', members: ['D'], name: '재무·문서 조사'},
      verification: {leader: 'E', members: [], name: '독립 검증'},
      writing: {leader: 'F', members: [], name: '보고서 작성'}
    }},
    agent_states: {}, guard_history: [{stage: 'collection', passed: true, python: {passed: true, issues: [{severity: 'blocking', message: '차단'}]}}]
  };
}

const activityEvents = [
  {seq: 1, created_at: '2026-01-02T03:00:00Z', kind: 'request_received'},
  {seq: 2, created_at: '2026-01-02T03:01:00Z', kind: 'task_completed', actor: 'B', work: '계획'},
  {seq: 3, created_at: '2026-01-02T03:02:00Z', kind: 'task_completed', actor: 'C', work: '조사'},
  {seq: 4, created_at: '2026-01-02T03:04:30Z', kind: 'task_started', actor: 'F', work: '보고서 작성'}
];

test('activity workspace shows KPIs, agent card variants, status legend, and timeline labels', async () => {
  const {element} = loadOfficeApp({run: activityRun(), events: activityEvents, search: '?run_id=activity-run'});
  await new Promise(resolve => setImmediate(resolve));
  const tiles = collectNodes(element('agent-canvas'), node => node.className && String(node.className).split(' ')[0] === 'activity-agent');
  const variant = id => tiles.find(tile => tile.dataset.agentId === id).dataset.tile;
  assert.equal(variant('A'), 'waiting');
  assert.equal(variant('B'), 'done');
  assert.equal(variant('C'), 'done');
  assert.equal(variant('F'), 'active');
  assert.equal(element('kpi-stage').textContent, '4/4');
  assert.equal(element('kpi-agents').textContent, '2/6');
  assert.equal(element('kpi-guard').textContent, '1');
  assert.equal(element('kpi-guard').className, 't-number-24-bold is-danger');
  assert.equal(element('org-active-badge').textContent, 'F 작업 중');
  assert.equal(element('org-card').classes.has('has-side-legend'), true);
  assert.match(treeText(element('org-legend')), /완료 · 통과/);
  assert.match(element('org-legend').children.at(-1).textContent, /A에게 승인 요청/);
  assert.equal(element('timeline-end').textContent, '04:30');
  assert.match(element('timeline-current').textContent, /지금 · #4 반장 업무 시작/);
  assert.equal(element('playback-live').attributes['aria-pressed'], 'true');
  assert.equal(element('run-mode-banner').hidden, false);
  assert.match(element('run-mode-note').textContent, /실제 자료 조사나 모델 응답이 아니에요/);
});

test('agent drawer opens from a card and closes with Escape or the close button', async () => {
  const {element, documentListeners} = loadOfficeApp({run: activityRun(), events: activityEvents, search: '?run_id=activity-run'});
  await new Promise(resolve => setImmediate(resolve));
  const card = () => collectNodes(element('agent-canvas'), node => node.dataset.agentId === 'F' && /activity-agent/.test(node.className))[0];
  card().listeners.click();
  assert.equal(element('agent-detail-panel').hidden, false);
  assert.equal(element('agent-detail-title').textContent, '보고서 작성 반장');
  assert.equal(element('agent-detail-avatar').textContent, 'F');
  assert.equal(element('agent-detail-status').className, 'badge');
  documentListeners.keydown({key: 'Escape', preventDefault() {}});
  assert.equal(element('agent-detail-panel').hidden, true);
  card().listeners.click();
  element('clear-agent-selection').listeners.click();
  assert.equal(element('agent-detail-panel').hidden, true);
});

test('agent drawer dims and blurs the screen behind it and closes when the backdrop is clicked', async () => {
  const {element, documentListeners} = loadOfficeApp({run: activityRun(), events: activityEvents, search: '?run_id=activity-run'});
  await new Promise(resolve => setImmediate(resolve));
  const card = () => collectNodes(element('agent-canvas'), node => node.dataset.agentId === 'F' && /activity-agent/.test(node.className))[0];
  assert.equal(element('agent-detail-scrim').hidden, true);
  card().listeners.click();
  assert.equal(element('agent-detail-panel').hidden, false);
  assert.equal(element('agent-detail-scrim').hidden, false);
  element('agent-detail-scrim').listeners.click();
  assert.equal(element('agent-detail-panel').hidden, true);
  assert.equal(element('agent-detail-scrim').hidden, true);
  card().listeners.click();
  documentListeners.keydown({key: 'Escape', preventDefault() {}});
  assert.equal(element('agent-detail-scrim').hidden, true);
});

test('chat column shows running progress, the latest three log rows, and links to all records', async () => {
  const {element} = loadOfficeApp({run: activityRun(), events: activityEvents, search: '?run_id=activity-run'});
  await new Promise(resolve => setImmediate(resolve));
  const [user, agent, log] = element('chat-messages').children;
  assert.equal(user.className, 'msg-user');
  assert.match(agent.children[1].textContent, /F가 검증된 근거로 최종 보고서를 쓰고 있어요/);
  const progress = agent.children[2];
  assert.equal(progress.children[0].children[0].textContent, '결과 생성 및 승인');
  assert.equal(progress.children[0].children[1].textContent, '4 / 4 단계');
  assert.deepEqual(progress.children[1].children.map(bar => bar.className), ['progress-segment is-done', 'progress-segment is-done', 'progress-segment is-done', 'progress-segment is-current']);
  assert.equal(log.className, 'chat-panel chat-log');
  assert.equal(log.children.length, 4, 'header plus three rows');
  assert.equal(log.children[3].children[1].children[0].textContent, '반장 업무 시작');
  assert.equal(log.children[3].children[2].textContent, '04:30');
  const all = log.children[0].children[1];
  assert.equal(all.textContent, '전체 4건');
  all.listeners.click();
  assert.equal(element('run-detail-view').hidden, false);
  assert.equal(element('chat-plan-card').hidden, true);
});

test('workspace tabs switch between activity, guard, log, and an unavailable report tab', async () => {
  const {element, detailTabs, detailSections, eventFilters, calls} = loadOfficeApp({run: activityRun(), events: activityEvents, search: '?run_id=activity-run'});
  await new Promise(resolve => setImmediate(resolve));
  const selected = () => ['activity', 'guard', 'report', 'log'].filter(tab => element('ws-tab-' + tab).attributes['aria-selected'] === 'true');
  const visibleSection = () => detailSections.filter(section => !section.hidden).map(section => section.dataset.detailSection);
  assert.deepEqual(selected(), ['activity']);
  assert.equal(element('ws-tab-report').disabled, true, 'no draft yet');
  element('ws-tab-report').listeners.click();
  assert.deepEqual(selected(), ['activity']);

  element('ws-tab-log').listeners.click();
  assert.deepEqual(selected(), ['log']);
  assert.equal(element('run-detail-view').hidden, false);
  assert.equal(element('run-detail-view').dataset.mode, 'log');
  assert.deepEqual(visibleSection(), ['events']);
  assert.equal(element('run-detail-title').textContent, '실행 기록');
  assert.deepEqual(eventFilters.map(button => button.dataset.count), ['4', '3', '0', '0', '0']);

  detailTabs[3].listeners.click();
  assert.equal(element('run-detail-view').dataset.mode, 'log', 'log subtabs stay inside the log tab');
  assert.deepEqual(visibleSection(), ['verification']);

  element('ws-tab-guard').listeners.click();
  assert.deepEqual(selected(), ['guard']);
  assert.equal(element('run-detail-view').dataset.mode, 'guard');
  assert.deepEqual(visibleSection(), ['verification']);

  element('ws-tab-log').listeners.click();
  assert.deepEqual(visibleSection(), ['verification'], 'the log tab remembers its last subtab');

  element('ws-tab-activity').listeners.click();
  assert.deepEqual(selected(), ['activity']);
  assert.equal(element('activity-main').hidden, false);
  assert.equal(element('run-detail-view').hidden, true);

  const before = calls.length;
  await element('workspace-refresh').listeners.click();
  assert.ok(calls.slice(before).some(call => call.url === '/api/office/runs/activity-run'));
});

test('report tab opens the stored draft once a final approval is pending', async () => {
  const {element, calls} = loadOfficeApp({run: activityRun('awaiting_final_approval'), events: activityEvents, search: '?run_id=activity-run', reportText: '# 초안'});
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(element('ws-tab-report').disabled, false);
  await element('ws-tab-report').listeners.click();
  assert.equal(element('run-detail-view').dataset.mode, 'report');
  assert.equal(element('ws-tab-report').attributes['aria-selected'], 'true');
  assert.ok(calls.some(call => call.url.includes('/report?final=false')));
});


function finalRun(status = 'awaiting_final_approval', extra = {}) {
  return {
    run_id: 'final-card-run', status, revision: 2,
    request: {request: '최종 확인', mode: 'mock', targets: [{company: '기업', fiscal_year: 2025, scope: 'consolidated'}]},
    organization: {human_manager: 'A', departments: {}}, agent_states: {}, decisions: {},
    verification: {issues: [{code: 'number_not_in_source', severity: 'warning', detail: '원문 근거 재확인'}]}, ...extra
  };
}

test('final approval card shows the review state and unlocks approval only after the draft is opened', async () => {
  const {element, calls} = loadOfficeApp({run: finalRun(), events: [{seq: 1, kind: 'approval_requested', stage: 'final', created_at: '2026-01-02T03:04:05Z'}], search: '?run_id=final-card-run'});
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(element('chat-final-card').hidden, false);
  assert.equal(element('chat-done-card').hidden, true);
  assert.equal(element('final-card-badge').textContent, '확인 필요');
  assert.equal(element('final-card-title').textContent, '남은 경고를 확인해 주세요');
  assert.equal(element('final-issues').children.length, 1);
  assert.equal(element('final-open-row').hidden, false);
  assert.equal(element('approve-final').disabled, true);
  assert.match(element('chat-messages').children.at(-1).children[1].textContent, /최종 보고서 초안이 준비됐어요/);
  assert.equal(element('chat-history-toggle').hidden, false);

  element('final-open-report').listeners.click();
  await new Promise(resolve => setImmediate(resolve));
  assert.ok(calls.some(call => call.url.endsWith('/report?final=false')));
  assert.equal(element('final-open-row').hidden, true);
  assert.equal(element('ws-tab-report').attributes['aria-selected'], 'true');
  element('final-acknowledge').checked = true;
  element('final-acknowledge').listeners.change();
  assert.equal(element('approve-final').disabled, false);

  element('reject-final').listeners.click();
  assert.equal(element('chat-final-card').classes.has('is-rejecting'), true);
  assert.equal(element('final-card-badge').textContent, '보완 요청 작성');
  element('final-reject-comment').value = '3번 섹션 보완';
  element('final-reject-comment').listeners.input();
  assert.equal(element('final-reject-count').textContent, '8 / 4000');
  element('final-reject-cancel').listeners.click();
  assert.equal(element('chat-final-card').classes.has('is-rejecting'), false);
  assert.equal(element('final-reject-wrap').hidden, true);
});

test('unknown final decision hides approve and revision until a recheck confirms the state', async () => {
  const run = finalRun();
  let snapshotFails = false;
  const fetch = async (url, options = {}) => {
    if (url.endsWith('/decisions/final')) { snapshotFails = true; return {ok: false, status: 504, json: async () => ({detail: '응답 지연'})}; }
    if (url.includes('/report?final=')) return {ok: true, status: 200, text: async () => '# 초안'};
    if (url === '/api/office/runs/' + run.run_id) {
      if (snapshotFails) throw new Error('network');
      return {ok: true, status: 200, json: async () => run};
    }
    return {ok: true, status: 200, json: async () => []};
  };
  const {element, calls} = loadOfficeApp({fetch, search: '?run_id=' + run.run_id});
  await new Promise(resolve => setImmediate(resolve));
  element('final-open-report').listeners.click();
  await new Promise(resolve => setImmediate(resolve));
  element('final-acknowledge').checked = true;
  element('final-acknowledge').listeners.change();
  await element('approve-final').listeners.click();
  await new Promise(resolve => setImmediate(resolve));

  assert.equal(element('approve-final').hidden, true);
  assert.equal(element('reject-final').hidden, true);
  assert.equal(element('final-ack-wrap').hidden, true);
  assert.equal(element('recheck-final').hidden, false);
  assert.equal(element('final-card-title').textContent, '최종 승인 결과를 확인하지 못했어요');
  assert.equal(element('submit-final-reject').disabled, true);
  assert.equal(calls.filter(call => call.url.endsWith('/decisions/final')).length, 1);

  snapshotFails = false;
  await element('recheck-final').listeners.click();
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(element('recheck-final').hidden, true);
  assert.equal(element('approve-final').hidden, false);
  assert.equal(element('reject-final').hidden, false);
  assert.equal(element('final-card-badge').textContent, '확인 필요');
});

test('revision chat shows the stored request and the revision progress behind a history pill', async () => {
  const run = finalRun('needs_revision', {report: '', decisions: {d1: {stage: 'final', approve: false, comment: '3번 섹션에 소송 상대방을 추가해 주세요.'}}});
  const {element} = loadOfficeApp({run, search: '?run_id=final-card-run'});
  await new Promise(resolve => setImmediate(resolve));
  const [request, agent] = element('chat-messages').children;
  assert.equal(request.children[0].textContent, '3번 섹션에 소송 상대방을 추가해 주세요.');
  assert.match(agent.children[1].textContent, /보완 요청을 받았어요/);
  assert.deepEqual(agent.children[2].children.slice(1).map(step => step.className), ['plan-step is-done', 'plan-step is-current', 'plan-step is-waiting']);
  assert.equal(element('chat-final-card').hidden, true);
  assert.equal(element('chat-history-label').textContent, '이전 대화 2건');
  element('chat-history-toggle').listeners.click();
  assert.equal(element('chat-messages').children.length, 4);
  assert.equal(element('chat-history-toggle').attributes['aria-expanded'], 'true');
});

test('completed run shows the completion card and downloads the report as a server-made PDF', async () => {
  const run = finalRun('completed', {evidences: {k: [{evidence_id: 'e1', source_file: '재무제표 원문', pdf_page: 3}]}});
  const config = {run, search: '?run_id=final-card-run', pdfFailure: true};
  const {element, calls, document} = loadOfficeApp(config);
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(element('chat-done-card').hidden, false);
  assert.equal(element('chat-final-card').hidden, true);
  const agent = element('chat-messages').children.at(-1);
  assert.match(agent.children[1].textContent, /원문 근거는 1건이에요/);
  assert.equal(agent.children[2].children[1].children[0].textContent, 'S1');

  await element('download-report-pdf').listeners.click();
  assert.ok(calls.some(call => call.url.endsWith('/report.pdf?final=true')));
  assert.equal(element('done-feedback').textContent, 'Chrome을 찾지 못했습니다.');
  assert.equal(element('download-report-pdf').disabled, false);

  config.pdfFailure = false;
  await element('download-report-pdf').listeners.click();
  assert.equal(element('done-feedback').textContent, '');
  const link = document.body.children.at(-1);
  assert.equal(link.tagName, 'A');
  assert.match(link.download, /\.pdf$/);
  assert.equal(link.clicked, true);
  assert.equal(calls.filter(call => call.url.includes('/report.pdf')).length, 2);
  assert.equal(calls.some(call => /\/report\?final=.*&format=md|\.md$/.test(call.url)), false, 'the UI never downloads Markdown');
});

test('plan rejection retries only /advance after a failure and shows the restart card', async () => {
  const config = {run: approvalRun(), search: '?run_id=approval-run-id', advanceFailure: true};
  const {element, calls, getRun} = loadOfficeApp(config);
  await new Promise(resolve => setImmediate(resolve));
  element('plan-reject-reason').value = '범위 보완';
  await element('reject-plan').listeners.click();
  assert.equal(calls.filter(call => call.url.endsWith('/decisions/plan')).length, 1);
  assert.equal(calls.filter(call => call.url.endsWith('/advance')).length, 1);
  assert.equal(getRun().status, 'planning');
  assert.equal(element('chat-rewrite-card').hidden, false);
  assert.equal(element('rewrite-card-title').textContent, '계획 다시 작성을 시작하지 못했어요');
  assert.match(element('rewrite-feedback').textContent, /advance failed/);

  config.advanceFailure = false;
  await element('rewrite-run').listeners.click();
  assert.equal(calls.filter(call => call.url.endsWith('/decisions/plan')).length, 1, 'the decision is not resent');
  assert.equal(calls.filter(call => call.url.endsWith('/advance')).length, 2);
  assert.equal(getRun().status, 'awaiting_plan_approval');
  assert.equal(element('chat-rewrite-card').hidden, true);
});

test('final revision request retries only /advance after a failure', async () => {
  const run = {run_id: 'revision-run', status: 'awaiting_final_approval', revision: 3, request: {mode: 'mock', targets: [{company: '기업', fiscal_year: 2025}]}, organization: {departments: {}}, agent_states: {}};
  const config = {run, reportText: '# 초안', search: '?run_id=revision-run', advanceFailure: true};
  const {element, calls, getRun} = loadOfficeApp(config);
  await new Promise(resolve => setImmediate(resolve));
  element('final-open-report').listeners.click();
  await new Promise(resolve => setImmediate(resolve));
  element('reject-final').listeners.click();
  element('final-reject-comment').value = '근거 보완';
  await element('submit-final-reject').listeners.click();
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(calls.filter(call => call.url.endsWith('/decisions/final')).length, 1);
  assert.equal(calls.filter(call => call.url.endsWith('/advance')).length, 1);
  assert.equal(getRun().status, 'needs_revision');
  assert.equal(element('chat-rewrite-card').hidden, false);
  assert.equal(element('rewrite-card-title').textContent, '새 초안 작성을 시작하지 못했어요');

  config.advanceFailure = false;
  await element('rewrite-run').listeners.click();
  assert.equal(calls.filter(call => call.url.endsWith('/decisions/final')).length, 1, 'the decision is not resent');
  assert.equal(calls.filter(call => call.url.endsWith('/advance')).length, 2);
  assert.equal(getRun().status, 'writing');
  assert.equal(element('chat-rewrite-card').hidden, true);
});

test('reloading a stalled rejection shows the restart card and does not auto-call /advance', async () => {
  for (const [status, title, decisionEvent] of [
    ['planning', '계획 다시 작성을 기다리고 있어요', {seq: 2, kind: 'human_decision', stage: 'plan', approve: false, comment: '보완'}],
    ['needs_revision', '새 초안 작성을 기다리고 있어요', {seq: 2, kind: 'human_decision', stage: 'final', approve: false, comment: '보완'}]
  ]) {
    const run = {...approvalRun(status), revision: 2};
    const {element, calls} = loadOfficeApp({run, events: [{seq: 1, kind: 'request_received'}, decisionEvent], search: '?run_id=approval-run-id'});
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(element('chat-rewrite-card').hidden, false, status);
    assert.equal(element('rewrite-card-title').textContent, title);
    assert.equal(calls.filter(call => call.url.endsWith('/advance')).length, 0, 'no automatic call on reload');
    await element('rewrite-run').listeners.click();
    assert.equal(calls.filter(call => call.url.endsWith('/advance')).length, 1);
    assert.equal(calls.filter(call => call.url.includes('/decisions/')).length, 0);
  }

  const progressed = loadOfficeApp({run: approvalRun('planning'), events: [{seq: 1, kind: 'human_decision', approve: false}, {seq: 2, kind: 'meeting_started'}], search: '?run_id=approval-run-id'});
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(progressed.element('chat-rewrite-card').hidden, true, 'progress after the decision means the rewrite already started');
});

test('unknown decision results never trigger /advance', async () => {
  const run = finalRun();
  let snapshotFails = false;
  const fetch = async (url, options = {}) => {
    if (url.endsWith('/decisions/final')) { snapshotFails = true; return {ok: false, status: 504, json: async () => ({detail: '응답 지연'})}; }
    if (url.includes('/report?final=')) return {ok: true, status: 200, text: async () => '# 초안'};
    if (url === '/api/office/runs/' + run.run_id) {
      if (snapshotFails) throw new Error('network');
      return {ok: true, status: 200, json: async () => run};
    }
    return {ok: true, status: 200, json: async () => []};
  };
  const {element, calls} = loadOfficeApp({fetch, search: '?run_id=' + run.run_id});
  await new Promise(resolve => setImmediate(resolve));
  element('final-open-report').listeners.click();
  await new Promise(resolve => setImmediate(resolve));
  element('reject-final').listeners.click();
  element('final-reject-comment').value = '보완';
  await element('submit-final-reject').listeners.click();
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(element('recheck-final').hidden, false);
  assert.equal(calls.filter(call => call.url.endsWith('/advance')).length, 0);
  assert.equal(element('chat-rewrite-card').hidden, true);
});


function stoppedRun(status, extra = {}) {
  return {
    ...activityRun(status), run_id: 'stopped-run', status,
    error: {code: 'GuardRejected', message: 'Agent Guard 검증에 재실패했습니다.'},
    verification: {issues: [{code: 'number_not_in_source', severity: 'blocking', detail: '원문 수치 없음'}, {code: 'number_not_in_source', severity: 'blocking', detail: '원문 수치 없음 2'}]},
    ...extra
  };
}

const stoppedEvents = [
  {seq: 1, created_at: '2026-01-02T03:00:00Z', kind: 'request_received'},
  {seq: 2, created_at: '2026-01-02T03:01:00Z', kind: 'task_completed', actor: 'B', work: '계획'},
  {seq: 3, created_at: '2026-01-02T03:02:00Z', kind: 'task_started', actor: 'C', work: '조사', department: 'research'},
  {seq: 4, created_at: '2026-01-02T03:03:00Z', kind: 'guard_rollback', stage: 'collection'},
  {seq: 5, created_at: '2026-01-02T03:03:44Z', kind: 'guard_exhausted', stage: 'collection'},
  {seq: 6, created_at: '2026-01-02T03:03:44Z', kind: 'execution_stopped', status: 'guard_failed'}
];

test('E1 guard failure shows the danger banner, recovery card, blocked research agents, and stop KPIs', async () => {
  const {element} = loadOfficeApp({run: stoppedRun('guard_failed'), events: stoppedEvents, search: '?run_id=stopped-run'});
  await new Promise(resolve => setImmediate(resolve));
  const messages = element('chat-messages').children;
  const banner = messages.at(-1);
  assert.equal(banner.className, 'banner banner-danger');
  assert.equal(banner.children[1].children[0].textContent, '검증 실패로 중단됐어요');
  assert.match(banner.children[1].children[1].textContent, /number_not_in_source 2건/);
  assert.match(messages.at(-2).children[1].textContent, /재시도 1회/);
  assert.equal(element('chat-history-toggle').hidden, true, 'stoppedEvents has no plan approval record');
  assert.equal(element('chat-recovery-card').hidden, false);
  assert.equal(element('current-stage-title').textContent, '실행이 중단됐어요');
  assert.match(element('activity-caption').textContent, /02 부서별 실행 단계에서 멈췄어요 · 03:44/);
  assert.equal(element('kpi-stage-label').textContent, '완료한 단계');
  assert.equal(element('kpi-stage').textContent, '1/4');
  assert.equal(element('kpi-agents').textContent, '2');
  assert.equal(element('kpi-guard').textContent, '1');
  const tiles = collectNodes(element('agent-canvas'), node => node.dataset.agentId && /^activity-agent/.test(node.className));
  const variant = id => tiles.find(tile => tile.dataset.agentId === id).dataset.tile;
  assert.equal(variant('C'), 'blocked');
  assert.equal(variant('D'), 'blocked');
  assert.equal(variant('B'), 'done');
  assert.equal(tiles.some(tile => tile.dataset.tile === 'active'), false, 'nothing is shown as working after a stop');
  assert.equal(element('org-active-badge').textContent, '중단됨');

  element('recovery-open-logs').listeners.click();
  assert.equal(element('run-detail-view').dataset.mode, 'log');
});

test('E2 budget limit uses the warning tone and restart pre-fills the conditions without creating a run', async () => {
  const run = stoppedRun('budget_exhausted', {error: {code: 'OfficeLimit', message: '설정된 실행 예산에 도달했습니다.'}, verification: null,
    request: {request: '서진시스템 분석', mode: 'mock', targets: [{company: '서진시스템', corp_code: '00838005', fiscal_year: 2025, scope: 'separate', rcept_no: '20260323001543'}]}});
  const {element, calls, scopes} = loadOfficeApp({run, events: stoppedEvents.slice(0, 3), search: '?run_id=stopped-run'});
  await new Promise(resolve => setImmediate(resolve));
  const banner = element('chat-messages').children.at(-1);
  assert.equal(banner.className, 'banner banner-warning');
  assert.equal(banner.children[1].children[0].textContent, '실행 한도에 도달했어요');
  assert.match(banner.children[1].children[1].textContent, /실행 예산에 도달/);
  assert.equal(element('current-stage-title').textContent, '실행 한도에 도달했어요');
  assert.equal(element('org-active-badge').textContent, '한도 도달');
  const tiles = collectNodes(element('agent-canvas'), node => node.dataset.agentId && /^activity-agent/.test(node.className));
  const working = tiles.find(tile => tile.dataset.agentId === 'C');
  assert.equal(working.dataset.tile, 'waiting', 'the task that was running when the limit hit is shown as stopped');
  assert.equal(working.children[0].children[2].textContent, '멈춤');
  assert.equal(element('chat-history-toggle').hidden, true, 'no execution summary when the plan was never approved');
  const before = calls.filter(call => call.options.method === 'POST').length;
  element('recovery-restart').listeners.click();
  assert.equal(element('screen-conditions').hidden, false);
  assert.equal(element('prompt-summary').value, '서진시스템 분석');
  assert.equal(element('company').value, '서진시스템');
  assert.equal(element('rcept-no').value, '20260323001543');
  assert.equal(scopes[1].attributes['aria-pressed'], 'true');
  assert.equal(calls.filter(call => call.options.method === 'POST').length, before, 'restart does not create a run by itself');
});

test('sidebar progress dot follows the run status after it finishes', async () => {
  const run = {...activityRun('writing'), run_id: 'dot-run'};
  const config = {run, events: activityEvents, search: '?run_id=dot-run', runs: [{run_id: 'dot-run', request: '점 확인', status: 'writing', updated_at: '2026-01-02T03:00:00Z'}]};
  const {element} = loadOfficeApp(config);
  await new Promise(resolve => setImmediate(resolve));
  const item = element('history-list').children[0];
  assert.equal(item.children.some(child => child.className === 'history-dot'), true);
  run.status = 'completed';
  await element('workspace-refresh').listeners.click();
  assert.equal(item.children.some(child => child.className === 'history-dot'), false);
  assert.match(item.children[1].textContent, /완료/);

  run.status = 'guard_failed';
  await element('workspace-refresh').listeners.click();
  assert.equal(item.children.filter(child => child.className === 'history-dot is-danger').length, 1, 'a stopped run gets a red dot');
});

test('a run stopped after plan approval keeps the earlier execution summary behind the history pill', async () => {
  const events = [...stoppedEvents.slice(0, 2), {seq: 20, created_at: '2026-01-02T03:01:30Z', kind: 'human_decision', stage: 'plan', approve: true}, ...stoppedEvents.slice(2)];
  const {element} = loadOfficeApp({run: stoppedRun('guard_failed'), events, search: '?run_id=stopped-run'});
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(element('chat-history-toggle').hidden, false);
  assert.equal(element('chat-history-label').textContent, '이전 대화 1건');
  element('chat-history-toggle').listeners.click();
  assert.match(element('chat-messages').children[0].children[1].textContent, /부서별 실행을 진행했어요/);
});

test('E1 banner and activity KPI count the same blocking issues once and note repeated records', async () => {
  const repeated = {code: 'number_not_in_source', severity: 'blocking', detail: '원문 수치 없음'};
  const run = stoppedRun('guard_failed', {verification: {issues: [repeated, {...repeated}, {...repeated},
    {code: 'number_not_in_source', severity: 'blocking', detail: '다른 위치'}, {code: 'missing_source', severity: 'blocking', detail: '근거 없음'},
    {code: 'style', severity: 'warning', detail: '경고는 세지 않음'}]}});
  const {element} = loadOfficeApp({run, events: stoppedEvents, search: '?run_id=stopped-run'});
  await new Promise(resolve => setImmediate(resolve));
  const body = element('chat-messages').children.at(-1).children[1].children[1].textContent;
  assert.match(body, /^number_not_in_source 2건 \(4회 기록\) · missing_source 1건/);
  const bannerTotal = [...body.matchAll(/ (\d+)건/g)].reduce((sum, match) => sum + Number(match[1]), 0);
  assert.equal(element('kpi-agents-label').textContent, '차단 이슈');
  assert.equal(element('kpi-agents').textContent, String(bannerTotal));
  assert.equal(bannerTotal, 3);
});

function tokenBudget(proposedBy = 'B') {
  return {
    total_tokens: 800000, units: 1, contingency_tokens: 80000, final_verification_tokens: 160000, final_review_tokens: 80000,
    proposed_by: proposedBy, rationale: '조사 범위에 맞춰 C·D에 더 배분했습니다.',
    allocations: {B: {tokens: 80000, reason: '계획 수립'}, C: {tokens: 200000, reason: '재무 수치 조사'}, D: {tokens: 120000, reason: '주석 조사'},
      E: {tokens: 240000, reason: '독립 검증'}, F: {tokens: 80000, reason: '보고서 작성'}}
  };
}

test('plan review shows the token budget that plan approval also approves', async () => {
  const {element} = loadOfficeApp({run: {...approvalRun(), token_budget: tokenBudget(), usage: {contingency_tokens: 60000}}, search: '?run_id=approval-run-id'});
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(element('plan-budget-section').hidden, false);
  assert.equal(element('plan-budget-source').textContent, 'B · 계획 반장 제안');
  assert.equal(element('plan-budget-summary').textContent, '총 800,000토큰 · 공통 예비분 80,000토큰 (현재 잔여 60,000토큰)');
  const rows = element('plan-budget-list').children;
  assert.equal(rows.length, 5);
  assert.equal(rows[1].children[0].children[0].textContent, 'C · 재무 조사 반장');
  assert.equal(rows[1].children[0].children[1].textContent, '재무 수치 조사');
  assert.equal(rows[1].children[1].textContent, '200,000토큰');
  assert.match(element('plan-budget-reserve').textContent, /E 최종 검증 보호분 160,000토큰 \(E 배정액에 포함\) · 그중 마지막 의미 검토 Guard 보호분 80,000토큰/);
  assert.equal(element('plan-budget-rationale').textContent, '조사 범위에 맞춰 C·D에 더 배분했습니다.');
  assert.match(element('plan-card-body').textContent, /^승인하면 이 계획과 토큰 배분안\(총 800,000토큰\)을 함께 승인해요/);
});

test('plan review hides the token budget section when the run has no budget', async () => {
  const {element} = loadOfficeApp({run: approvalRun(), search: '?run_id=approval-run-id'});
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(element('plan-budget-section').hidden, true);
  assert.equal(element('plan-card-body').textContent, '승인하기 전에는 어떤 에이전트도 실행하지 않아요.');
});

test('interrupted run offers resume on the same run, retries after a failure, and never creates a new run', async () => {
  const run = stoppedRun('interrupted', {verification: null, error: {message: '모델 공급자 연결이 끊겼습니다.', stage: 'research', task: {actor: 'C'}},
    current_stage: 'research', completed_tasks: ['plan:B'], retry_counts: {'research:C': 2}});
  const config = {run, events: stoppedEvents.slice(0, 3), search: '?run_id=stopped-run', resumeFailure: true};
  const {element, calls, getRun} = loadOfficeApp(config);
  await new Promise(resolve => setImmediate(resolve));
  const banner = element('chat-messages').children.at(-1);
  assert.equal(banner.className, 'banner banner-warning');
  assert.equal(banner.children[1].children[0].textContent, '실행이 멈췄어요');
  assert.match(banner.children[1].children[1].textContent, /모델 공급자 연결이 끊겼습니다\. · 멈춘 단계 research · 담당 C · 재무 조사 반장 · 마지막 완료 작업 plan:B · 자동 재시도 2회/);
  assert.equal(element('current-stage-title').textContent, '실행이 멈췄어요');
  assert.equal(element('org-active-badge').textContent, '멈춤');
  assert.equal(element('chat-recovery-card').hidden, false);
  assert.equal(element('recovery-resume').hidden, false);
  assert.equal(element('recovery-restart').hidden, true, 'resume replaces restart for a resumable run');
  assert.match(element('recovery-card-body').textContent, /마지막 저장 지점부터 이어할 수 있어요/);

  await element('recovery-resume').listeners.click();
  assert.equal(calls.filter(call => call.url.endsWith('/resume')).length, 1);
  assert.match(element('recovery-feedback').textContent, /resume failed.*다시 누를 수 있어요/);
  assert.equal(element('recovery-resume').disabled, false);

  config.resumeFailure = false;
  await element('recovery-resume').listeners.click();
  assert.equal(calls.filter(call => call.url.endsWith('/resume')).length, 2);
  assert.equal(calls.filter(call => call.options.method === 'POST' && call.url === '/api/office/runs').length, 0, 'resume never creates a new run');
  assert.equal(getRun().status, 'researching');
  assert.equal(element('chat-recovery-card').hidden, true);
});

test('action_required run explains the needed fix and uses the warning dot in history', async () => {
  const run = stoppedRun('action_required', {verification: null, error: {message: 'API 키를 확인하세요.'}});
  const {element} = loadOfficeApp({run, runs: [run], events: stoppedEvents.slice(0, 3), search: '?run_id=stopped-run'});
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(element('chat-messages').children.at(-1).children[1].children[0].textContent, '조치가 필요해요');
  assert.match(element('chat-messages').children.at(-2).children[1].textContent, /원인을 해결한 뒤 이어하기를 눌러 주세요/);
  assert.equal(element('current-stage-title').textContent, '조치가 필요해요');
  assert.match(element('recovery-card-body').textContent, /원인을 해결한 뒤 같은 실행에서 이어할 수 있어요/);
  assert.equal(element('run-status').textContent, '조치 필요 · 이어하기 대기');
});

test('conditions screen fills targets from the request, ignores late answers, and keeps manual edits', async () => {
  const waiting = {};
  const resolveTargets = request => new Promise(resolve => { waiting[request] = resolve; });
  const answer = (request, targets) => waiting[request]({ok: true, status: 200, json: async () => ({status: 'ready', targets, message: ''})});
  const {element, calls} = loadOfficeApp({resolveTargets});
  const settle = () => new Promise(resolve => setImmediate(resolve));
  await settle();

  element('request-input').value = '첫 요청';
  element('composer').listeners.submit({preventDefault() {}});
  element('back-to-chat').listeners.click();
  element('request-input').value = '둘째 요청';
  element('composer').listeners.submit({preventDefault() {}});
  answer('둘째 요청', [{company: '고영', corp_code: '00000001', fiscal_year: 2025, scope: 'consolidated', rcept_no: '20260101000002'}]);
  await settle();
  assert.equal(element('company').value, '고영');
  assert.match(element('condition-feedback').textContent, /등록된 공시 설정에서 찾은 값/);
  answer('첫 요청', [{company: '서진시스템', corp_code: '00838005', fiscal_year: 2025, scope: 'consolidated', rcept_no: '20260323001543'}]);
  await settle();
  assert.equal(element('company').value, '고영', 'a late answer for an older request is ignored');

  element('company').value = '';
  element('back-to-chat').listeners.click();
  element('request-input').value = '셋째 요청';
  element('composer').listeners.submit({preventDefault() {}});
  element('company').value = '직접 입력';
  element('company').listeners.input();
  answer('셋째 요청', [{company: '이전 대상'}]);
  await settle();
  assert.equal(element('company').value, '직접 입력', 'a manual edit is not overwritten');
  assert.equal(calls.filter(call => call.url === '/api/office/runs' && call.options.method === 'POST').length, 0, 'filling conditions never creates a run');
});

test('a new request replaces the 서진시스템 example conditions with the company the person typed', async () => {
  const requests = [];
  const resolveTargets = request => {
    requests.push(request);
    const body = request.includes('주성엔지니어링')
      ? {status: 'needs_input', targets: [], message: '요청에 분석 연도가 없습니다.', assumed: ['fiscal_year', 'scope'],
        suggestions: [{company: '주성엔지니어링', corp_code: '00252135', fiscal_year: 2025, rcept_no: '20260318000323'}]}
      : {status: 'needs_input', targets: [], message: '등록된 기업을 찾지 못했습니다.', suggestions: []};
    return {ok: true, status: 200, json: async () => body};
  };
  const {element, quickCards, scopes, calls} = loadOfficeApp({resolveTargets});
  const settle = () => new Promise(resolve => setImmediate(resolve));
  await settle();

  // 예시 카드 문장을 그대로 쓰면 예시 조건을 쓰고 다시 찾지 않는다.
  quickCards[0].listeners.click();
  element('composer').listeners.submit({preventDefault() {}});
  await settle();
  assert.equal(element('company').value, '서진시스템');
  assert.deepEqual(requests, []);

  // 예시를 쓴 뒤 다른 기업을 입력하면 예시 조건을 버리고 입력한 기업으로 채운다.
  element('back-to-chat').listeners.click();
  element('request-input').value = '주성엔지니어링';
  element('composer').listeners.submit({preventDefault() {}});
  assert.equal(element('company').value, '', 'the old example company is cleared right away');
  await settle();
  assert.deepEqual(requests, ['주성엔지니어링']);
  assert.equal(element('company').value, '주성엔지니어링');
  assert.equal(element('corp-code').value, '00252135');
  assert.equal(element('rcept-no').value, '20260318000323');
  assert.equal(element('fiscal-year').value, '2025');
  assert.equal(scopes[0].attributes['aria-pressed'], 'true', 'scope falls back to the default setting');
  assert.match(element('condition-feedback').textContent, /연도와 기준이 없어 2025년 · 연결 기준으로 채웠어요/);
  assert.ok(element('condition-feedback').classes.has('is-info'), 'an auto-filled value is a note, not an input error');

  // 같은 요청으로 돌아오면 사람이 고친 값을 지키고 다시 찾지 않는다.
  element('company').value = '주성엔지니어링(수정)';
  element('company').listeners.input();
  element('back-to-chat').listeners.click();
  element('composer').listeners.submit({preventDefault() {}});
  await settle();
  assert.equal(element('company').value, '주성엔지니어링(수정)');
  assert.equal(requests.length, 1);

  // 등록되지 않은 기업이면 이전 기업을 남기지 않고 서버 안내를 보여 준다.
  element('back-to-chat').listeners.click();
  element('request-input').value = '없는기업 분석';
  element('composer').listeners.submit({preventDefault() {}});
  await settle();
  assert.equal(element('company').value, '');
  assert.equal(element('condition-feedback').textContent, '등록된 기업을 찾지 못했습니다.');
  assert.ok(!element('condition-feedback').classes.has('is-info'), 'a company that was not found asks the person to check the input');
  assert.equal(calls.filter(call => call.url === '/api/office/runs' && call.options.method === 'POST').length, 0);
});

test('while targets are being looked up only the loading symbol shows, then the condition card appears filled', async () => {
  const waiting = {};
  const resolveTargets = request => new Promise(resolve => { waiting[request] = resolve; });
  const answer = (request, body) => waiting[request]({ok: true, status: 200, json: async () => body});
  const {element} = loadOfficeApp({resolveTargets});
  const settle = () => new Promise(resolve => setImmediate(resolve));
  await settle();
  const loadingOnly = () => element('conditions-loading').hidden === false && element('condition-form').hidden === true
    && element('conditions-agent').hidden === true && element('screen-conditions').attributes['aria-busy'] === 'true';
  const cardOnly = () => element('conditions-loading').hidden === true && element('condition-form').hidden === false
    && element('conditions-agent').hidden === false && element('screen-conditions').attributes['aria-busy'] === 'false';
  const ask = request => {
    element('back-to-chat').listeners.click();
    element('request-input').value = request;
    element('composer').listeners.submit({preventDefault() {}});
  };

  ask('한화생명 재무 분석해줘');
  assert.ok(loadingOnly(), 'no empty condition card while the server looks up the company');
  assert.equal(element('condition-feedback').textContent, '');
  answer('한화생명 재무 분석해줘', {status: 'needs_input', source: 'opendart', targets: [], message: '', assumed: ['fiscal_year', 'scope'],
    suggestions: [{company: '한화생명', corp_code: '00113058', fiscal_year: 2025, scope: 'consolidated', rcept_no: '20260310000123'}]});
  await settle();
  assert.ok(cardOnly(), 'the filled condition card replaces the loading symbol');
  assert.equal(element('company').value, '한화생명');
  assert.ok(element('company').focused, 'the cursor goes to the company field once the card is shown');

  // 돌아가서 같은 요청으로 오면 이미 채운 카드를 바로 보여 주고 다시 찾지 않는다.
  ask('한화생명 재무 분석해줘');
  assert.ok(cardOnly());

  // 찾는 중에 다른 요청을 보내면 이전 응답은 로딩을 끝내지 못하고, 마지막 요청의 응답이 카드를 연다.
  ask('첫 요청');
  ask('둘째 요청');
  answer('첫 요청', {status: 'ready', source: 'db', targets: [{company: '이전 기업'}]});
  await settle();
  assert.ok(loadingOnly(), 'a late answer for an older request keeps the loading symbol');
  answer('둘째 요청', {status: 'needs_input', targets: [], message: '등록된 기업을 찾지 못했습니다.', suggestions: []});
  await settle();
  assert.ok(cardOnly());
  assert.equal(element('company').value, '');
  assert.equal(element('condition-feedback').textContent, '등록된 기업을 찾지 못했습니다.');

  // 서버 오류도 로딩에 갇히지 않고 직접 입력할 수 있는 카드를 연다.
  ask('셋째 요청');
  waiting['셋째 요청']({ok: false, status: 500, json: async () => ({detail: 'boom'})});
  await settle();
  assert.ok(cardOnly());
  assert.match(element('condition-feedback').textContent, /직접 입력해 주세요/);

  // 찾는 중에 요청 문구를 고쳐도 로딩에 갇히지 않는다(고친 문구와 다른 응답은 채우지 않는다).
  ask('넷째 요청');
  element('prompt-summary').value = '넷째 요청 수정';
  answer('넷째 요청', {status: 'ready', source: 'db', targets: [{company: '고영'}]});
  await settle();
  assert.ok(cardOnly());
  assert.equal(element('company').value, '');
});

test('a company that is not registered is filled from OpenDART and the notice says where it came from', async () => {
  const answers = {
    '한화생명의 2025년 연결 실적': {status: 'ready', source: 'opendart', message: 'OpenDART에서 기업과 사업보고서를 확인했습니다.',
      targets: [{company: '한화생명', corp_code: '00113058', fiscal_year: 2025, scope: 'consolidated', rcept_no: '20260310000123'}]},
    '네이버 재무 분석해줘': {status: 'needs_input', source: 'opendart', targets: [], message: 'OpenDART 기업·공시를 찾았습니다.',
      assumed: ['fiscal_year', 'scope'], suggestions: [{company: 'NAVER', corp_code: '00266961', fiscal_year: 2025, scope: 'consolidated', rcept_no: '20260311000456'}]},
    '에이치엔 실적': {status: 'needs_input', source: 'opendart', targets: [], message: 'OpenDART 기업·공시를 찾았습니다.',
      note: "'에이치엔'과(와) 이름이 가장 가까운 상장사 에코프로에이치엔(으)로 채웠어요.", assumed: ['fiscal_year', 'scope'],
      suggestions: [{company: '에코프로에이치엔', corp_code: '01279227', fiscal_year: 2025, scope: 'consolidated', rcept_no: '20260312000789'}]},
    '한화생명 2019년 연결 실적': {status: 'needs_input', source: 'opendart', targets: [], assumed: [],
      message: '한화생명의 2019년 사업보고서를 OpenDART에서 찾지 못했습니다. 사업연도를 확인하거나 공시 접수번호를 직접 입력해 주세요.',
      suggestions: [{company: '한화생명', corp_code: '00113058', fiscal_year: 2019, scope: 'consolidated'}]},
    '현대 재무 분석해줘': {status: 'needs_input', source: 'opendart', targets: [], suggestions: [], assumed: [],
      message: "'현대'이(가) 들어간 상장사가 여러 곳입니다: 현대건설, 현대제철. 정확한 기업명을 입력해 주세요."},
  };
  const resolveTargets = request => ({ok: true, status: 200, json: async () => answers[request]});
  const {element, calls} = loadOfficeApp({resolveTargets});
  const settle = () => new Promise(resolve => setImmediate(resolve));
  await settle();
  const ask = async request => {
    element('back-to-chat').listeners.click();
    element('request-input').value = request;
    element('composer').listeners.submit({preventDefault() {}});
    await settle();
  };

  await ask('한화생명의 2025년 연결 실적');
  assert.equal(element('company').value, '한화생명');
  assert.equal(element('corp-code').value, '00113058');
  assert.equal(element('rcept-no').value, '20260310000123');
  assert.equal(element('condition-feedback').textContent, 'OpenDART에서 찾은 기업·공시예요. 확인한 뒤 시작해 주세요.');
  assert.ok(element('condition-feedback').classes.has('is-info'));

  await ask('네이버 재무 분석해줘');
  assert.equal(element('company').value, 'NAVER');
  assert.equal(element('fiscal-year').value, '2025');
  assert.equal(element('condition-feedback').textContent,
    'OpenDART에서 찾은 기업이에요. 요청에 연도와 기준이 없어 2025년 · 연결 기준으로 채웠어요. 찾은 공시와 조건이 맞는지 확인해 주세요.');

  await ask('에이치엔 실적');
  assert.equal(element('company').value, '에코프로에이치엔');
  assert.match(element('condition-feedback').textContent, /^'에이치엔'과\(와\) 이름이 가장 가까운 상장사 에코프로에이치엔\(으\)로 채웠어요\./);

  await ask('한화생명 2019년 연결 실적');
  assert.equal(element('company').value, '한화생명');
  assert.equal(element('rcept-no').value, '');
  assert.equal(element('condition-feedback').textContent,
    'OpenDART에서 찾은 기업이에요. 한화생명의 2019년 사업보고서를 OpenDART에서 찾지 못했습니다. 사업연도를 확인하거나 공시 접수번호를 직접 입력해 주세요.',
    'the reason is shown once');

  await ask('현대 재무 분석해줘');
  assert.equal(element('company').value, '');
  assert.match(element('condition-feedback').textContent, /현대건설, 현대제철/);
  assert.ok(!element('condition-feedback').classes.has('is-info'), 'an ambiguous name asks the person to check the input');
  assert.equal(calls.filter(call => call.url === '/api/office/runs' && call.options.method === 'POST').length, 0);
});

test('opening a run never adds run_id to the address and a deep link is cleaned after it opens', async () => {
  const run = {run_id: 'latest-saved-run', status: 'completed', request: {mode: 'mock', request: '주소 확인', targets: [{company: '저장 기업'}]}, organization: {departments: {}}, agent_states: {}};
  const root = loadOfficeApp({run, runs: [{run_id: run.run_id, status: run.status, updated_at: '2026-12-12T07:00:00Z'}]});
  await new Promise(resolve => setImmediate(resolve));
  await root.element('history-list').children[0].listeners.click();
  assert.equal(root.element('run-company').textContent, '저장 기업');
  assert.equal(root.urlWrites.some(url => String(url).includes('run_id')), false, 'the address stays http://127.0.0.1:8030/');

  const linked = loadOfficeApp({run, search: '?run_id=latest-saved-run'});
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(linked.element('run-company').textContent, '저장 기업');
  assert.deepEqual(linked.urlWrites.filter(url => String(url).includes('run_id')), []);
  assert.ok(linked.urlWrites.includes('/'), 'a ?run_id= link is removed from the address after the run opens');
});

