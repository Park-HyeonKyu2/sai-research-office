# KDT_최종프로젝트_JJAIYA (SAI Research Office)

<p align="center">
  <img src="./docs/images/logo_16x9_background.png" width="800" alt="JJAIYA 로고" />
</p>

AI 에이전트의 협력, 정보 전달, 의사결정에서 생기는 문제를 실제 재무 분석 업무에 적용해 보고, 결과를 사람이 근거와 함께 확인할 수 있게 하는 것이 목표입니다.

🕒 개발기간: 2026.11.04. ~ 2026.12.16.


## 1. 주요 기능

<p align="center">
  <img src="./docs/images/home.png" width="800" alt="JJAIYA 첫 화면" />
</p>

### 🧑‍💼 사람 총괄 (사용자)
- 분석 요청 — 대상 기업·연도·연결/별도 기준과 조사 목적 입력
- 계획 승인 — AI가 세운 조사 계획을 확인하고 승인하거나 반려
- 진행 관찰 — 회의 발언, 업무 기록, 검증 결과 확인
- 최종 승인 — 보고서 초안을 확인하고 승인하거나 보완 요청
- 모델 선택 — AI별로 GPT·Claude·Gemini·DeepSeek 중 선택
- 이어하기 — 중단된 실행을 마지막 저장 지점부터 재개
- 보고서 내려받기 — PDF 다운로드

### 🤖 AI 조직

| 담당 | 역할 | 주요 업무 |
|:---:|---|---|
| B | 계획 | 요구사항과 조사 범위를 정리해 조사 계획 작성 |
| C | 재무 조사 | 재무 수치 조회와 재무비율 계산 |
| D | 문서 조사 | 공시 문서에서 설명과 근거 검색 |
| E | 독립 검증 | 계획·수집 결과·최종 보고서 검토 |
| F | 보고서 작성 | 출처·계산 근거·한계를 담은 보고서 작성 |

### 🔄 업무 흐름

```mermaid
flowchart TD
    A["사용자 요청"] --> B["전체 회의 · 조사 계획 작성"]
    B --> G1{"Guard ① 계획 검사"}
    G1 --> H1["사람 총괄의 계획 승인"]
    H1 --> C["재무 수치 조회·계산 + 문서 검색"]
    C --> G2{"Guard ② 수집 결과 검사"}
    G2 --> M["중간 회의 · 보완 제안"]
    M --> F["보고서 작성"]
    F --> G3{"Guard ③ 최종 산출물 검사"}
    G3 --> H2["사람 총괄의 최종 승인"]
    H2 --> R["보고서 저장"]
```

### 🛡️ Agent Guard
- 계획, 수집 결과, 최종 보고서의 세 지점에서 검사
- 코드(Python)로 형식·권한·재무 수치·출처 연결을 확인하고, 선택적으로 LLM이 의미를 검토
- 차단 오류가 나오면 이전 업무로 한 번 되돌리고, 다시 실패하면 실행을 중단
- 되돌리거나 중단하는 것은 코드가 확인한 오류뿐이며, LLM의 지적은 경고로 남겨 사람이 판단

### 📄 분석 보고서
- 분석 주제 — 수익성, 재무 안정성, 현금흐름, 리스크
- 재무제표 계정값, 계산 근거, 원본 출처, 검증 한계 표시
- 사람이 최종 승인한 뒤에 확정본 저장



## 2. 기술 스택

#### 언어
![Python](https://img.shields.io/badge/python-3670A0?style=for-the-badge&logo=python&logoColor=ffdd54)
![JavaScript](https://img.shields.io/badge/javascript-%23323330.svg?style=for-the-badge&logo=javascript&logoColor=%23F7DF1E)

#### Backend
![FastAPI](https://img.shields.io/badge/FastAPI-005571.svg?style=for-the-badge&logo=fastapi)
![PostgreSQL](https://img.shields.io/badge/postgresql-%23316192.svg?style=for-the-badge&logo=postgresql&logoColor=white)
![SQLite](https://img.shields.io/badge/sqlite-%2307405e.svg?style=for-the-badge&logo=sqlite&logoColor=white)

#### Frontend
![HTML5](https://img.shields.io/badge/html5-%23E34F26.svg?style=for-the-badge&logo=html5&logoColor=white)
![CSS](https://img.shields.io/badge/css-%23663399.svg?style=for-the-badge&logo=css&logoColor=white)
![JavaScript](https://img.shields.io/badge/javascript-%23323330.svg?style=for-the-badge&logo=javascript&logoColor=%23F7DF1E)

#### AI
![LangChain](https://img.shields.io/badge/langchain-%231C3C3C.svg?style=for-the-badge&logo=langchain&logoColor=white)
![LangGraph](https://img.shields.io/badge/langgraph-%231C3C3C.svg?style=for-the-badge&logo=langgraph&logoColor=white)
![ChromaDB](https://img.shields.io/badge/ChromaDB-FF6F61?style=for-the-badge)
![OpenAI GPT](https://img.shields.io/badge/OpenAI-000000?style=for-the-badge)
![Claude](https://img.shields.io/badge/Claude-D97757?style=for-the-badge&logo=claude&logoColor=white)
![Gemini](https://img.shields.io/badge/Gemini-8E75B2?style=for-the-badge&logo=googlegemini&logoColor=white)
![DeepSeek](https://img.shields.io/badge/DeepSeek-4D6BFE?style=for-the-badge)

#### Data
- DART 공시 (재무제표 계정값, 사업보고서 원문)



## 3. 프로젝트 구조

| 경로 | 역할 |
|---|---|
| `src/sai_research_office/` | AI 조직 실행, 승인, Agent Guard, 실행 기록, API 서버 |
| `src/fin_research/` | 공시 검색, 재무 계산, 보고서 작성, 수치 검증 도구 |
| `ai_world/` | AI 에이전트 연구 코드와 보고·취합·질의를 맡는 조직 엔진 |
| `frontend/office/` | 사람 총괄용 웹 화면 |
| `scripts/run_office.py` | 웹 화면·CLI·시연 실행 진입점 |
| `configs/` | 모델, 대상 기업, 보고서 주제 설정 |
| `tests/` | 테스트 (Office 테스트는 `tests/office/`) |
| `docs/` | 개발 문서 |
| `data/` | 실행 기록과 평가 자료 |



## 4. 프로젝트 실행

### 사전 준비
- Python 3.12+
- PDF 내려받기를 쓰려면 Chrome 또는 Edge
- 실제 실행을 하려면 `.env` 파일, PostgreSQL, Chroma (아래 "5. 환경 변수 설정" 참고)

### 설치 (처음 한 번)

저장소 루트에서 실행합니다.

```powershell
py -3.12 -m venv venv
venv\Scripts\activate
python -X utf8 -m pip install -r requirements.txt
```

> macOS/Linux는 `python3.12 -m venv venv` 후 `source venv/bin/activate`를 사용합니다.

### 방법1. 모의 실행

API 키와 외부 DB 없이 전체 흐름을 확인합니다. 결과는 합성 데이터이며 실제 기업 수치가 아닙니다.

```powershell
python -X utf8 scripts/run_office.py serve
```

- 화면: http://127.0.0.1:8030

#### 화면 사용 순서
1. 채팅창에 분석하고 싶은 내용을 입력합니다.
2. 기업, 사업연도, 공시 접수번호, 재무제표 기준, 실행 방식을 확인하고 **조건 확정하고 분석 시작**을 누릅니다.
3. AI가 세운 계획을 확인하고 **계획 승인**을 누릅니다. 승인하면 바로 실행되며, 고칠 점이 있으면 **수정 요청**을 누릅니다.
4. 진행 상황과 검증 결과를 확인합니다.
5. 보고서를 확인하고 **최종 승인** 또는 **보완 요청**을 선택합니다.
6. 승인이 끝나면 **PDF 받기**로 보고서를 내려받습니다.

화면 없이 터미널에서 시연하려면 다음 명령을 사용합니다.

```powershell
python -X utf8 scripts/run_office.py demo
```

### 방법2. 실제 실행

```powershell
python -X utf8 scripts/run_office.py serve --allow-live
```

화면의 **실행 방식**에서 **실제 실행**을 선택합니다. 모델 API 호출 비용이 발생합니다. 데이터 준비는 [데이터 적재 안내](docs/supabase_data_loading.md)를 참고하세요.

### 테스트

```powershell
python -X utf8 -m pytest tests/office -q --import-mode=importlib
```



## 5. 환경 변수 설정

`.env.example`을 복사해 `.env`를 만듭니다. `.env`는 Git에 올리지 않습니다.

### 모델 API 키

사용할 모델의 키만 설정하면 됩니다.

웹 화면의 처음 기본 모델은 아래와 같습니다. 기본값 그대로 실제 실행하려면 `ANTHROPIC_API_KEY`와 `DEEPSEEK_API_KEY`가 필요합니다.

| B 계획 | C 재무 조사 | D 문서 조사 | E 독립 검증 | F 보고서 작성 |
|:---:|:---:|:---:|:---:|:---:|
| DeepSeek | Claude | Claude | DeepSeek | Claude |

| 변수명 | 설명 |
|---|---|
| `OPENAI_API_KEY` | OpenAI(GPT) API 키 |
| `ANTHROPIC_API_KEY` | Anthropic(Claude) API 키 |
| `GEMINI_API_KEY` | Google Gemini API 키 |
| `DEEPSEEK_API_KEY` | DeepSeek API 키 |

### 모델 ID

비워 두면 `configs/models.yaml`의 값을 사용합니다.

| 변수명 | 설명 |
|---|---|
| `OPENAI_MODEL` | OpenAI 모델 ID (`ai_world` 엔진용) |
| `ANTHROPIC_MODEL` | Claude 모델 ID |
| `GEMINI_MODEL` | Gemini 모델 ID |
| `DEEPSEEK_MODEL` | DeepSeek 모델 ID |

### 데이터

| 변수명 | 설명 |
|---|---|
| `DART_API_KEY` | DART 공시 API 키 |
| `DATABASE_URL` | PostgreSQL 접속 주소 |
| `CHROMA_SHARED_HOST` | 팀 공유 Chroma 서버 주소 |

### 선택 항목

| 변수명 | 설명 |
|---|---|
| `VLLM_API_KEY` | 로컬·사설 모델 서버 API 키 |
| `QWEN_BASE_URL` | Qwen 서버 주소 |
| `QWEN_API_KEY` | Qwen 서버 API 키 |
| `CHROME_PATH` | PDF 생성에 쓸 Chrome 실행 파일 경로 (기본 위치에 없을 때) |



## 6. 라이브러리

### Backend (Python)
| 라이브러리 | 용도 |
|---|---|
| fastapi | Office API 서버 |
| uvicorn | ASGI 서버 |
| pydantic | 요청·산출물 데이터 검증 |
| psycopg2-binary | PostgreSQL 연결 |
| sqlglot | SQL 파싱·검사 |
| python-dotenv | 환경 변수 로드 |
| PyYAML | 설정 파일 읽기 |

### AI (Python)
| 라이브러리 | 용도 |
|---|---|
| langchain | LLM 호출 공통 인터페이스 |
| langgraph | 조사·검증 흐름 구성 |
| langchain-openai / anthropic / google-genai | 모델 공급자 연결 |
| chromadb / langchain-chroma | 문서 벡터 저장·검색 |
| sentence-transformers / langchain-huggingface | 문서 임베딩 |
| rank-bm25 | 키워드 검색 |
| pymupdf | PDF 원문 처리 |



## 7. 한계

- 분석 주제는 수익성, 재무 안정성, 현금흐름, 리스크 네 가지만 지원합니다. 자유 주제의 조사 계획은 만들지 않습니다.
- AI의 의미·인과 해석은 전부 자동으로 검증하지 않습니다. 최종 승인 전에 사람이 확인해야 합니다.
- 모델별 성능과 재무 정확도는 아직 충분히 평가하지 않았습니다.
- 로컬 실행용 서비스이며 로그인·권한 인증이 없습니다.



## 8. 문서

- [개발 상세 문서](docs/README_dev.md)
- [재무 사실 검증 구조](docs/financial_fact_verification.md)
- [모델 비교 실행 안내](docs/office_model_comparison.md)
- [서비스 기획안](SAI_Research_Office_서비스_기획안_v5.pdf)



## 9. 팀원

| 박건희 | 박현규 | 오승아 | 윤재빈 | 이서진 | 이승연 |
|:---:|:---:|:---:|:---:|:---:|:---:|
| [Gunhee](https://github.com/byvt1234) | [Hyeonkyu](https://github.com/Park-HyeonKyu2) | [@Seungah](https://github.com/Hifive416) | [Jeabin](https://github.com/Jeabin90) | [Seojin](https://github.com/leeseojin-dev) | [Seungyeon](https://github.com/angela5825) |
