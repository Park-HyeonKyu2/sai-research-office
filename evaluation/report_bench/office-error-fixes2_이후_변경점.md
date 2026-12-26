# `hyeonkyu/office-error-fixes2` 이후 바뀐 것 (2026-12-12)

기준: JJAIYA의 `hyeonkyu/office-error-fixes2`(마지막 커밋 `f2ffea2` "ai gaurd 수정2"). 그 위에 커밋 2개가 쌓였다. 푸시하지 않았다.
`git diff hyeonkyu/office-error-fixes2..hyeonkyu/report-coverage-fixes`로 확인했다. 파일 11개, 154줄 추가, 3줄 삭제.

## A. JJAIYA 코드 변경

### A-1. 커밋 `cabf625` — 브랜치 `hyeonkyu/benchmark-guard-fix`
제목: 수집 단계 검증이 표준 계정 코드가 같은 계정을 잘못 막던 문제 수정

| # | 파일 | 바뀐 것 |
|---|---|---|
| 1 | `src/fin_research/evidence/models.py` | 근거 후보(`EvidenceCandidate`)에 `account_id`(표준 계정 ID, 없을 수 있음) 칸 추가. 이전엔 이 칸이 없어 조회 도구가 준 값이 모델에서 버려졌다 |
| 2 | `src/fin_research/research/multi_tool_adapter.py` | `evidence_candidate`가 근거의 `account_id`(없으면 `metadata.account_id`)를 후보에 담음 |
| 3 | `src/sai_research_office/fact_ledger.py` | `source_supports_metric`: 계정 이름이 별칭표에 없어도, 조회 도구가 표준 계정 ID로 찾은 행이면 같은 계정으로 인정. 단 그 이름이 해당 별칭의 제외 이름(`excluded_names`)이면 인정하지 않음 |
| 4 | `tests/office/test_segment_claims.py` | 시험 1개 추가: 표준 계정 ID로 찾은 '매출채권' 행이 요청한 계정을 뒷받침하는지 |

고친 증상: 덕양에너젠 실행이 수집 단계에서 `guard_failed`(`fact_source_mismatch`, "매출채권: 인용한 계정·기간이 계산 입력과 다릅니다")로 멈췄다. 조회는 표준 계정 ID(`ifrs-full_TradeAndOtherCurrentReceivables`)로 하는데 검증은 이름만 비교해서 맞는 숫자를 막았다.

### A-2. 커밋 `c6e8b90` — 브랜치 `hyeonkyu/report-coverage-fixes` (위 브랜치에서 갈라짐)
제목: 보고서에서 조사 결과가 빠지는 문제 3가지 수정

**수정 ① 작성 뒤 점검**
| # | 파일 | 바뀐 것 |
|---|---|---|
| 5 | `src/fin_research/research/note_coverage.py` (새 파일, 67줄) | 조사에서 근거를 확인한 문장이 본문에 있는지 판정하고, 빠진 문장을 섹션별로 골라냄. 판정: 문장의 숫자(연도·작은 숫자 제외, 쉼표 무시) 절반 이상이 본문에 있으면 쓴 것. 숫자가 없으면 5글자 조각 35% 이상 겹치면 쓴 것. 통과(`passed`) 못 한 문장, "확인하지 못했습니다" 문장, 20자 미만, 같은 말은 제외. 원인·계약·보증 등 단어가 든 문장과 숫자 문장을 먼저 고르고 섹션당 최대 4개 |
| 6 | `src/fin_research/research/nodes/writer.py` | 요약·결론을 쓰기 전에, 빠진 문장을 모아 "이미 쓴 글에 이어 붙일 문장"만 쓰게 하는 호출 추가(출처 번호 검사는 기존 `cited` 흐름을 그대로 탐). 결과는 해당 섹션 뒤에 덧붙이고, 경고는 `warnings`에 추가. 조건: `chunks`와 `llm`이 있고 `reader`일 때만 |
| 7 | `configs/prompts/research/writer.md` | 주제 섹션 분량 규칙을 "3~6문장"에서 "조사 결과에 출처와 함께 적힌 원인·약정·금액을 빠뜨리지 않는 데 필요한 만큼, 보통 6~12문장(수치 → 원인·배경 → 확인하지 못한 점). 같은 말을 되풀이하지 않음"으로 변경 |

**수정 ② 훑기 질문 / 수정 ③ 수집 보강**
| # | 파일 | 바뀐 것 |
|---|---|---|
| 8 | `configs/report_template.yaml` | 수익성·재무 안정성·리스크에 `sweep_questions` 각 2개 추가(현금흐름은 없음). 수익성: 경영진 분석 '개요'의 증감 원인과 부문별 이유 / 영업이익과 순이익 차이를 만든 영업외손익. 재무 안정성: 자산·부채·자본 증감 요인(자본변동표, 지배주주 몫) / 대여금·특수관계자·출자·약정(보증, 추가 출자 의무, 담보). 리스크: 재무위험관리(이자율·환율·유동성 만기표의 금융보증) / 후속사건·재작성·중요 계약 |
| 9 | `src/fin_research/research/nodes/brief.py` | `load_template`이 `sweep_questions`가 목록인지 검사. `build_brief`가 질문 목록을 `앞 2개 + 훑기 질문 + 나머지`로 재배열(중복 제거). 이전엔 훑기 질문이 없었다 |
| 10 | `tests/office/test_note_coverage.py` (새 파일) | 시험 3개: 숫자 기준 판정, 말 조각 기준 판정, 빠진 문장의 섹션별·우선순위 선택 |
| 11 | `tests/office/test_sweep_questions.py` (새 파일) | 시험 1개: 훑기 질문이 앞 2개 질문 뒤에 들어가고 중복이 없는지 |

시험: 전체 958개 통과, 20개 건너뜀(변경 전 954개 통과 + 새 시험 4개).

### 계획·실행에 미치는 영향 (코드에서 읽을 수 있는 것)
- 같은 회사 계획에 들어가는 질문이 주제당 최대 2개 늘어난다. 새 계획 13개에서 수익성 6, 재무 안정성 6, 현금흐름 4, 리스크 5개였다.
- 기존 질문 중 세 번째 이후는 훑기 질문 뒤로 밀린다. 한 라운드에 앞의 몇 개만 조사하므로 밀린 질문이 조사되지 않을 수 있다(점수가 떨어진 BQ-Q14, Q08에서 이 영향을 아직 못 가렸다).
- 작성 단계에 LLM 호출이 최대 섹션당 1번 더 생긴다.

## B. 벤치마크 폴더(JaemuJepyoEYA) 변경
브랜치 `feat/report-bench`. 커밋 `6f71cab`에 `evaluation/report_bench/`가 들어 있고, 그 뒤에 만든 것은 아직 커밋하지 않았다.

| # | 파일 | 내용 |
|---|---|---|
| 12 | `score.py` | 숫자 자동 채점(정답 `tasks.jsonl` 대비) |
| 13 | `judge.py` | AI 채점관(claude-haiku-5-5, 3번 판정의 가운데 값, 원문 문장이 본문에 그대로 있어야 점수). 문제별 실행 지정(`--runs`), 일부만 채점(`--only`) |
| 14 | `qualitative.py` | 정성 문제 표와 단계별 추적(`funnel`) |
| 15 | `qualitative.jsonl` | 정성 문제 18개, 체크리스트 78개 |
| 16 | `combo_requests/`, `direct_requests/` | 보고서 요청서 13개(모델 조합 포함), 질문 직접 풀이 요청서 5개 |
| 17 | `qualitative_grades_ai*.json` | 단계별 채점 결과(GPT 보고서, 질문 직접, 조합 보고서, 수정 후 `_fix`, `_fix_joycity`) |
| 18 | `qualitative_analysis.md` 외 | 손실 분석과 수정안, 채점 기록, README |
| 19 | 커밋 안 된 것 | `make_summary_pdf.py`, `정성문제_개선_요약.pdf/.html`, `GPT_인계_요약.md`, `sample_reports/`(조이시티 수정 전·후 보고서), `이 파일`, `evaluation/bench/`(사람 검토표, 손대지 않음) |

## C. 코드가 아닌 것 (실행 기록)
- 이전 코드(`office-error-fixes2`)로 만든 13개 회사 보고서와, 새 코드로 만든 13개 보고서 모두 JJAIYA의 `data/office/office.sqlite3`(내 PC의 로컬 기록)에 있다. 최종 승인은 어떤 실행에도 기록하지 않았다.
- 새 코드 실행 13개의 계획 승인은 사용자가 위임해서 내가 박현규 이름으로 기록했다(계획 단계만).
- 팀 공유 DB(Supabase)에는 쓰지 않았다.

## D. 점수 (같은 13개 회사, 같은 모델 조합, 한 번씩)
- 정성: 78점 만점 26점 → 46점(33% → 59%).
- 숫자: 13개 회사 모두 16/16 유지.
- 비교에 섞인 것: 수정 전은 `office-error-fixes2` 코드, 수정 후는 A-1과 A-2 모두 적용한 코드다.
