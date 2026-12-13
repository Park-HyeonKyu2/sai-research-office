# JJAIYA Office 디자인 전달 문서

Figma 시안 **"JJAIYA Office — Dark Yellow UI"**(화면 30개)를 `frontend/office`에 옮기기 위한 문서예요.
이 폴더만 보고 구현할 수 있게 만들었어요. 구현하면서 Figma를 열 필요는 없어요.

- 토큰 값과 레이어 규격은 Figma 플러그인으로 파일에서 직접 뽑았어요. 사람이 옮겨 적은 값이 아니에요.
- 내보낸 시각: 2026-12-12 17:38 UTC (한국 시각 12-13 02:38)

---

## 1. 폴더 안내

| 경로 | 내용 | 언제 보나요 |
|---|---|---|
| `DESIGN_HANDOFF.md` | 이 문서. 규칙, 화면과 앱 상태 대응, 구현 순서 | 처음에 전부 |
| `tokens.css` | 색, 간격, 모서리, 그림자, 레이아웃 치수, 글자 스타일 클래스 | CSS 쓸 때 |
| `screens/<코드>.png` | 화면 30개 스크린샷 (1440×1000, 1배율) | 화면마다 대조용 |
| `specs/<코드>.md` | 화면별 레이어 구조와 치수 (flex 방향, gap, padding, 색 변수, 글자 스타일, 실제 문구) | 화면 구현할 때 |
| `specs/components.md` | 컴포넌트 16종의 변형별 규격, 아이콘 목록 | 공통 컴포넌트 만들 때 |
| `components/*.png` | 컴포넌트 페이지 스크린샷 | 대조용 |
| `foundations.png` | 색, 타이포, 간격 기초 페이지 | 참고 |
| `figma-export.json` | 위 내용 전체의 원본 데이터 (변수, 스타일, 컴포넌트, 화면 트리, 프로토타입 연결 215개) | specs에 없는 값을 찾을 때 |

`specs/*.md` 표기법은 각 파일 맨 위에 있어요. 요약하면 이래요.
`row`/`col`은 flex 방향, `pad`는 위·오른쪽·아래·왼쪽 순서예요.
`w:fill`은 `flex: 1` 또는 stretch, `w:hug`는 내용 너비, `w:fix`는 고정 너비예요.
`⟨컴포넌트 · 변형⟩`은 공통 컴포넌트 인스턴스예요.

---

## 2. 꼭 지킬 것

1. **app.js가 쓰는 id, `data-*` 속성, 상태 클래스는 이름을 바꾸지 마세요.**
   `tests/office/test_frontend_flow.js`가 `app.js`를 vm으로 돌리면서 id로 요소를 찾아요.
   마크업 위치를 옮기거나 감싸는 건 괜찮아요. 이름과 역할은 그대로 둬야 해요.
   대표적인 것들이에요 (전체 목록은 테스트 파일에서 확인).
   - 화면: `screen-new-chat`, `screen-conditions`, `screen-progress`
   - 첫 화면: `request-input`, `quick-*`, `history-list`, `new-chat`, `settings`
   - 조건: `condition-form`, `corp-code`, `fiscal-year`, `year-2025`, `year-2024`, `custom-year`, `rcept-no`, `scope-consolidated`, `scope-separate`, `condition-feedback`
   - 계획: `plan-review`, `plan-objective`, `plan-topics`, `plan-departments`, `approve-plan`, `reject-plan`, `plan-reject-reason`, `plan-feedback`, `plan-resume-actions`, `resume-run`
   - 활동: `activity-main`, `agent-canvas`, `agent-detail-panel`, `agent-detail-*`, `activity-feed`, `playback-panel`, `playback-*`
   - 실행 상세: `run-detail-view`, `.detail-tab[data-detail-tab]`, `agent-grid`, `event-list`, `meeting-records`, `verification-records`, `error-records`, `all-event-records`
   - 최종: `final-report-section`, `final-report-content`, `final-acknowledge`, `approve-final`, `reject-final`, `final-reject-wrap`, `final-reject-comment`, `submit-final-reject`, `final-feedback`, `final-review-state`, `download-report-pdf`
2. **서버는 `/`(index.html)와 `/office.js`(app.js) 두 경로만 내려줘요** (`src/sai_research_office/api.py`).
   그래서 `tokens.css`를 `<link>`로 걸면 404가 나요.
   이 파일 내용을 `frontend/office/index.html`의 `<style>` 맨 위에 붙여 넣으세요.
   원본은 `docs/design/tokens.css`로 남겨 두세요.
   `/office.css` 경로를 새로 만들어도 되지만, 그러면 백엔드와 테스트도 같이 바꿔야 해요.
3. **AGENTS.md 규칙을 따라요.**
   - 화면 문구는 한국어, 코드 식별자는 영어로 써요.
   - 회의 안건 로그를 LLM이 실제로 한 말처럼 보이게 하지 않아요.
   - A는 사람이에요.
   - 개발 중에는 실제 API를 부르지 말고 모의 데이터로 확인해요.
4. **채팅 열의 에이전트 말풍선은 실행 상태로 만든 안내 문구예요. 모델이 한 말이 아니에요.**
   - 시안에서 이 말풍선의 이름이 "AI 리더"로 되어 있어요. 그런데 AGENTS.md는 "AI 리더 대신 사람 총괄 A"를 우선해요.
   - 그래서 표시 이름은 팀이 정해야 해요. 정해질 때까지는 `JJAIYA`로 표시하고, 이름은 한 곳(상수)에서만 바꾸게 만들어 주세요.
   - 첫 화면 소개 문구에 있는 "AI 리더가 계획을 세우고"도 같이 바꿔야 해요.
5. **테마는 다크 하나예요.** 지금 앱은 실행 전 밝은 테마, 실행 중(`.is-running`) 다크 테마로 나뉘어 있어요. 시안은 모든 화면이 다크예요.

---

## 3. 토큰

값은 `tokens.css`에 있어요. 역할만 정리할게요.

| 변수 | 값 | 쓰는 곳 |
|---|---|---|
| `--color-bg-sidebar` | #101113 | 사이드바 |
| `--color-bg-canvas` | #141517 | 채팅 열, 워크스페이스 바탕 |
| `--color-bg-panel` | #202226 | 카드, 세그먼트 바탕, 설정 창, 서랍 |
| `--color-bg-elevated` | #292c31 | 카드 안 카드, 입력창, 승인 카드, 에이전트 카드 |
| `--color-bg-raised` | #33363b | 활성 탭, 보조 버튼, 사용자 말풍선 |
| `--color-border-faint` | 흰색 6% | 열 구분선, 입력 테두리 |
| `--color-border-subtle` / `-strong` | #34373d / #50545b | 조직도 연결선 / 체크박스·라디오 테두리, 비활성 표시점 |
| `--color-text-primary` / `-secondary` / `-muted` | #f4f2e9 / #b8b8b1 / #85878b | 본문 / 보조 / 메타·안내 |
| `--color-accent-yellow` | #f2c94c | 주 버튼, 활성·진행 중, 현재 단계 |
| `--color-accent-yellow-tint` | 노랑 12% | 강조 배지, 선택된 선택지 바탕 |
| `--color-status-*` | success #70c99a · warning #e9b949 · danger #f07878 · info #82aee8 | 상태 글자·점 |
| `--color-status-*-soft` | 각 색 14% | 상태 배지·배너 바탕 |

**노랑은 진행 중인 상태, 핵심 행동 1개, 현재 단계, 중요한 신호에만 써요.** 완료는 초록, 경고는 주황, 차단·실패는 빨강이에요.

**상태와 색 대응** (에이전트 카드, 배지, 범례 공통)

| 의미 | 카드 변형 | 색 |
|---|---|---|
| 완료·통과 | `Done` | success |
| 작업 중 | `Active` (노랑 테두리 1.5px) | accent-yellow |
| 승인 대기 | `Approval` | warning |
| 대기 | `Waiting` | muted, 바탕 border-faint |
| 차단·실패 | `Blocked` (빨강 테두리 1.5px) | danger |

글자는 `.t-*` 클래스 19개를 써요 (예: `.t-body-15-regular`, `.t-number-12-medium`).
숫자, 시간, 카운터에는 `.t-number-*`(Inter, 고정폭 숫자)를 써요.
글꼴은 Noto Sans KR + Inter 기준이에요. 시안 메모에 "Pretendard가 있으면 한 번에 교체"라고 되어 있어서 글꼴 목록에 Pretendard도 넣어 두었어요.

---

## 4. 앱 골격

```
┌──────────┬────────────────┬──────────────────────────────┐
│ Sidebar  │ Chat column    │ Workspace                    │
│ 248      │ 440            │ 나머지 (1440 기준 752)        │
│ (접힘 68)│                │ (사이드바 접힘 시 932)        │
└──────────┴────────────────┴──────────────────────────────┘
높이 100vh. 세 열이 각자 세로로 스크롤해요.
```

- **실행 전 화면**(00, 00-B, 00-D, 01, 01-B): 사이드바 + Main 한 열이에요.
  - 00은 가운데 680px 열이 세로·가로 가운데 정렬이에요.
  - 01은 64px 상단 바 + 가운데 640px 대화 열이에요.
- **실행 화면**(01-C부터): 사이드바 + 채팅 열 + 워크스페이스예요.
  - 채팅 열: 헤더 64 + 메시지(gap 20, pad 8/24/24/24) + 아래 고정 컴포저(pad 0/24/24/24)
  - 워크스페이스: 헤더 64 + 내용(gap 16, pad 8/24/24/24). 왼쪽에 1px `border-faint`가 있어요.
- **사이드바 접기**
  - 펼친 상태 헤더의 `panel-left-close` 버튼, 또는 `Ctrl+\`(Mac은 `⌘\`)로 접어요.
  - 접힌 상태의 `panel-left-open` 버튼으로 다시 펼쳐요.
  - 너비가 0.25초 동안 바뀌어요 (Figma 스마트 애니메이트 0.25s).
  - 접힌 상태(68px, 가운데 정렬, gap 8): 브랜드 마크 → 펼치기 → 새 채팅(채움 스타일) → 검색 → 자료함 → 기록 → 빈 공간 → 설정 → 아바타. 버튼은 36px이에요.
  - 상태는 `localStorage`에 저장해요. 읽고 쓸 때 `try/catch`로 감싸 주세요.
  - `prefers-reduced-motion`이면 애니메이션을 끄세요.
- **워크스페이스 토글**: 채팅 헤더의 `panel-right` 버튼과 워크스페이스 헤더의 `x` 버튼이에요. 닫힌 상태는 시안에 없어요. 닫으면 채팅 열이 남은 폭을 쓰고, 내용은 가운데 최대 720px로 두는 걸 제안해요.
- **에이전트 상세 서랍**(03-C)
  - 워크스페이스 오른쪽에 붙는 380px 서랍이에요. 바탕 panel, 왼쪽 1px 테두리, `--shadow-overlay`예요.
  - 닫기 `x` 버튼과 `Esc`로 닫아요. 서랍이 열려도 뒤 워크스페이스는 그대로 보여요.
- **설정 창**(00-C): 520px, 모서리 24, pad 24, gap 24예요. 뒤에 `--color-scrim`을 깔고, 화면 가운데에 띄워요.
- **화면 폭 대응**: 시안은 1440 고정이에요. 아래는 제안이에요.
  - 1280 미만이면 사이드바를 자동으로 접어요.
  - 1024 미만이면 워크스페이스를 오른쪽 오버레이 서랍으로 바꾸고 토글 버튼으로 열어요.

---

## 5. 공통 컴포넌트

정확한 치수는 `specs/components.md`에 있어요. 아래는 CSS로 옮길 때 기준이에요.

| 컴포넌트 | 변형 | 핵심 규격 |
|---|---|---|
| Button | Primary, Secondary, Ghost, Danger × Large(48), Medium(36) | 좌우 pad 20/16, 모서리 14/10, 글자 `.t-body-15-medium`/`.t-label-13-medium`. Primary는 노랑 바탕 + on-accent 글자. Secondary는 raised 바탕. Ghost는 바탕 없이 secondary 글자. Danger는 danger-soft 바탕 + danger 글자 |
| Icon Button | Ghost, Filled × 36, 32 | 아이콘 18/16, 모서리 10/8. Filled는 elevated 바탕 |
| Badge | Accent, Success, Warning, Danger, Neutral | 높이 24, pad 3/10, gap 6, 둥근 알약. 6px 점(끌 수 있음) + `.t-caption-12-medium`. 바탕은 `*-soft`(Neutral은 border-faint) |
| Segmented / Item | Active, Default | 높이 32, pad 0/14, 모서리 8, `.t-label-13-medium`. Active는 raised 바탕 + primary 글자, Default는 muted 글자. 컨테이너는 panel 바탕, 모서리 12, pad 4, gap 2 |
| Input | Default, Focused, Error | 라벨 `.t-label-13-medium` secondary → 8 → 필드 48px(elevated, 모서리 12, pad 0/16, 1px border-faint) → 8 → 도움말 `.t-caption-12-regular`. Focused는 테두리 노랑 1.5px, Error는 테두리와 도움말이 danger |
| Checkbox | 켜짐, 꺼짐 | 20px 상자, 모서리 6. 켜짐은 노랑 바탕 + 14px 체크, 꺼짐은 border-strong 1.5px. 라벨 `.t-body-14-regular` secondary, gap 10 |
| Choice (라디오형) | 선택, 미선택 | 높이 44, pad 0/16/0/14, 모서리 12, gap 8, 16px 원. 선택은 yellow-tint 바탕 + 노랑 1px 테두리, 미선택은 elevated |
| Banner | Info, Warning, Danger | pad 14/16, gap 12, 모서리 14, 바탕 `*-soft`. 18px 아이콘(Info는 sparkles, 나머지는 alert) + 제목 `.t-label-13-medium`(톤 색) / 본문 `.t-caption-12-regular` secondary |
| List Row | Neutral, Success, Danger, Warning | 높이 62, pad 10/0, gap 12. 32px 원(raised 또는 `*-soft`) + 16px 아이콘. 제목 `.t-body-14-medium`, 메타 `.t-caption-12-regular` muted, 오른쪽 `.t-number-12-medium` muted. 상태 아이콘은 check/x/alert 고정 |
| Plan Step | Done, Current, Waiting | 높이 62, 28px 원. Done은 success-soft + check, Current는 노랑 + 번호, Waiting은 raised + muted 번호(제목도 secondary) |
| Agent Card | 3장의 상태표 참고 | 154×138, pad 16/14, gap 12, 모서리 16, elevated 바탕. 32px 원형 이니셜 + 상태 알약(`.t-caption-11-medium`) / 이름 `.t-body-14-bold` / 업무 `.t-caption-12-regular` muted |
| Chat / User Message | | 오른쪽 정렬, 내용 맞춤 너비(시안 기준 308px), pad 12/16, 모서리 20/20/6/20(오른쪽 아래만 6), raised 바탕, `.t-body-15-regular` |
| Chat / Agent Header | | 28px JJAIYA 심볼(`.jj-orb.is-compact.is-still`, 멈춘 상태) + 이름 `.t-body-14-bold` + 시간 `.t-number-12-medium` muted, gap 8 |
| JJAIYA 심볼 `.jj-orb` | 기본 · `is-compact`(32px 이하) · `is-busy`(로딩) · `is-still`(정지) | 어두운 구체 + 노랑(`--color-accent-yellow`) 궤도 링 2개(아래쪽 호만 진하게) + 궤도를 도는 점 4개. 크기는 `--orb` 하나로 정해요. 쓰는 곳: 사이드바 브랜드 28(천천히 회전), 첫 화면 72, 채팅 아바타 28(정지), 계획 수립 중 22·44(빠르게), 불러오는 중 문구 18(빠르게), 탭 아이콘(정지 SVG). 움직임 줄이기 설정이면 모두 멈춰요 |
| Chat / Composer | | elevated, 모서리 20, 1px border-faint, pad 16/12/12/16, gap 16. 위는 입력, 아래 줄에 첨부(32 ghost) + "사람 승인" 알약(raised, shield-check) + 오른쪽 36px 노랑 원형 전송(arrow-up) |
| Evidence Row | | 32px 노랑 tint 칩(S1~S4, `.t-number-11-semibold`) + 이름/메타 + chevron-right |
| Sidebar | Expanded 248, Collapsed 68 | 4장 참고. 최근 채팅 행 36px, 모서리 10, 선택된 행은 elevated 바탕 + primary 글자, 진행 중이면 오른쪽 6px 노랑 점 |

**시안에 없는 상태는 아래처럼 맞춰 주세요** (제안).
- 마우스를 올리면 바탕을 한 단계 밝게 해요 (없음 → panel → elevated → raised).
- 키보드 포커스는 `outline: 2px solid var(--color-accent-yellow); outline-offset: 2px`예요.
- 비활성은 `opacity: .4`이고 클릭할 수 없어요. 05 화면의 승인 버튼이 확인 체크 전에 이 모양이에요.

아이콘은 Lucide 선 아이콘이에요. 목록은 `specs/components.md` 끝에 있어요.
지금 `app.js`는 SVG를 base64 데이터 URL로 넣어요. 같은 방식으로 필요한 아이콘을 추가하면 돼요. 외부 CDN은 쓰지 마세요.
아이콘 색은 `currentColor`로 두고, 부모 글자색을 따르게 하는 게 편해요.

---

## 6. 화면과 앱 상태 대응

`run.status` 값은 `app.js`의 `statusLabels`에 있어요.
화면 코드는 `screens/`·`specs/` 파일 이름과 같아요.

| 코드 | 화면 | 언제 보이나요 | 지금 앱의 해당 부분 |
|---|---|---|---|
| A1, A2 | 로그인, 회원가입 | — | **office에는 인증이 없어요. 이번 범위에서 빼요.** React `frontend/src/pages/auth`에 쓸지는 따로 정해요 |
| 00 | 첫 화면 | 선택한 실행이 없을 때 | `#screen-new-chat` (`request-input`, `quick-*`) |
| 00-B | 첫 사용 | 기록이 0건일 때 | `#history-list` 빈 상태: "아직 채팅 기록이 없어요 / 첫 요청을 보내면 여기에 쌓여요" |
| 00-C | 설정 | `#settings` 클릭 | 새 모달이에요. 기본 재무제표 기준, 실행 방식(모의/실제), 알림, 계정 항목이 있어요. 저장은 브라우저에만 해요. 실행 방식은 새 분석 조건 화면에 미리 골라질 기본값이에요(`runMode`). '실제 실행'은 서버가 `--allow-live`로 켜졌을 때만 고를 수 있어요(`GET /api/office/health`의 `allow_live`) |
| 00-D | 기록 불러오기 실패 | 실행 목록 API 실패 | `#history-list`에 빨간 안내 "기록을 불러오지 못했어요 / 잠시 후 다시 시도해 주세요" |
| 01 | 분석 조건 | 요청 입력 후 | `#screen-conditions`. 대화 열 640 안의 "Condition card" |
| 01-B | 입력 오류 | 검증 실패 | Input `Error` 변형 + `#condition-feedback` |
| 01-C | 계획 수립 중 | `planning` | 채팅: 입력 중 표시(빠르게 도는 22px JJAIYA 심볼 + "계획 수립 중이에요"). 워크스페이스: 회색 로딩 카드 |
| 02 | 계획 검토 | `awaiting_plan_approval` | `#plan-review`. 워크스페이스: 분석 목적, 조사 항목과 목표, 조직 배정. 채팅: Plan Step 4개 + 승인 카드(`approve-plan`, `reject-plan`) |
| 02-B | 계획 반려 | 반려 누름 | 승인 카드 안 사유 입력(`plan-reject-reason`) + 취소/반려 |
| 02-C | 실행 재개 대기 | `ready` | 채팅 승인 카드가 "계획 승인 완료"로 바뀌고 `resume-run`. 워크스페이스 위에 Info 배너 |
| 02-D | 계획 승인 확인 필요 | `planDecisionUncertain` | "승인 결과를 확인하지 못했어요" + "서버에서 다시 확인" |
| 03 | 활동 | `researching` · `verifying` · `writing` | `#activity-main`. KPI 3개 + 조직도(`agent-canvas`) + 이벤트 기록(`playback-*`). 채팅: 진행 막대 4칸 + 실행 로그 3줄 + (해당 시) 승인 요청 카드 |
| 03-B | 사이드바 접힘 | 언제든 | 4장 참고 |
| 03-C | 에이전트 상세 | 조직도 카드 클릭 | `#agent-detail-panel` → 380px 서랍 |
| 03-D | 실행 기록 · 전체 기록 | 로그 탭 | `#run-detail-view`, `data-detail-tab="events"` |
| 03-E | 보고·취합 | 하위 탭 | `data-detail-tab="reports"` |
| 03-F | 회의 기록 | 하위 탭 | `data-detail-tab="meetings"` |
| 03-G | 오류·복구 | 하위 탭 | `data-detail-tab="errors"` |
| 03-H | 조직·이벤트 | 하위 탭 | `data-detail-tab="organization"` |
| 03-I | 모의 실행 | `run.request.mode === 'mock'` | 워크스페이스 맨 위 Info 배너 "모의 실행이에요" (지금의 `#run-mode-note` 역할) |
| 04 | 가드 검증 | 가드 검증 탭 | `data-detail-tab="verification"` + Guard 상세 |
| 05 | 최종 승인 검토 | `awaiting_final_approval` | `#final-report-section`. 채팅 검토 카드: 확인 체크(`final-acknowledge`), 체크 전 승인 버튼 `opacity .4`, `approve-final`, `reject-final` |
| 05-B | 보완 요청 | 보완 요청 누름 | `final-reject-wrap`, `final-reject-comment`, `submit-final-reject` |
| 05-C | 보완 반영 중 | `needs_revision` | 채팅에 Plan Step 진행 카드(보완 요청 접수 → 새 초안 작성 → 다시 검증하고 승인 요청) |
| 05-D | 최종 승인 확인 필요 | `finalDecisionUncertain` | "최종 승인 결과를 확인하지 못했어요" + 다시 확인 |
| 06 | 완료 보고서 | `completed` | `final-report-content`, `download-report-pdf` |
| E1 | 실행 중단 | `failed` · `guard_failed` | 채팅에 Danger 배너 + "어떻게 할까요?" 카드(실행 기록 보기 / 다시 시작). 조직도에서 막힌 에이전트는 `Blocked` |
| E2 | 실행 한도 도달 | `budget_exhausted` | E1과 같은 구성이고, 배너만 Warning이에요 |

**워크스페이스 상단 탭과 하위 탭**
- 상단 탭: 활동(`activity-main`) · 가드 검증(`verification`) · 보고서(`final-report`) · 로그(`run-detail-view`)
- 로그 탭의 하위 탭 7개: 조직·이벤트=`organization`, 보고·취합=`reports`, 회의=`meetings`, 검증=`verification`, 오류·복구=`errors`, 전체 기록=`events`, 최종 승인=`final-report`
- 하위 탭도 Segmented / Item 모양이에요. 컨테이너 바탕은 없고 gap 4예요.

**채팅 열 구성**: 위에서 아래로 쌓아요. 모두 `run` 데이터로 만들어요.
1. 사용자 요청 말풍선 (`run.request`)
2. 상태 안내 말풍선 (2장 4번 규칙)
3. 단계 카드: 계획 단계에서는 Plan Step 4개, 실행 중에는 진행 막대 4칸(완료 success, 현재 노랑, 남은 칸 raised)
   - 4단계: 전체 회의 / 부서별 실행 / 중간 회의 / 결과 생성 및 승인
4. 실행 로그: 최근 3건을 List Row로 보여 줘요. "전체 N건 ›"을 누르면 로그 탭으로 가요.
5. 사람이 할 일 카드: 승인, 재개, 다시 확인, 복구 중 하나. 카드는 항상 맨 아래에 하나만 둬요.
6. 대화가 길면 맨 위에 "이전 대화 N건" 알약(chevron-up)을 두고 접어요. 04, 05~06, E1, E2 화면에 있어요.

**컴포저**
- 서버에 `POST /api/office/runs/{id}/messages`가 있어요. 받는 AI(B~F)를 꼭 정해야 하고, 실제 실행에서는 모델을 불러요.
- 시안에는 받는 사람을 고르는 칸이 없어요.
- **이번 작업에서는 컴포저를 모양만 만들고, 전송은 막아 두세요.** 연결 방식은 팀이 정한 뒤에 붙여요.

---

## 7. 화면 이동 (프로토타입 기준)

- 00: 컴포저나 추천 칩 → 01. 설정 → 00-C
- 01: 분석 시작 → 01-C. 요청 수정 → 00
- 01-C: 2초 뒤 → 02. 실제로는 상태 폴링 결과를 따라가요.
- 02: 승인 → 03, 반려 → 02-B. 02-B: 취소 또는 반려 → 02
- 02-C: 실행 재개 → 03. 02-D: 다시 확인 → 02-C
- 03: 조직도 F 카드 → 03-C. "전체 22건" → 03-D. 승인 요청 카드의 보고서 보기 → 05
- 05: 승인 → 06. 보완 요청 → 05-B. 05-B: 보내기 → 05-C, 취소 → 05
- 05-D: 다시 확인 → 06
- E1, E2: 실행 기록 보기 → 03-D, 다시 시작 → 01
- 모든 실행 화면: 사이드바 새 채팅 → 00
- 시작점: A1 (office에서는 00)

전체 연결 목록은 `figma-export.json`의 `flows`에 있어요.

---

## 8. 구현 순서 제안

1. **기반**: `tokens.css`를 index.html에 넣고, 밝은 테마 규칙을 정리해요. 3열 골격과 사이드바 접기를 만들어요.
   - 확인: 기존 화면이 깨지지 않고, 테스트가 통과해야 해요.
2. **공통 컴포넌트 CSS**: `.btn`, `.icon-btn`, `.badge`, `.seg`, `.field`, `.check`, `.choice`, `.banner`, `.list-row`, `.plan-step`, `.agent-card` 등을 만들어요. 이름은 자유예요.
3. **실행 전 화면**: 00, 00-B, 00-D, 01, 01-B, 00-C
4. **채팅 열**: 01-C, 02, 02-B, 02-C, 02-D의 채팅 부분과 계획 워크스페이스
5. **활동 워크스페이스**: 03, 03-C 서랍, 03-I 배너
6. **로그 탭**: 03-D~H, 04
7. **최종 승인과 보고서**: 05, 05-B, 05-C, 05-D, 06
8. **중단 화면**: E1, E2

**단계마다 확인할 것**
- `node --test tests/office/test_frontend_flow.js`
- `pytest tests/office`
- 브라우저 1440×1000에서 `screens/<코드>.png`와 나란히 놓고 비교해요. 간격, 글자 크기, 색이 맞는지 봐요.
- 모의 실행으로 상태를 하나씩 바꿔 가며 확인해요. 실제 API는 부르지 않아요.

---

## 9. 시안에 없거나 결정이 필요한 것

| 항목 | 지금 상태 | 제안 |
|---|---|---|
| 채팅 말풍선 이름 "AI 리더" | AGENTS.md 규칙과 맞지 않을 수 있어요 | 팀이 정할 때까지 `JJAIYA`로 표시해요 |
| A1, A2 로그인·회원가입 | office에는 인증이 없어요 | 이번 범위에서 빼요 |
| 컴포저 전송 | 받는 AI를 고르는 칸이 없어요 | 모양만 만들고 전송은 막아요 |
| 설정 저장 | 저장할 서버 API가 없어요 | 브라우저에만 저장해요 |
| 실행 방식(모의/실제) 연결 | AGENTS.md는 실제 API 호출을 "사용자가 명시한 실행에서만" 하라고 해요. 브라우저에 저장된 설정이 다음 실행들을 계속 실제로 돌리는 건 이 기준에 맞지 않아요 | 이번 작업에서는 연결하지 않아요. 나중에 연결할 때는 실행마다 고르고, 시작 직전에 한 번 더 확인받는 방식으로 따로 만들어요 |
| 마우스 올림·포커스·비활성 | 시안에 없어요 | 5장 규칙을 따라요 |
| 화면 폭 대응 | 1440 고정 시안이에요 | 4장 제안을 따라요 |
| 워크스페이스 닫힌 상태 | 시안에 없어요 | 4장 제안을 따라요 |
| "예시 데이터" 배지 | 시안의 모든 실행 화면 오른쪽 위에 있어요 | 모의·재생 데이터일 때만 보여요. 실제 실행에서는 숨겨요 |
| 빈 상태 | 탭마다 비어 있을 때 화면은 없어요 | 가운데에 muted 안내 한 줄 + 필요하면 보조 버튼 |

---

## 10. 구현하면서 정한 것 (2026-12-13)

`frontend/office`에 적용하면서(커밋 `2034ceb`(1단계) ~ `47b57e7`(8단계)) 시안과 다르게 하거나 새로 정한 내용이에요. 다음에 시안을 고칠 때 이 표를 기준으로 맞춰 주세요.

| 항목 | 정한 내용 |
|---|---|
| 채팅 말풍선 이름 | `app.js`의 상수 `AGENT_VOICE_NAME = 'JJAIYA'` 하나로 표시해요. 첫 화면 소개 문구와 계획 단계 이름도 이 상수를 써요. **최종 이름은 팀이 정해야 해요** |
| 실행 방식 | 01 분석 조건 화면에 "실행 방식"(모의/실제) 선택을 더했어요. 실행마다 사람이 고르고, 고른 값이 실행 요청의 `mode`가 돼요. 실제 실행을 고르면 비용 안내(경고색)가 나오고 버튼이 "조건 확정하고 실제 실행 시작"으로 바뀌어요. 서버가 `--allow-live`가 아니면 실제 실행은 비활성이에요. 만들기 직전에 서버를 다시 확인해서, 화면에 보이던 방식과 다르면 만들지 않고 다시 누르게 해요 |
| 반장별 모델 | 설정(00-C)의 실행 모드 아래에 다섯 반장(계획·재무 조사·문서 조사·독립 검증·보고서 작성)의 모델 선택(2열 select)을 더했어요. 처음 기본값은 DeepSeek·Claude·Claude·DeepSeek·Claude예요. 선택지는 `GET /api/office/models`(configs/models.yaml의 gpt6·claude·gemini·deepseek)에서 오고, API 키는 값 없이 준비 여부만 받아요. 저장은 브라우저(settings.agentModels)에 하고, 실제 실행 요청에만 `agent_models`로 보내요. 키가 없는 모델이 골라져 있으면 설정에 경고색 안내가 나오고 실제 실행을 시작하지 않아요 |
| 승인 결과를 모를 때 (02-D, 05-D) | "서버에서 다시 확인"만 보여요. 02-D는 계획 승인·수정 요청을 숨기고 `reject-plan`도 비활성이에요. 05-D는 최종 승인·보완 요청과 비차단 이슈 확인 체크를 숨기고 "보완 요청 보내기"도 비활성이에요. 결과를 모르는 동안에는 결정 요청을 보내지 않아요 |
| 반려·보완 요청 뒤 | 서버 상태가 `planning`·`needs_revision`인 걸 확인한 뒤 `/advance`를 한 번 불러요. 실패하거나, 새로고침했을 때 반려 뒤 진행 기록이 없으면 "다시 작성 시작" 카드가 나와요. 이 카드는 결정을 다시 보내지 않아요. 예외로, 결정 요청이 실패했다가 나중에 저장된 것으로 확인되면 `/advance`를 자동으로 부르지 않아요. 반려 기록을 불러온 뒤 "다시 작성 시작" 카드로 이어져요 |
| 모의 실행 배너 | "실제 자료 조사나 모델 응답이 아니에요" 문장은 빼면 안 돼요. 테스트로 확인해요 |
| 활동 탭 | KPI, 조직도, 이벤트 기록만 둬요. 실행 로그는 로그 › 전체 기록, 검증 지점과 Guard 요약은 가드 검증 탭, 현재 단계 상세와 업무 전달 표시는 로그 › 조직·이벤트 맨 위에 있어요 |
| 01-C 문구 | 근거 없는 "보통 1분 안에 끝나요"를 빼고 "계획 수립 중이에요"로 바꿨어요 |
| 컴포저 | 모양만 있고 비활성이에요 (받는 AI를 고르는 방식이 정해지지 않았어요) |
| 05 검토 카드 | 03 시안의 [보고서 보기][승인하기] 대신 "보고서 보기" 줄 아래 [보완 요청][최종 승인]을 뒀어요. 최종 승인은 보고서 초안을 열어 보기 전에는 비활성이에요 |
| 06 완료 카드 | "PDF 받기"와 "보고서 열기"로 했어요. 보고서 탭 헤더에도 "PDF 받기" 아이콘 버튼이 있어요. PDF는 서버가 저장된 Markdown을 Chrome 헤드리스로 인쇄해 만들어요(`GET /api/office/runs/{id}/report.pdf`, `fin_research/report_pdf.py`). Markdown 원본은 실행 폴더에 저장만 하고 화면에서 내려받지 않아요. 공유 기능이 없어서 "보고서 공유"는 뺐어요 |
| 보고서 탭 | 보고서 초안이나 최종본이 있을 때만 열려요 |
| E1, E2 | 배너 본문은 서버가 저장한 오류 메시지와 차단 이슈 코드예요. "다시 시작"은 같은 조건을 채운 01을 열고, 새 실행은 사람이 직접 시작해요 |
| 사이드바 점 | 진행 중은 노랑, 멈춤은 빨강, 완료는 점 없음이에요 |
| 설정 창 | 계정 영역에서 로그아웃과 이메일을 뺐어요. 알림 항목에는 "준비 중" 안내를 달았어요 |
| 모양만 있는 버튼 | 사이드바의 검색·자료함, 채팅 헤더의 "더 보기"는 모양만 있고 "준비 중"이에요 |
| 활동 제목과 KPI | 실행 중에는 기존 단계 제목("보고서 작성·검증" 등, 테스트 대상)을 그대로 써요. E1은 "실행이 중단됐어요", E2는 "실행 한도에 도달했어요"로 바뀌고, KPI도 완료한 단계·차단 이슈·재시도로 바뀌어요 |
| 시안과 다르게 둔 것 | 조직도 상태는 `data-tile` 속성으로 표시해요. 재생 이전·다음 버튼도 남겼어요. 보고서 본문은 기존 마크다운 렌더러로 그려서 시안의 번호 섹션·S1 칩 배치와 달라요 |

**아직 팀이 정해야 하는 것**
- 채팅 말풍선의 최종 이름
- 컴포저를 어느 AI에게 보낼지, 그리고 연결할지
- A1·A2(로그인·회원가입)를 React 앱에 적용할지
- 보고서 본문을 시안처럼 번호 섹션과 근거 칩 형태로 바꿀지
