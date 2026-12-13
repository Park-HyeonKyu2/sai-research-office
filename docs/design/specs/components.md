# 컴포넌트 규격

스크린샷: `../components/*.png`

표기: `row/col` = flex 방향, `gap`, `pad 위 오른 아래 왼`, `justify/align` = 주축/교차축 정렬, `w:/h:` fix=고정 · hug=내용 맞춤 · fill=남는 공간 채움, `⟨컴포넌트 · 변형⟩ {속성}` = 컴포넌트 인스턴스(규격은 specs/components.md), 텍스트의 `.t-*` = tokens.css 글자 스타일 클래스. 색은 모두 tokens.css 변수예요.


## Button

Primary: 핵심 행동 1개에만. Secondary: 보조 행동. Ghost: 텍스트 수준 행동.

속성: `Label` (TEXT, 기본 "승인하기"), `Variant` (VARIANT: Primary/Secondary/Ghost/Danger, 기본 "Primary"), `Size` (VARIANT: Large/Medium, 기본 "Large")

```text
component "Variant=Primary, Size=Large" 95×48 | row gap 0 pad 0 20 0 20 justify:center align:center | radius 14 | bg var(--color-accent-yellow)
  text "Label" 55×24 | w:hug h:hug | color var(--color-text-on-accent) | .t-body-15-medium "승인하기"
component "Variant=Primary, Size=Medium" 80×36 | row gap 0 pad 0 16 0 16 justify:center align:center | radius 10 | bg var(--color-accent-yellow)
  text "Label" 48×20 | w:hug h:hug | color var(--color-text-on-accent) | .t-label-13-medium "승인하기"
component "Variant=Secondary, Size=Large" 95×48 | row gap 0 pad 0 20 0 20 justify:center align:center | radius 14 | bg var(--color-bg-raised)
  text "Label" 55×24 | w:hug h:hug | color var(--color-text-primary) | .t-body-15-medium "승인하기"
component "Variant=Secondary, Size=Medium" 80×36 | row gap 0 pad 0 16 0 16 justify:center align:center | radius 10 | bg var(--color-bg-raised)
  text "Label" 48×20 | w:hug h:hug | color var(--color-text-primary) | .t-label-13-medium "승인하기"
component "Variant=Ghost, Size=Large" 95×48 | row gap 0 pad 0 20 0 20 justify:center align:center | radius 14
  text "Label" 55×24 | w:hug h:hug | color var(--color-text-secondary) | .t-body-15-medium "승인하기"
component "Variant=Ghost, Size=Medium" 80×36 | row gap 0 pad 0 16 0 16 justify:center align:center | radius 10
  text "Label" 48×20 | w:hug h:hug | color var(--color-text-secondary) | .t-label-13-medium "승인하기"
component "Variant=Danger, Size=Large" 95×48 | row gap 0 pad 0 20 0 20 justify:center align:center | radius 14 | bg var(--color-status-danger-soft)
  text "Label" 55×24 | w:hug h:hug | color var(--color-status-danger) | .t-body-15-medium "승인하기"
component "Variant=Danger, Size=Medium" 80×36 | row gap 0 pad 0 16 0 16 justify:center align:center | radius 10 | bg var(--color-status-danger-soft)
  text "Label" 48×20 | w:hug h:hug | color var(--color-status-danger) | .t-label-13-medium "승인하기"
```


## Icon Button

아이콘만 있는 버튼. Icon 속성으로 아이콘 교체.

속성: `Icon` (INSTANCE_SWAP, 기본 "Icon / more"), `Style` (VARIANT: Ghost/Filled, 기본 "Ghost"), `Size` (VARIANT: 36/32, 기본 "36")

```text
component "Style=Ghost, Size=36" 36×36 | row gap 0 justify:center align:center | radius 10
  instance "Icon" 18×18 | w:fix h:fix | ⟨Icon / more⟩ {}
component "Style=Ghost, Size=32" 32×32 | row gap 0 justify:center align:center | radius 8
  instance "Icon" 16×16 | w:fix h:fix | ⟨Icon / more⟩ {}
component "Style=Filled, Size=36" 36×36 | row gap 0 justify:center align:center | radius 10 | bg var(--color-bg-elevated)
  instance "Icon" 18×18 | w:fix h:fix | ⟨Icon / more⟩ {}
component "Style=Filled, Size=32" 32×32 | row gap 0 justify:center align:center | radius 8 | bg var(--color-bg-elevated)
  instance "Icon" 16×16 | w:fix h:fix | ⟨Icon / more⟩ {}
```


## Badge

상태 표시. 노랑은 진행 중·핵심 상태에만.

속성: `Label` (TEXT, 기본 "진행 중"), `Dot` (BOOLEAN, 기본 true), `Tone` (VARIANT: Accent/Success/Warning/Danger/Neutral, 기본 "Accent")

```text
component "Tone=Accent" 68×24 | row gap 6 pad 3 10 3 10 justify:center align:center | radius 999 | bg var(--color-accent-yellow-tint)
  ellipse "Dot" 6×6 | w:fix h:fix | bg var(--color-accent-yellow)
  text "Badge Label" 36×18 | w:hug h:hug | color var(--color-accent-yellow) | .t-caption-12-medium "진행 중"
component "Tone=Success" 68×24 | row gap 6 pad 3 10 3 10 justify:center align:center | radius 999 | bg var(--color-status-success-soft)
  ellipse "Dot" 6×6 | w:fix h:fix | bg var(--color-status-success)
  text "Badge Label" 36×18 | w:hug h:hug | color var(--color-status-success) | .t-caption-12-medium "진행 중"
component "Tone=Warning" 68×24 | row gap 6 pad 3 10 3 10 justify:center align:center | radius 999 | bg var(--color-status-warning-soft)
  ellipse "Dot" 6×6 | w:fix h:fix | bg var(--color-status-warning)
  text "Badge Label" 36×18 | w:hug h:hug | color var(--color-status-warning) | .t-caption-12-medium "진행 중"
component "Tone=Danger" 68×24 | row gap 6 pad 3 10 3 10 justify:center align:center | radius 999 | bg var(--color-status-danger-soft)
  ellipse "Dot" 6×6 | w:fix h:fix | bg var(--color-status-danger)
  text "Badge Label" 36×18 | w:hug h:hug | color var(--color-status-danger) | .t-caption-12-medium "진행 중"
component "Tone=Neutral" 68×24 | row gap 6 pad 3 10 3 10 justify:center align:center | radius 999 | bg var(--color-border-faint)
  ellipse "Dot" 6×6 | w:fix h:fix | bg var(--color-text-secondary)
  text "Badge Label" 36×18 | w:hug h:hug | color var(--color-text-secondary) | .t-caption-12-medium "진행 중"
```


## Segmented / Item

세그먼트 컨트롤 항목. 컨테이너(패널색, r12, 4px 패딩) 안에 나란히 배치.

속성: `Label` (TEXT, 기본 "활동"), `State` (VARIANT: Active/Default, 기본 "Active")

```text
component "State=Active" 52×32 | row gap 0 pad 0 14 0 14 justify:start align:center | radius 8 | bg var(--color-bg-raised)
  text "Tab Label" 24×20 | w:hug h:hug | color var(--color-text-primary) | .t-label-13-medium "활동"
component "State=Default" 52×32 | row gap 0 pad 0 14 0 14 justify:start align:center | radius 8
  text "Tab Label" 24×20 | w:hug h:hug | color var(--color-text-muted) | .t-label-13-medium "활동"
```


## Chat / User Message

사용자 메시지. 짧은 문장은 인스턴스의 Message 텍스트를 Auto width로 바꿔 사용.

속성: `Message` (TEXT, 기본 "서진시스템 2025년 연결 기준 재무제표를\n분석해서 보고서로 정리해줘")

```text
component "Chat / User Message" 392×72 | row gap 0 justify:end align:start
  frame "Bubble" 308×72 | w:hug h:hug | col gap 0 pad 12 16 12 16 justify:start align:start | radius 20/20/6/20 | bg var(--color-bg-raised)
    text "Message" 276×48 | w:fix h:hug | color var(--color-text-primary) | .t-body-15-regular "서진시스템 2025년 연결 기준 재무제표를\n분석해서 보고서로 정리해줘"
```


## Chat / Agent Header

에이전트(AI 리더) 메시지 머리글: 아바타 · 이름 · 시간.

속성: `Name` (TEXT, 기본 "AI 리더"), `Time` (TEXT, 기본 "오후 04:42")

```text
component "Chat / Agent Header" 147×28 | row gap 8 justify:start align:center
  frame "Avatar" 28×28 | w:fix h:fix | row gap 0 justify:center align:center | radius 9 | bg var(--color-accent-yellow)
    text "J" 8×22 | w:hug h:hug | color var(--color-text-on-accent) | .t-body-14-bold "J"
  text "Name" 43×22 | w:hug h:hug | color var(--color-text-primary) | .t-body-14-bold "AI 리더"
  text "Time" 60×16 | w:hug h:hug | color var(--color-text-muted) | .t-number-12-medium "오후 04:42"
```


## Chat / Composer

채팅 입력창. 첫 화면에서는 너비를 늘려 사용.

속성: `Placeholder` (TEXT, 기본 "에이전트에게 지시하거나 질문해 보세요")

```text
component "Chat / Composer" 392×106 | col gap 16 pad 16 12 12 16 justify:start align:start | radius 20 | bg var(--color-bg-elevated) | border 1px var(--color-border-faint) (inside)
  text "Placeholder" 362×24 | w:fill h:hug | color var(--color-text-muted) | .t-body-15-regular "에이전트에게 지시하거나 질문해 보세요"
  frame "Actions" 362×36 | w:fill h:hug | row gap 0 justify:between align:center
    frame "Left" 125×32 | w:hug h:hug | row gap 8 justify:start align:center
      instance "Attach button" 32×32 | w:fix h:fix | row gap 0 justify:center align:center | radius 8 | ⟨Icon Button · Style=Ghost, Size=32⟩ {"Icon": "Icon / paperclip", "Style": "Ghost", "Size": "32"}
      frame "Approval toggle" 85×28 | w:hug h:hug | row gap 6 pad 5 10 5 8 justify:start align:center | radius 999 | bg var(--color-bg-raised)
        instance "Icon" 14×14 | w:fix h:fix | ⟨Icon / shield-check⟩ {}
        text "사람 승인" 47×18 | w:hug h:hug | color var(--color-text-secondary) | .t-caption-12-medium "사람 승인"
    frame "Send button" 36×36 | w:fix h:fix | row gap 0 justify:center align:center | radius 999 | bg var(--color-accent-yellow)
      instance "Icon" 18×18 | w:fix h:fix | ⟨Icon / arrow-up⟩ {}
```


## Evidence Row

보고서 근거 자료 행 (S1~S4).

속성: `Id` (TEXT, 기본 "S1"), `Name` (TEXT, 기본 "재무제표 원문"), `Meta` (TEXT, 기본 "표 · 재무 수치")

```text
component "Evidence Row" 400×62 | row gap 12 pad 10 0 10 0 justify:start align:center
  frame "Source chip" 32×32 | w:fix h:fix | row gap 0 justify:center align:center | radius 10 | bg var(--color-accent-yellow-tint)
    text "Evidence Id" 13×14 | w:hug h:hug | color var(--color-accent-yellow) | .t-number-11-semibold "S1"
  frame "Text" 328×42 | w:fill h:hug | col gap 2 justify:start align:start
    text "Evidence Name" 80×22 | w:hug h:hug | color var(--color-text-primary) | .t-body-14-medium "재무제표 원문"
    text "Evidence Meta" 70×18 | w:hug h:hug | color var(--color-text-muted) | .t-caption-12-regular "표 · 재무 수치"
  instance "Icon" 16×16 | w:fix h:fix | ⟨Icon / chevron-right⟩ {}
```


## List Row

실행 로그·검증 이력 목록 행. Icon 속성은 Neutral에서만 쓰고, 상태 톤(Success/Danger/Warning)은 아이콘이 고정돼요.

속성: `Title` (TEXT, 기본 "보고서 초안 제출"), `Meta` (TEXT, 기본 "작성팀 부서장 → AI 리더"), `Trail` (TEXT, 기본 "04:50"), `Icon` (INSTANCE_SWAP, 기본 "Icon / users"), `Tone` (VARIANT: Neutral/Success/Danger/Warning, 기본 "Neutral")

```text
component "Tone=Neutral" 392×62 | row gap 12 pad 10 0 10 0 justify:start align:center
  frame "Leading" 32×32 | w:fix h:fix | row gap 0 justify:center align:center | radius 999 | bg var(--color-bg-raised)
    instance "Icon" 16×16 | w:fix h:fix | ⟨Icon / users⟩ {}
  frame "Text" 301×42 | w:fill h:hug | col gap 2 justify:start align:start
    text "Title" 96×22 | w:hug h:hug | color var(--color-text-primary) | .t-body-14-medium "보고서 초안 제출"
    text "Meta" 122×18 | w:hug h:hug | color var(--color-text-muted) | .t-caption-12-regular "작성팀 부서장 → AI 리더"
  text "Trail" 35×16 | w:hug h:hug | color var(--color-text-muted) | .t-number-12-medium "04:50"
component "Tone=Success" 392×62 | row gap 12 pad 10 0 10 0 justify:start align:center
  frame "Leading" 32×32 | w:fix h:fix | row gap 0 justify:center align:center | radius 999 | bg var(--color-status-success-soft)
    instance "Icon" 16×16 | w:fix h:fix | ⟨Icon / check⟩ {}
  frame "Text" 301×42 | w:fill h:hug | col gap 2 justify:start align:start
    text "Title" 96×22 | w:hug h:hug | color var(--color-text-primary) | .t-body-14-medium "보고서 초안 제출"
    text "Meta" 122×18 | w:hug h:hug | color var(--color-text-muted) | .t-caption-12-regular "작성팀 부서장 → AI 리더"
  text "Trail" 35×16 | w:hug h:hug | color var(--color-text-muted) | .t-number-12-medium "04:50"
component "Tone=Danger" 392×62 | row gap 12 pad 10 0 10 0 justify:start align:center
  frame "Leading" 32×32 | w:fix h:fix | row gap 0 justify:center align:center | radius 999 | bg var(--color-status-danger-soft)
    instance "Icon" 16×16 | w:fix h:fix | ⟨Icon / x⟩ {}
  frame "Text" 301×42 | w:fill h:hug | col gap 2 justify:start align:start
    text "Title" 96×22 | w:hug h:hug | color var(--color-text-primary) | .t-body-14-medium "보고서 초안 제출"
    text "Meta" 122×18 | w:hug h:hug | color var(--color-text-muted) | .t-caption-12-regular "작성팀 부서장 → AI 리더"
  text "Trail" 35×16 | w:hug h:hug | color var(--color-text-muted) | .t-number-12-medium "04:50"
component "Tone=Warning" 392×62 | row gap 12 pad 10 0 10 0 justify:start align:center
  frame "Leading" 32×32 | w:fix h:fix | row gap 0 justify:center align:center | radius 999 | bg var(--color-status-warning-soft)
    instance "Icon" 16×16 | w:fix h:fix | ⟨Icon / alert⟩ {}
  frame "Text" 301×42 | w:fill h:hug | col gap 2 justify:start align:start
    text "Title" 96×22 | w:hug h:hug | color var(--color-text-primary) | .t-body-14-medium "보고서 초안 제출"
    text "Meta" 122×18 | w:hug h:hug | color var(--color-text-muted) | .t-caption-12-regular "작성팀 부서장 → AI 리더"
  text "Trail" 35×16 | w:hug h:hug | color var(--color-text-muted) | .t-number-12-medium "04:50"
```


## Plan Step

실행 계획 단계. Done/Current/Waiting.

속성: `Number` (TEXT, 기본 "1"), `Title` (TEXT, 기본 "전체 회의"), `Meta` (TEXT, 기본 "B가 업무 범위를 정리해요"), `State` (VARIANT: Done/Current/Waiting, 기본 "Done")

```text
component "State=Done" 392×62 | row gap 12 pad 10 0 10 0 justify:start align:center
  frame "Index" 28×28 | w:fix h:fix | row gap 0 justify:center align:center | radius 999 | bg var(--color-status-success-soft)
    instance "Icon" 14×14 | w:fix h:fix | ⟨Icon / check⟩ {}
  frame "Text" 352×42 | w:fill h:hug | col gap 2 justify:start align:start
    text "Title" 55×22 | w:hug h:hug | color var(--color-text-primary) | .t-body-14-medium "전체 회의"
    text "Meta" 127×18 | w:hug h:hug | color var(--color-text-muted) | .t-caption-12-regular "B가 업무 범위를 정리해요"
component "State=Current" 392×62 | row gap 12 pad 10 0 10 0 justify:start align:center
  frame "Index" 28×28 | w:fix h:fix | row gap 0 justify:center align:center | radius 999 | bg var(--color-accent-yellow)
    text "Number" 6×16 | w:hug h:hug | color var(--color-text-on-accent) | .t-number-12-medium "1"
  frame "Text" 352×42 | w:fill h:hug | col gap 2 justify:start align:start
    text "Title" 55×22 | w:hug h:hug | color var(--color-text-primary) | .t-body-14-medium "전체 회의"
    text "Meta" 127×18 | w:hug h:hug | color var(--color-text-muted) | .t-caption-12-regular "B가 업무 범위를 정리해요"
component "State=Waiting" 392×62 | row gap 12 pad 10 0 10 0 justify:start align:center
  frame "Index" 28×28 | w:fix h:fix | row gap 0 justify:center align:center | radius 999 | bg var(--color-bg-raised)
    text "Number" 6×16 | w:hug h:hug | color var(--color-text-muted) | .t-number-12-medium "1"
  frame "Text" 352×42 | w:fill h:hug | col gap 2 justify:start align:start
    text "Title" 55×22 | w:hug h:hug | color var(--color-text-secondary) | .t-body-14-medium "전체 회의"
    text "Meta" 127×18 | w:hug h:hug | color var(--color-text-muted) | .t-caption-12-regular "B가 업무 범위를 정리해요"
```


## Agent Card

에이전트 조직도 카드. 상태는 Status 변형으로만 바꾸고 색을 직접 덮어쓰지 않음.

속성: `Initial` (TEXT, 기본 "B"), `Name` (TEXT, 기본 "계획 반장"), `Status` (TEXT, 기본 "완료"), `Task` (TEXT, 기본 "요청 조사 계획과 업무 범위 정리"), `Status` (VARIANT: Done/Active/Approval/Waiting/Blocked, 기본 "Done")

```text
component "Status=Done" 154×138 | col gap 12 pad 16 14 16 14 justify:start align:start | radius 16 | bg var(--color-bg-elevated)
  frame "Top" 126×32 | w:fill h:hug | row gap 0 justify:between align:center
    frame "Avatar" 32×32 | w:fix h:fix | row gap 0 justify:center align:center | radius 999 | bg var(--color-status-success-soft)
      text "Initial" 10×22 | w:hug h:hug | color var(--color-status-success) | .t-body-14-bold "B"
    frame "Status chip" 37×20 | w:hug h:hug | row gap 0 pad 2 8 2 8 justify:start align:center | radius 999 | bg var(--color-status-success-soft)
      text "Status" 21×16 | w:hug h:hug | color var(--color-status-success) | .t-caption-11-medium "완료"
  frame "Text" 126×62 | w:fill h:hug | col gap 4 justify:start align:start
    text "Name" 126×22 | w:fill h:hug | color var(--color-text-primary) | .t-body-14-bold "계획 반장"
    text "Task" 126×36 | w:fill h:hug | color var(--color-text-muted) | .t-caption-12-regular "요청 조사 계획과 업무 범위 정리"
component "Status=Active" 154×141 | col gap 12 pad 16 14 16 14 justify:start align:start | radius 16 | bg var(--color-bg-elevated) | border 1.5px var(--color-accent-yellow) (inside)
  frame "Top" 123×32 | w:fill h:hug | row gap 0 justify:between align:center
    frame "Avatar" 32×32 | w:fix h:fix | row gap 0 justify:center align:center | radius 999 | bg var(--color-accent-yellow-tint)
      text "Initial" 10×22 | w:hug h:hug | color var(--color-accent-yellow) | .t-body-14-bold "B"
    frame "Status chip" 37×20 | w:hug h:hug | row gap 0 pad 2 8 2 8 justify:start align:center | radius 999 | bg var(--color-accent-yellow-tint)
      text "Status" 21×16 | w:hug h:hug | color var(--color-accent-yellow) | .t-caption-11-medium "완료"
  frame "Text" 123×62 | w:fill h:hug | col gap 4 justify:start align:start
    text "Name" 123×22 | w:fill h:hug | color var(--color-text-primary) | .t-body-14-bold "계획 반장"
    text "Task" 123×36 | w:fill h:hug | color var(--color-text-muted) | .t-caption-12-regular "요청 조사 계획과 업무 범위 정리"
component "Status=Approval" 154×138 | col gap 12 pad 16 14 16 14 justify:start align:start | radius 16 | bg var(--color-bg-elevated)
  frame "Top" 126×32 | w:fill h:hug | row gap 0 justify:between align:center
    frame "Avatar" 32×32 | w:fix h:fix | row gap 0 justify:center align:center | radius 999 | bg var(--color-status-warning-soft)
      text "Initial" 10×22 | w:hug h:hug | color var(--color-status-warning) | .t-body-14-bold "B"
    frame "Status chip" 37×20 | w:hug h:hug | row gap 0 pad 2 8 2 8 justify:start align:center | radius 999 | bg var(--color-status-warning-soft)
      text "Status" 21×16 | w:hug h:hug | color var(--color-status-warning) | .t-caption-11-medium "완료"
  frame "Text" 126×62 | w:fill h:hug | col gap 4 justify:start align:start
    text "Name" 126×22 | w:fill h:hug | color var(--color-text-primary) | .t-body-14-bold "계획 반장"
    text "Task" 126×36 | w:fill h:hug | color var(--color-text-muted) | .t-caption-12-regular "요청 조사 계획과 업무 범위 정리"
component "Status=Waiting" 154×138 | col gap 12 pad 16 14 16 14 justify:start align:start | radius 16 | bg var(--color-bg-elevated)
  frame "Top" 126×32 | w:fill h:hug | row gap 0 justify:between align:center
    frame "Avatar" 32×32 | w:fix h:fix | row gap 0 justify:center align:center | radius 999 | bg var(--color-border-faint)
      text "Initial" 10×22 | w:hug h:hug | color var(--color-text-muted) | .t-body-14-bold "B"
    frame "Status chip" 37×20 | w:hug h:hug | row gap 0 pad 2 8 2 8 justify:start align:center | radius 999 | bg var(--color-border-faint)
      text "Status" 21×16 | w:hug h:hug | color var(--color-text-muted) | .t-caption-11-medium "완료"
  frame "Text" 126×62 | w:fill h:hug | col gap 4 justify:start align:start
    text "Name" 126×22 | w:fill h:hug | color var(--color-text-primary) | .t-body-14-bold "계획 반장"
    text "Task" 126×36 | w:fill h:hug | color var(--color-text-muted) | .t-caption-12-regular "요청 조사 계획과 업무 범위 정리"
component "Status=Blocked" 154×141 | col gap 12 pad 16 14 16 14 justify:start align:start | radius 16 | bg var(--color-bg-elevated) | border 1.5px var(--color-status-danger) (inside)
  frame "Top" 123×32 | w:fill h:hug | row gap 0 justify:between align:center
    frame "Avatar" 32×32 | w:fix h:fix | row gap 0 justify:center align:center | radius 999 | bg var(--color-status-danger-soft)
      text "Initial" 10×22 | w:hug h:hug | color var(--color-status-danger) | .t-body-14-bold "B"
    frame "Status chip" 37×20 | w:hug h:hug | row gap 0 pad 2 8 2 8 justify:start align:center | radius 999 | bg var(--color-status-danger-soft)
      text "Status" 21×16 | w:hug h:hug | color var(--color-status-danger) | .t-caption-11-medium "완료"
  frame "Text" 123×62 | w:fill h:hug | col gap 4 justify:start align:start
    text "Name" 123×22 | w:fill h:hug | color var(--color-text-primary) | .t-body-14-bold "계획 반장"
    text "Task" 123×36 | w:fill h:hug | color var(--color-text-muted) | .t-caption-12-regular "요청 조사 계획과 업무 범위 정리"
```


## Sidebar

접기/펼치기 사이드바. 접기 버튼(⌘\)을 누르면 Collapsed 변형으로 바뀌고 작업 공간이 넓어짐.

속성: `Show history` (BOOLEAN, 기본 true), `Show empty` (BOOLEAN, 기본 false), `State` (VARIANT: Expanded/Collapsed, 기본 "Expanded")

```text
component "State=Expanded" 248×1000 | col gap 4 pad 12 12 12 12 justify:start align:start | bg var(--color-bg-sidebar) | border 0/1/0/0px var(--color-border-faint) (inside)
  frame "Header" 223×44 | w:fill h:hug | row gap 0 pad 0 0 12 6 justify:between align:center
    frame "Brand" 88×28 | w:hug h:hug | row gap 8 justify:start align:center
      frame "Brand mark" 28×28 | w:fix h:fix | row gap 0 justify:center align:center | radius 8 | bg var(--color-accent-yellow)
        text "J" 8×22 | w:hug h:hug | color var(--color-text-on-accent) | .t-body-14-bold "J"
      text "JJAIYA" 52×24 | w:hug h:hug | color var(--color-text-primary) | .t-headline-16-bold "JJAIYA"
    instance "Collapse button" 32×32 | w:fix h:fix | row gap 0 justify:center align:center | radius 8 | ⟨Icon Button · Style=Ghost, Size=32⟩ {"Icon": "Icon / panel-left-close", "Style": "Ghost", "Size": "32"}
  frame "New chat" 223×40 | w:fill h:fix | row gap 12 pad 0 12 0 12 justify:start align:center | radius 10 | bg var(--color-bg-elevated)
    instance "Icon" 18×18 | w:fix h:fix | ⟨Icon / plus⟩ {}
    text "Label" 137×22 | w:fill h:hug | color var(--color-text-primary) | .t-body-14-medium "새 채팅"
    text "⌘K" 20×16 | w:hug h:hug | color var(--color-text-muted) | .t-number-12-medium "⌘K"
  frame "Spacer" 10×6 | w:fix h:fix | col gap 0 justify:start align:start
  frame "Nav · 검색" 223×36 | w:fill h:fix | row gap 12 pad 0 12 0 12 justify:start align:center | radius 10
    instance "Icon" 18×18 | w:fix h:fix | ⟨Icon / search⟩ {}
    text "Label" 169×22 | w:fill h:hug | color var(--color-text-secondary) | .t-body-14-regular "검색"
  frame "Nav · 자료함" 223×36 | w:fill h:fix | row gap 12 pad 0 12 0 12 justify:start align:center | radius 10
    instance "Icon" 18×18 | w:fix h:fix | ⟨Icon / folder⟩ {}
    text "Label" 169×22 | w:fill h:hug | color var(--color-text-secondary) | .t-body-14-regular "자료함"
  frame "Section" 59×44 | w:hug h:hug | row gap 0 pad 20 0 6 12 justify:start align:start
    text "최근 채팅" 47×18 | w:hug h:hug | color var(--color-text-muted) | .t-caption-12-medium "최근 채팅"
  frame "History 1" 223×36 | w:fill h:fix | row gap 12 pad 0 12 0 12 justify:start align:center | radius 10 | bg var(--color-bg-elevated)
    text "Label" 181×22 | w:fill h:hug | color var(--color-text-primary) | .t-body-14-regular "서진시스템 2025 연결 재무 분석"
    ellipse "Status dot" 6×6 | w:fix h:fix | bg var(--color-accent-yellow)
  frame "History 2" 223×36 | w:fill h:fix | row gap 12 pad 0 12 0 12 justify:start align:center | radius 10
    text "Label" 199×22 | w:fill h:hug | color var(--color-text-secondary) | .t-body-14-regular "경쟁사 3분기 실적 비교"
  frame "History 3" 223×36 | w:fill h:fix | row gap 12 pad 0 12 0 12 justify:start align:center | radius 10
    text "Label" 181×22 | w:fill h:hug | color var(--color-text-secondary) | .t-body-14-regular "우발채무 공시 근거 조사"
    ellipse "Status dot" 6×6 | w:fix h:fix | bg var(--color-accent-yellow)
  frame "History 4" 223×36 | w:fill h:fix | row gap 12 pad 0 12 0 12 justify:start align:center | radius 10
    text "Label" 199×22 | w:fill h:hug | color var(--color-text-secondary) | .t-body-14-regular "2024 사업보고서 점검"
  frame "History 5" 223×36 | w:fill h:fix | row gap 12 pad 0 12 0 12 justify:start align:center | radius 10
    text "Label" 199×22 | w:fill h:hug | color var(--color-text-secondary) | .t-body-14-regular "리스크 요약 브리핑"
  frame "Empty history" 167×48 | HIDDEN | w:hug h:hug | col gap 4 pad 4 0 0 12 justify:start align:start
    text "아직 채팅 기록이 없어요" 138×22 | w:hug h:hug | color var(--color-text-secondary) | .t-body-14-regular "아직 채팅 기록이 없어요"
    text "첫 요청을 보내면 여기에 쌓여요" 155×18 | w:hug h:hug | color var(--color-text-muted) | .t-caption-12-regular "첫 요청을 보내면 여기에 쌓여요"
  frame "Fill" 223×410 | w:fill h:fill | col gap 0 justify:start align:start
  frame "Approval note" 223×82 | w:fill h:hug | row gap 12 pad 12 12 12 12 justify:start align:start | radius 12 | bg var(--color-bg-panel)
    instance "Icon" 18×18 | w:fix h:fix | ⟨Icon / shield-check⟩ {}
    frame "Text" 169×58 | w:fill h:hug | col gap 4 justify:start align:start
      text "사람 승인 기반" 169×18 | w:fill h:hug | color var(--color-text-primary) | .t-caption-12-medium "사람 승인 기반"
      text "모든 실행은 사람이 승인해야 완료돼요" 169×36 | w:fill h:hug | color var(--color-text-muted) | .t-caption-12-regular "모든 실행은 사람이 승인해야\n완료돼요"
  frame "Profile" 223×46 | w:fill h:hug | row gap 12 pad 8 0 0 8 justify:start align:center
    frame "Avatar" 28×28 | w:fix h:fix | row gap 0 justify:center align:center | radius 999 | bg var(--color-bg-raised)
      text "S" 8×18 | w:hug h:hug | color var(--color-text-primary) | .t-caption-12-medium "S"
    frame "Name" 131×38 | w:fill h:hug | col gap 0 justify:start align:start
      text "SAI Research" 79×20 | w:hug h:hug | color var(--color-text-primary) | .t-label-13-medium "SAI Research"
      text "연구 오피스" 58×18 | w:hug h:hug | color var(--color-text-muted) | .t-caption-12-regular "연구 오피스"
    instance "Settings button" 32×32 | w:fix h:fix | row gap 0 justify:center align:center | radius 8 | ⟨Icon Button · Style=Ghost, Size=32⟩ {"Icon": "Icon / settings", "Style": "Ghost", "Size": "32"}
component "State=Collapsed" 68×1000 | col gap 8 pad 12 0 16 0 justify:start align:center | bg var(--color-bg-sidebar) | border 0/1/0/0px var(--color-border-faint) (inside)
  frame "Brand mark" 28×28 | w:fix h:fix | row gap 0 justify:center align:center | radius 8 | bg var(--color-accent-yellow)
    text "J" 8×22 | w:hug h:hug | color var(--color-text-on-accent) | .t-body-14-bold "J"
  frame "Spacer" 10×8 | w:fix h:fix | col gap 0 justify:start align:start
  instance "Expand button" 36×36 | w:fix h:fix | row gap 0 justify:center align:center | radius 10 | ⟨Icon Button · Style=Ghost, Size=36⟩ {"Icon": "Icon / panel-left-open", "Style": "Ghost", "Size": "36"}
  instance "New chat button" 36×36 | w:fix h:fix | row gap 0 justify:center align:center | radius 10 | bg var(--color-bg-elevated) | ⟨Icon Button · Style=Filled, Size=36⟩ {"Icon": "Icon / plus", "Style": "Filled", "Size": "36"}
  instance "Search button" 36×36 | w:fix h:fix | row gap 0 justify:center align:center | radius 10 | ⟨Icon Button · Style=Ghost, Size=36⟩ {"Icon": "Icon / search", "Style": "Ghost", "Size": "36"}
  instance "Library button" 36×36 | w:fix h:fix | row gap 0 justify:center align:center | radius 10 | ⟨Icon Button · Style=Ghost, Size=36⟩ {"Icon": "Icon / folder", "Style": "Ghost", "Size": "36"}
  instance "History button" 36×36 | w:fix h:fix | row gap 0 justify:center align:center | radius 10 | ⟨Icon Button · Style=Ghost, Size=36⟩ {"Icon": "Icon / message", "Style": "Ghost", "Size": "36"}
  frame "Fill" 100×620 | w:hug h:fill | col gap 0 justify:start align:start
  instance "Settings button" 36×36 | w:fix h:fix | row gap 0 justify:center align:center | radius 10 | ⟨Icon Button · Style=Ghost, Size=36⟩ {"Icon": "Icon / settings", "Style": "Ghost", "Size": "36"}
  frame "Avatar" 28×28 | w:fix h:fix | row gap 0 justify:center align:center | radius 999 | bg var(--color-bg-raised)
    text "S" 8×18 | w:hug h:hug | color var(--color-text-primary) | .t-caption-12-medium "S"
```


## Input

입력 필드. 빈 값은 Value를 안내 문구로 바꾸고 색을 muted로 덮어써요. Error일 때 Show helper를 켜요.

속성: `Label` (TEXT, 기본 "이메일"), `Value` (TEXT, 기본 "name@example.com"), `Helper` (TEXT, 기본 "회사 이메일을 써도 돼요"), `Show helper` (BOOLEAN, 기본 false), `State` (VARIANT: Default/Focused/Error, 기본 "Default")

```text
component "State=Default" 360×76 | col gap 8 justify:start align:start
  text "Label" 36×20 | w:hug h:hug | color var(--color-text-secondary) | .t-label-13-medium "이메일"
  frame "Field" 360×48 | w:fill h:fix | row gap 0 pad 0 16 0 16 justify:start align:center | radius 12 | bg var(--color-bg-elevated) | border 1px var(--color-border-faint) (inside)
    text "Value" 326×24 | w:fill h:hug | color var(--color-text-primary) | .t-body-15-regular "name@example.com"
  text "Helper" 119×18 | HIDDEN | w:fix h:fix | color var(--color-text-muted) | .t-caption-12-regular "회사 이메일을 써도 돼요"
component "State=Focused" 360×76 | col gap 8 justify:start align:start
  text "Label" 36×20 | w:hug h:hug | color var(--color-text-secondary) | .t-label-13-medium "이메일"
  frame "Field" 360×48 | w:fill h:fix | row gap 0 pad 0 16 0 16 justify:start align:center | radius 12 | bg var(--color-bg-elevated) | border 1.5px var(--color-accent-yellow) (inside)
    text "Value" 325×24 | w:fill h:hug | color var(--color-text-primary) | .t-body-15-regular "name@example.com"
  text "Helper" 119×18 | HIDDEN | w:fix h:fix | color var(--color-text-muted) | .t-caption-12-regular "회사 이메일을 써도 돼요"
component "State=Error" 360×76 | col gap 8 justify:start align:start
  text "Label" 36×20 | w:hug h:hug | color var(--color-text-secondary) | .t-label-13-medium "이메일"
  frame "Field" 360×48 | w:fill h:fix | row gap 0 pad 0 16 0 16 justify:start align:center | radius 12 | bg var(--color-bg-elevated) | border 1.5px var(--color-status-danger) (inside)
    text "Value" 325×24 | w:fill h:hug | color var(--color-text-primary) | .t-body-15-regular "name@example.com"
  text "Helper" 119×18 | HIDDEN | w:fix h:fix | color var(--color-status-danger) | .t-caption-12-regular "회사 이메일을 써도 돼요"
```


## Checkbox



속성: `Label` (TEXT, 기본 "[필수] 서비스 이용약관 동의"), `Checked` (VARIANT: True/False, 기본 "True")

```text
component "Checked=True" 190×22 | row gap 10 justify:start align:start
  frame "Box" 20×20 | w:fix h:fix | row gap 0 justify:center align:center | radius 6 | bg var(--color-accent-yellow)
    instance "Icon" 14×14 | w:fix h:fix | ⟨Icon / check⟩ {}
  text "Label" 160×22 | w:hug h:hug | color var(--color-text-secondary) | .t-body-14-regular "[필수] 서비스 이용약관 동의"
component "Checked=False" 190×22 | row gap 10 justify:start align:start
  frame "Box" 20×20 | w:fix h:fix | row gap 0 justify:center align:center | radius 6 | border 1.5px var(--color-border-strong) (inside)
  text "Label" 160×22 | w:hug h:hug | color var(--color-text-secondary) | .t-body-14-regular "[필수] 서비스 이용약관 동의"
```


## Choice



속성: `Label` (TEXT, 기본 "2025년"), `Selected` (VARIANT: True/False, 기본 "True")

```text
component "Selected=True" 101×44 | row gap 8 pad 0 16 0 14 justify:start align:center | radius 12 | bg var(--color-accent-yellow-tint) | border 1px var(--color-accent-yellow) (inside)
  frame "Radio" 16×16 | w:fix h:fix | row gap 0 justify:center align:center | radius 999 | border 1.5px var(--color-accent-yellow) (inside)
    ellipse "Ellipse" 8×8 | w:fix h:fix | bg var(--color-accent-yellow)
  text "Label" 45×22 | w:hug h:hug | color var(--color-text-primary) | .t-body-14-medium "2025년"
component "Selected=False" 99×44 | row gap 8 pad 0 16 0 14 justify:start align:center | radius 12 | bg var(--color-bg-elevated)
  frame "Radio" 16×16 | w:fix h:fix | row gap 0 justify:center align:center | radius 999 | border 1.5px var(--color-border-strong) (inside)
  text "Label" 45×22 | w:hug h:hug | color var(--color-text-secondary) | .t-body-14-medium "2025년"
```


## Banner



속성: `Title` (TEXT, 기본 "모의 실행이에요"), `Body` (TEXT, 기본 "저장된 발화와 보고는 모의 데이터예요. 실제 자료 조사나 모델 응답이 아니에요."), `Tone` (VARIANT: Info/Warning/Danger, 기본 "Info")

```text
component "Tone=Info" 480×68 | row gap 12 pad 14 16 14 16 justify:start align:start | radius 14 | bg var(--color-status-info-soft)
  instance "Icon" 18×18 | w:fix h:fix | ⟨Icon / sparkles⟩ {}
  frame "Text" 418×40 | w:fill h:hug | col gap 2 justify:start align:start
    text "Title" 418×20 | w:fill h:hug | color var(--color-status-info) | .t-label-13-medium "모의 실행이에요"
    text "Body" 418×18 | w:fill h:hug | color var(--color-text-secondary) | .t-caption-12-regular "저장된 발화와 보고는 모의 데이터예요. 실제 자료 조사나 모델 응답이 아니에요."
component "Tone=Warning" 480×68 | row gap 12 pad 14 16 14 16 justify:start align:start | radius 14 | bg var(--color-status-warning-soft)
  instance "Icon" 18×18 | w:fix h:fix | ⟨Icon / alert⟩ {}
  frame "Text" 418×40 | w:fill h:hug | col gap 2 justify:start align:start
    text "Title" 418×20 | w:fill h:hug | color var(--color-status-warning) | .t-label-13-medium "모의 실행이에요"
    text "Body" 418×18 | w:fill h:hug | color var(--color-text-secondary) | .t-caption-12-regular "저장된 발화와 보고는 모의 데이터예요. 실제 자료 조사나 모델 응답이 아니에요."
component "Tone=Danger" 480×68 | row gap 12 pad 14 16 14 16 justify:start align:start | radius 14 | bg var(--color-status-danger-soft)
  instance "Icon" 18×18 | w:fix h:fix | ⟨Icon / alert⟩ {}
  frame "Text" 418×40 | w:fill h:hug | col gap 2 justify:start align:start
    text "Title" 418×20 | w:fill h:hug | color var(--color-status-danger) | .t-label-13-medium "모의 실행이에요"
    text "Body" 418×18 | w:fill h:hug | color var(--color-text-secondary) | .t-caption-12-regular "저장된 발화와 보고는 모의 데이터예요. 실제 자료 조사나 모델 응답이 아니에요."
```


## 아이콘

Lucide 아이콘(선 아이콘, stroke 2, 끝 둥글게)을 그대로 써요. 크기는 16 · 18px가 기본이에요.

`panel-left-close`, `panel-left-open`, `panel-right`, `plus`, `search`, `folder`, `settings`, `message`, `arrow-up`, `arrow-right`, `paperclip`, `shield-check`, `more`, `check`, `chevron-right`, `chevron-up`, `file-text`, `rotate-ccw`, `x`, `sparkles`, `alert`, `circle-check`, `clock`, `download`, `users`, `play`, `list`
