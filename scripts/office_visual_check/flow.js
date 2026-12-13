// 모의 서버(127.0.0.1:8031, --allow-live 없음)를 실제 Chrome으로 조작해 00→06 흐름과 반려·보완·중단 경로를 확인한다.
const {spawn} = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');

const {OUT: ROOT_OUT, CHROME} = require('./common.js');
// 로컬에서 --allow-live 없이 띄운 모의 서버만 대상으로 한다.
const BASE = process.env.OFFICE_URL || 'http://127.0.0.1:8031';
if (!/^http:\/\/(127\.0\.0\.1|localhost)(:\d+)?$/.test(BASE)) throw new Error('OFFICE_URL은 로컬 모의 서버 주소여야 해요: ' + BASE);
const OUT = path.join(ROOT_OUT, 'shots', 'flow');
fs.mkdirSync(OUT, {recursive: true});
const log = [];
const note = (step, ok, detail = '') => { log.push({step, ok, detail}); console.log((ok ? 'PASS ' : 'FAIL ') + step + (detail ? ' · ' + detail : '')); };
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));

async function main() {
  const chrome = spawn(CHROME, ['--headless=new', '--disable-gpu', '--hide-scrollbars',
    '--remote-debugging-port=9333', `--user-data-dir=${path.join(ROOT_OUT, 'profile', 'flow')}`, '--window-size=1440,1000', 'about:blank'], {stdio: 'ignore'});
  let target;
  for (let i = 0; i < 40 && !target; i++) {
    await sleep(250);
    try { target = (await (await fetch('http://127.0.0.1:9333/json')).json()).find(item => item.type === 'page'); } catch {}
  }
  const ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise(resolve => ws.addEventListener('open', resolve, {once: true}));
  let id = 0;
  const pending = new Map();
  ws.addEventListener('message', event => {
    const message = JSON.parse(event.data);
    if (message.id && pending.has(message.id)) { pending.get(message.id)(message); pending.delete(message.id); }
  });
  const send = (method, params = {}) => new Promise(resolve => { const n = ++id; pending.set(n, resolve); ws.send(JSON.stringify({id: n, method, params})); });
  const evaluate = async expression => {
    const result = await send('Runtime.evaluate', {expression, awaitPromise: true, returnByValue: true});
    if (result.result?.exceptionDetails) throw new Error(result.result.exceptionDetails.exception?.description || 'evaluate failed');
    return result.result?.result?.value;
  };
  const shot = async name => {
    const result = await send('Page.captureScreenshot', {format: 'png'});
    fs.writeFileSync(path.join(OUT, name + '.png'), Buffer.from(result.result.data, 'base64'));
  };
  const waitFor = async (expression, timeout = 30000) => {
    const start = Date.now();
    while (Date.now() - start < timeout) {
      try { if (await evaluate(expression)) return true; } catch {}
      await sleep(300);
    }
    return false;
  };
  const status = () => evaluate('currentRun && currentRun.status');
  const visible = id => evaluate(`(() => { const e = document.getElementById(${JSON.stringify(id)}); return !!e && !!(e.offsetWidth || e.offsetHeight || e.getClientRects().length); })()`);
  const click = id => evaluate(`document.getElementById(${JSON.stringify(id)}).click()`);

  await send('Page.enable');
  await send('Runtime.enable');
  await send('Emulation.setDeviceMetricsOverride', {width: 1440, height: 1000, deviceScaleFactor: 1, mobile: false});
  await send('Page.navigate', {url: BASE + '/'});
  await waitFor("document.readyState === 'complete' && typeof currentRun !== 'undefined'");
  await sleep(800);

  // 00-B 첫 사용
  const emptyHistory = await evaluate("document.querySelector('#history-list .history-empty-title')?.textContent");
  note('00-B 첫 사용: 빈 기록 안내', emptyHistory === '아직 채팅 기록이 없어요', emptyHistory);
  await shot('01-00B-first-use');
  // 00-B 빈 요청 오류
  await evaluate("document.getElementById('composer').requestSubmit()");
  note('00-B 빈 요청 오류 표시', await evaluate("document.getElementById('composer').classList.contains('is-error')"));
  // 00-C 설정: 실제 실행 비활성
  await click('settings');
  note('00-C 설정 열림·실제 실행 비활성', await visible('settings-modal') && await evaluate("document.getElementById('settings-mode-live').disabled"));
  await shot('02-00C-settings');
  await evaluate("document.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape'}))");
  note('00-C Esc로 닫힘', !(await visible('settings-modal')));

  // 00 → 01
  await click('quick-seojin');
  await evaluate("document.getElementById('composer').requestSubmit()");
  note('00 → 01 분석 조건 화면', await visible('screen-conditions'));
  // 01-B 입력 오류
  const savedRcept = await evaluate("document.getElementById('rcept-no').value");
  await evaluate("document.getElementById('rcept-no').value = '2026032300154'; document.getElementById('condition-form').requestSubmit()");
  note('01-B 입력 오류: 필드 Error + 배너', await evaluate("document.getElementById('rcept-no').getAttribute('aria-invalid') === 'true'") && await visible('condition-alert'));
  await shot('03-01B-input-error');
  await evaluate(`document.getElementById('rcept-no').value = ${JSON.stringify(savedRcept)}; document.getElementById('rcept-no').dispatchEvent(new Event('input'))`);
  await shot('04-01-conditions');

  // 01 → 01-C → 02
  await evaluate("document.getElementById('condition-form').requestSubmit()");
  const posted = await waitFor("currentRun && currentRun.request && currentRun.request.mode === 'mock'", 15000);
  note('실행 생성 요청 mode=mock', posted, await evaluate('currentRun && currentRun.request.mode'));
  await shot('05-01C-planning');
  note('01-C → 02 계획 승인 대기', await waitFor("currentRun.status === 'awaiting_plan_approval'", 60000), await status());
  await sleep(600);
  note('02 승인 카드 표시', await visible('chat-plan-card') && await visible('approve-plan'));
  await shot('06-02-plan');

  // 02-B 계획 반려
  await click('plan-reject-open');
  await evaluate("{ const t = document.getElementById('plan-reject-reason'); t.value = '3번 항목에 소송 상대방도 조사해 주세요.'; t.dispatchEvent(new Event('input')) }");
  await shot('07-02B-reject');
  await click('reject-plan');
  note('02-B 반려 → planning', await waitFor("currentRun.status === 'planning'", 15000), await status());
  await sleep(400);
  await shot('08-02B-after-reject');
  const advancedPlan = await waitFor("currentRun.status === 'awaiting_plan_approval' && currentRun.revision >= 2", 60000);
  note('반려 후 화면이 /advance를 불러 계획 재작성(API 직접 호출 없음)', advancedPlan, await status());

  // 02 승인 → 02-C → 03
  await sleep(500);
  await click('approve-plan');
  note('02 승인 → 실행 진행', await waitFor("['researching','verifying','writing','awaiting_final_approval'].includes(currentRun.status)", 30000), await status());
  await sleep(1200);
  if (await visible('activity-main')) { await shot('09-03-activity'); note('03 활동 화면 표시', true, await status()); }
  else note('03 활동 화면 표시', ['awaiting_final_approval'].includes(await status()), '실행이 빨라 바로 최종 단계로 넘어감: ' + await status());
  note('03 → 최종 승인 대기', await waitFor("currentRun.status === 'awaiting_final_approval'", 120000), await status());
  await sleep(800);
  await shot('10-03-final-requested');

  // 03-C 서랍, 로그·가드 탭
  await click('ws-tab-activity');
  await evaluate("document.querySelector('.activity-agent[data-agent-id=\"F\"]').click()");
  note('03-C 에이전트 상세 서랍', await visible('agent-detail-panel'));
  await shot('11-03C-drawer');
  await evaluate("document.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape'}))");
  await click('ws-tab-log');
  note('03-D 로그 탭', await evaluate("document.getElementById('run-detail-view').dataset.mode === 'log'") && await visible('event-log-section'));
  await shot('12-03D-log');
  await click('ws-tab-guard');
  note('04 가드 검증 탭', await visible('guard-overview') && await visible('verification-records'));
  await shot('13-04-guard');

  // 05 → 05-B 보완 요청
  note('05 승인은 초안을 열기 전 비활성', await evaluate("document.getElementById('approve-final').disabled"));
  await click('final-open-report');
  note('05 보고서 열림', await waitFor("finalReportRenderedFor === currentRun.run_id + ':draft'", 15000));
  await sleep(400);
  await shot('14-05-review');
  await click('reject-final');
  await evaluate("{ const t = document.getElementById('final-reject-comment'); t.value = '3번 우발채무 섹션에 소송 상대방을 추가해 주세요.'; t.dispatchEvent(new Event('input')) }");
  await shot('15-05B-revision-request');
  await click('submit-final-reject');
  note('05-B 보완 요청 → needs_revision', await waitFor("currentRun.status === 'needs_revision'", 15000), await status());
  await sleep(300);
  await shot('16-05C-revision');
  note('보완 요청 후 화면이 /advance를 불러 새 초안 → 다시 최종 승인 대기(API 직접 호출 없음)', await waitFor("currentRun.status === 'awaiting_final_approval' && currentRun.revision >= 3", 120000), await status());

  // 05 → 06 최종 승인
  await sleep(800);
  await click('final-open-report');
  await waitFor("finalReportRenderedFor === currentRun.run_id + ':draft'", 15000);
  await sleep(400);
  const needsAck = await visible('final-ack-wrap');
  if (needsAck) await evaluate("{ const c = document.getElementById('final-acknowledge'); c.checked = true; c.dispatchEvent(new Event('change')) }");
  note('05 확인 후 승인 활성', !(await evaluate("document.getElementById('approve-final').disabled")), needsAck ? '비차단 이슈 확인 체크 사용' : '이슈 없음');
  await click('approve-final');
  note('06 완료', await waitFor("currentRun.status === 'completed'", 20000), await status());
  await sleep(1200);
  note('06 완료 카드', await visible('chat-done-card'));
  await shot('17-06-completed');
  const runId = await evaluate('currentRun.run_id');

  // E2 실행 한도 도달: 부서 업무 한도 1인 모의 요청(mode: 'mock')은 계획 단계에서 budget_exhausted로 멈춘다.
  const runTarget = await evaluate('currentRun.request.targets[0]');
  const e2 = await evaluate(`fetch('/api/office/runs', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({request: '실행 한도 확인용 모의 요청', targets: [${JSON.stringify(runTarget)}], mode: 'mock', max_department_actions: 1})}).then(r => r.json()).then(r => r.run_id)`);
  await send('Page.navigate', {url: BASE + '/?run_id=' + e2});
  note('E2 실행 한도 도달(budget_exhausted)', await waitFor("currentRun && currentRun.status === 'budget_exhausted'", 60000), await status());
  await sleep(800);
  note('E2 경고 배너·다시 시작 카드', await visible('chat-recovery-card') && await evaluate("!!document.querySelector('#chat-messages .banner-warning')"));
  await shot('18-E2-budget');

  fs.writeFileSync(path.join(OUT, 'result.json'), JSON.stringify({runId, e2, log}, null, 2));
  ws.close();
  chrome.kill();
}

main().then(() => {
  const failed = log.filter(item => !item.ok).length;
  console.log(`\n${log.length - failed}/${log.length} 통과 · 캡처: ${OUT}`);
  process.exit(failed ? 1 : 0);
}).catch(error => { console.error('ERROR', error); process.exit(1); });
