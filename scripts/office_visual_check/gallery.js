// 공통 컴포넌트 갤러리: index.html의 <style>과 app.js의 lucideIcons만 가져와 components/*.png와 비교한다.
const fs = require('node:fs');
const path = require('node:path');
const {execFileSync} = require('node:child_process');
const {ROOT, OUT, CHROME, fileUrl} = require('./common.js');
const html = fs.readFileSync(path.join(ROOT, 'frontend/office/index.html'), 'utf8');
const app = fs.readFileSync(path.join(ROOT, 'frontend/office/app.js'), 'utf8');
const style = html.slice(html.indexOf('<style>'), html.indexOf('</style>') + 8);
const iconsSrc = app.slice(app.indexOf('const lucideIcons = {'), app.indexOf('function iconNode('));
const ic = n => `<span class="icon" data-icon="${n}"></span>`;
const body = `
<div style="display:flex;flex-direction:column;gap:28px;padding:32px;background:#111214;width:1200px">
 <div style="display:flex;gap:16px;align-items:center;flex-wrap:wrap">
  <button class="btn btn-primary">승인하기</button><button class="btn btn-md btn-primary">승인하기</button><button class="btn btn-secondary">승인하기</button>
  <button class="btn btn-md btn-secondary">승인하기</button><button class="btn btn-ghost">승인하기</button><button class="btn btn-md btn-ghost">승인하기</button>
  <button class="btn btn-danger">승인하기</button><button class="btn btn-md btn-danger">승인하기</button><button class="btn btn-primary" disabled>비활성</button>
 </div>
 <div style="display:flex;gap:16px;align-items:center">
  <button class="icon-btn">${ic('more')}</button><button class="icon-btn icon-btn-32">${ic('more')}</button><button class="icon-btn is-filled">${ic('more')}</button><button class="icon-btn icon-btn-32 is-filled">${ic('more')}</button>
  <span class="badge">진행 중</span><span class="badge badge-success">진행 중</span><span class="badge badge-warning">진행 중</span><span class="badge badge-danger">진행 중</span><span class="badge badge-neutral">진행 중</span>
  <div class="seg"><button class="seg-item is-active">활동</button><button class="seg-item">활동</button></div>
 </div>
 <div style="display:flex;gap:16px">
  <div class="agent-tile" style="width:154px"><div class="agent-tile-top"><span class="agent-tile-avatar">B</span><span class="agent-tile-status">완료</span></div><div class="agent-tile-text"><p class="agent-tile-name">계획 반장</p><p class="agent-tile-task">요청 조사 계획과 업무 범위 정리</p></div></div>
  <div class="agent-tile is-active" style="width:154px"><div class="agent-tile-top"><span class="agent-tile-avatar">B</span><span class="agent-tile-status">완료</span></div><div class="agent-tile-text"><p class="agent-tile-name">계획 반장</p><p class="agent-tile-task">요청 조사 계획과 업무 범위 정리</p></div></div>
  <div class="agent-tile is-approval" style="width:154px"><div class="agent-tile-top"><span class="agent-tile-avatar">B</span><span class="agent-tile-status">완료</span></div><div class="agent-tile-text"><p class="agent-tile-name">계획 반장</p><p class="agent-tile-task">요청 조사 계획과 업무 범위 정리</p></div></div>
  <div class="agent-tile is-waiting" style="width:154px"><div class="agent-tile-top"><span class="agent-tile-avatar">B</span><span class="agent-tile-status">완료</span></div><div class="agent-tile-text"><p class="agent-tile-name">계획 반장</p><p class="agent-tile-task">요청 조사 계획과 업무 범위 정리</p></div></div>
  <div class="agent-tile is-blocked" style="width:154px"><div class="agent-tile-top"><span class="agent-tile-avatar">B</span><span class="agent-tile-status">완료</span></div><div class="agent-tile-text"><p class="agent-tile-name">계획 반장</p><p class="agent-tile-task">요청 조사 계획과 업무 범위 정리</p></div></div>
 </div>
 <div style="display:flex;gap:32px;align-items:flex-start">
  <div style="width:392px;display:flex;flex-direction:column;gap:20px">
   <div class="msg-user"><p class="msg-user-bubble">서진시스템 2025년 연결 기준 재무제표를
분석해서 보고서로 정리해줘</p></div>
   <div class="msg-agent"><div class="msg-agent-header"><span class="jj-orb msg-agent-avatar is-compact is-still"><i class="jj-orb-core"></i><i class="jj-orb-ring"></i><i class="jj-orb-orbit is-a"></i><i class="jj-orb-orbit is-b"></i><i class="jj-orb-dot"></i><i class="jj-orb-dot"></i><i class="jj-orb-dot"></i><i class="jj-orb-dot"></i></span><span class="msg-agent-name">JJAIYA</span><span class="msg-agent-time">오후 04:42</span></div><div class="typing-panel"><span class="jj-orb is-compact is-busy"><i class="jj-orb-core"></i><i class="jj-orb-ring"></i><i class="jj-orb-orbit is-a"></i><i class="jj-orb-orbit is-b"></i><i class="jj-orb-dot"></i><i class="jj-orb-dot"></i><i class="jj-orb-dot"></i><i class="jj-orb-dot"></i></span><span>계획 수립 중이에요</span></div></div>
   <div class="chat-composer"><textarea rows="1" placeholder="에이전트에게 지시하거나 질문해 보세요"></textarea><div class="chat-composer-actions"><div class="chat-composer-left"><button class="icon-btn icon-btn-32">${ic('paperclip')}</button><span class="approval-pill">${ic('shield-check')}사람 승인</span></div><button class="send-btn">${ic('arrow-up')}</button></div></div>
  </div>
  <div style="width:392px">
   <div class="list-row"><span class="list-row-lead">${ic('users')}</span><div class="list-row-text"><p class="list-row-title">보고서 초안 제출</p><p class="list-row-meta">작성팀 부서장 → JJAIYA</p></div><span class="list-row-trail">04:50</span></div>
   <div class="list-row is-success"><span class="list-row-lead">${ic('check')}</span><div class="list-row-text"><p class="list-row-title">보고서 초안 제출</p><p class="list-row-meta">작성팀 부서장</p></div><span class="list-row-trail">04:50</span></div>
   <div class="list-row is-danger"><span class="list-row-lead">${ic('x')}</span><div class="list-row-text"><p class="list-row-title">보고서 초안 제출</p><p class="list-row-meta">작성팀 부서장</p></div><span class="list-row-trail">04:50</span></div>
   <div class="plan-step is-done"><span class="plan-step-index">${ic('check')}</span><div class="plan-step-text"><p class="plan-step-title">전체 회의</p><p class="plan-step-meta">B가 업무 범위를 정리해요</p></div></div>
   <div class="plan-step is-current"><span class="plan-step-index">2</span><div class="plan-step-text"><p class="plan-step-title">부서별 실행</p><p class="plan-step-meta">B가 업무 범위를 정리해요</p></div></div>
   <div class="plan-step is-waiting"><span class="plan-step-index">3</span><div class="plan-step-text"><p class="plan-step-title">중간 회의</p><p class="plan-step-meta">B가 업무 범위를 정리해요</p></div></div>
   <button class="evidence-row"><span class="evidence-chip">S1</span><span class="list-row-text"><span class="list-row-title">재무제표 원문</span><span class="list-row-meta">표 · 재무 수치</span></span>${ic('chevron-right')}</button>
  </div>
  <div style="width:360px;display:flex;flex-direction:column;gap:16px">
   <label class="field"><span class="field-label">이메일</span><input class="field-control" value="name@example.com"></label>
   <label class="field is-error"><span class="field-label">이메일</span><input class="field-control" value="name@example.com"><span class="field-help">회사 이메일을 써도 돼요</span></label>
   <label class="checkbox"><input type="checkbox" checked>[필수] 서비스 이용약관 동의</label>
   <label class="checkbox"><input type="checkbox">[필수] 서비스 이용약관 동의</label>
   <div style="display:flex;gap:8px"><button class="choice" aria-pressed="true"><span class="choice-mark"></span>2025년</button><button class="choice" aria-pressed="false"><span class="choice-mark"></span>2025년</button></div>
   <div class="banner">${ic('sparkles')}<div class="banner-copy"><p class="banner-title">모의 실행이에요</p><p class="banner-body">저장된 발화와 보고는 모의 데이터예요.</p></div></div>
   <div class="banner banner-warning">${ic('alert')}<div class="banner-copy"><p class="banner-title">모의 실행이에요</p><p class="banner-body">저장된 발화와 보고는 모의 데이터예요.</p></div></div>
   <div class="banner banner-danger">${ic('alert')}<div class="banner-copy"><p class="banner-title">모의 실행이에요</p><p class="banner-body">저장된 발화와 보고는 모의 데이터예요.</p></div></div>
  </div>
 </div>
</div>
<script>${iconsSrc}
const NS='http://www.w3.org/2000/svg';
document.querySelectorAll('[data-icon]').forEach(slot=>{const svg=document.createElementNS(NS,'svg');for(const [k,v] of Object.entries({viewBox:'0 0 24 24',fill:'none',stroke:'currentColor','stroke-width':'2','stroke-linecap':'round','stroke-linejoin':'round'}))svg.setAttribute(k,v);for(const [t,a] of lucideIcons[slot.dataset.icon]||[]){const n=document.createElementNS(NS,t);for(const [k,v] of Object.entries(a))n.setAttribute(k,String(v));svg.append(n);}slot.append(svg);});
</script>`;
const page = path.join(OUT, 'pages', 'gallery.html');
fs.writeFileSync(page, `<!doctype html><html lang="ko"><head><meta charset="utf-8">${style}</head><body style="background:#111214">${body}</body></html>`);
const out = path.join(OUT, 'shots', 'gallery.png');
execFileSync(CHROME, ['--headless=new', '--disable-gpu', '--hide-scrollbars', `--user-data-dir=${path.join(OUT, 'profile', 'gallery')}`, '--window-size=1264,860', `--screenshot=${out}`, fileUrl(page)], {stdio: 'ignore'});
console.log(out);
