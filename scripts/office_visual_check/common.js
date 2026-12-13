// 비교 스크립트 공통 설정. 저장소 경로는 이 파일 위치로 정하고, 결과물은 저장소 밖 임시 폴더에 쓴다.
const os = require('node:os');
const path = require('node:path');
const fs = require('node:fs');

const ROOT = path.resolve(__dirname, '..', '..');
const OUT = path.resolve(process.env.OFFICE_VISUAL_OUT || path.join(os.tmpdir(), 'office_visual_check'));
const CHROME = process.env.CHROME_PATH || [
  'C:/Program Files/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  '/usr/bin/google-chrome'
].find(candidate => fs.existsSync(candidate));

if (!CHROME) throw new Error('Chrome 또는 Edge를 찾지 못했어요. CHROME_PATH 환경변수로 실행 파일 경로를 알려 주세요.');
for (const dir of ['shots', 'pages', 'profile']) fs.mkdirSync(path.join(OUT, dir), {recursive: true});

const fileUrl = file => 'file:///' + file.replace(/\\/g, '/').replace(/^\/+/, '');

module.exports = {ROOT, OUT, CHROME, fileUrl};
