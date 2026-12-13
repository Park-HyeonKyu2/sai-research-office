// 디자인 비교용 하네스: index.html + app.js를 가짜 fetch로 띄우고 Chrome headless로 1440x1000 캡처한다.
// 사용: node shot.js <state> [out.png] [--collapsed] [--width=1440]
// 실제 서버나 API를 부르지 않는다. window.fetch를 fixtures.js의 모의 데이터로 바꾼 정적 페이지를 캡처한다.
const fs = require('node:fs');
const path = require('node:path');
const {execFileSync} = require('node:child_process');

const {ROOT, OUT, CHROME, fileUrl} = require('./common.js');
const args = process.argv.slice(2);
const state = args[0] || 'home';
const out = path.resolve(args[1] && !args[1].startsWith('--') ? args[1] : path.join(OUT, 'shots', state + '.png'));
const collapsed = args.includes('--collapsed');
const width = Number((args.find(a => a.startsWith('--width=')) || '--width=1440').split('=')[1]);
const fixtures = require('./fixtures.js');
const fx = fixtures(state);

let html = fs.readFileSync(path.join(ROOT, 'frontend/office/index.html'), 'utf8');
const stub = `<script>
try { localStorage.clear(); ${collapsed ? "localStorage.setItem('jjaiya.sidebarCollapsed','1');" : ''} ${fx.storage || ''} } catch {}
window.__fx = ${JSON.stringify(fx)};
window.fetch = async (url, options = {}) => {
  const fx = window.__fx; const json = v => ({ok: true, status: 200, json: async () => v, text: async () => typeof v === 'string' ? v : JSON.stringify(v)});
  if (url === '/api/office/runs' && options.method !== 'POST') return fx.runsFail ? {ok: false, status: 500, json: async () => ({})} : json(fx.runs || []);
  if (url.includes('/events?after=')) { const after = Number(new URLSearchParams(url.split('?')[1]).get('after') || 0); return json((fx.events || []).filter(e => e.seq > after)); }
  if (url.includes('/report?final=')) return fx.report ? json(fx.report) : {ok: false, status: 409, text: async () => 'no report'};
  if (fx.run && url === '/api/office/runs/' + fx.run.run_id) return json(fx.run);
  return json([]);
};
</script>
<script src="${fileUrl(path.join(ROOT, 'frontend/office/app.js'))}"></script>
${fx.after ? `<script>setTimeout(async () => { const $ = id => document.getElementById(id); ${fx.after} }, 400);</script>` : ''}`;
html = html.replace(/<script src="\/office\.js[^"]*"><\/script>/, stub);
fs.mkdirSync(path.dirname(out), {recursive: true});
const page = path.join(OUT, 'pages', state + '.html');
fs.writeFileSync(page, html);
const url = fileUrl(page) + (fx.search || '');
execFileSync(CHROME, ['--headless=new', '--disable-gpu', '--hide-scrollbars', '--allow-file-access-from-files',
  `--user-data-dir=${path.join(OUT, 'profile', 'shot')}`, `--window-size=${width},1000`, '--virtual-time-budget=4000',
  `--screenshot=${out}`, url], {stdio: 'ignore'});
console.log(out);
