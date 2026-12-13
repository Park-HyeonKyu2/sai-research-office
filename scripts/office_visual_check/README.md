# Office 화면 비교 스크립트

`frontend/office`를 `docs/design`의 시안(1440×1000)과 나란히 비교하고, 모의 실행으로 전체 흐름을 확인할 때 쓰는 개발용 스크립트예요.

**실제 API를 부르지 않아요.**
- `shot.js`, `gallery.js`는 서버 없이 정적 페이지를 캡처해요. `window.fetch`를 `fixtures.js`의 모의 데이터로 바꿔요.
- `flow.js`는 로컬 모의 서버(`127.0.0.1`, `--allow-live` 없이 실행)에만 붙어요. 모든 실행을 `mode: 'mock'`으로 만들어요. 다른 주소를 주면 실행을 멈춰요.

필요한 것은 Node 22 이상(내장 `WebSocket`)과 Chrome 또는 Edge예요. 다른 위치에 설치했다면 `CHROME_PATH`로 알려 주세요.
캡처와 임시 페이지, 브라우저 프로필은 저장소 밖에 저장돼요. 기본 위치는 `%TEMP%\office_visual_check`이고, `OFFICE_VISUAL_OUT`으로 바꿀 수 있어요.

## 화면 하나 캡처 (서버 불필요)

```powershell
node scripts/office_visual_check/shot.js activity           # → <OUT>/shots/activity.png
node scripts/office_visual_check/shot.js activity-live --collapsed
```

상태 이름은 `fixtures.js`의 `case` 목록을 보세요. 시안 코드와는 아래처럼 대응해요.
- `home` 00-B, `home-list` 00, `compose-error` 00-B(오류), `history-fail` 00-D, `settings` 00-C
- `conditions` 01, `conditions-error` 01-B
- `planning` 01-C, `plan` 02, `plan-reject` 02-B, `ready` 02-C, `plan-uncertain` 02-D
- `activity-live` 03, `activity` 03-I, `drawer` 03-C, `log` 03-D, `guard` 04
- `final-card`·`final-open` 05, `final-reject` 05-B, `revision` 05-C, `final-uncertain` 05-D, `done` 06
- `failed` E1, `budget` E2

## 공통 컴포넌트 갤러리 (서버 불필요)

```powershell
node scripts/office_visual_check/gallery.js                 # → <OUT>/shots/gallery.png, docs/design/components/*.png와 비교
```

## 모의 실행 전체 흐름

저장소는 빈 임시 폴더를 쓰세요. 첫 화면 '기록 없음' 확인이 있어서 기존 기록이 있으면 실패해요.

```powershell
# 1) 모의 서버 (--allow-live를 붙이지 마세요)
.venv\Scripts\python.exe -X utf8 scripts\run_office.py --store $env:TEMP\office_visual_store serve --port 8031
# 2) 다른 창에서
node scripts/office_visual_check/flow.js
```

`flow.js`는 다음 흐름을 확인하고 단계마다 캡처해요. 하나라도 실패하면 종료 코드 1로 끝나요.
- 00-B → 00-C → 01-B → 01 → 01-C → 02
- 02-B 반려 → 자동 재작성 → 02 승인 → 03(활동·03-C·로그·가드)
- 05 → 05-B 보완 요청 → 자동 새 초안 → 05 승인 → 06
- E2 실행 한도 도달(부서 업무 한도 1인 모의 요청)

E1(검증 재실패)은 모의 서버에서 만들 수 없어서 `shot.js failed`로만 확인해요.
