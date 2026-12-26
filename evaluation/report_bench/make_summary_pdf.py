"""정성 문제 개선 요약을 한 장짜리가 아닌 짧은 PDF로 만든다.

점수는 채점 결과 파일(qualitative_grades_ai_*.json)에서 읽어 계산하고, 글은 아래에 적어 둔다.
HTML을 만든 뒤 설치된 Edge(없으면 Chrome)로 PDF로 바꾼다.

    python evaluation/report_bench/make_summary_pdf.py
"""
from __future__ import annotations

import glob
import json
import subprocess
import sys
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT_HTML = HERE / "정성문제_개선_요약.html"
OUT_PDF = HERE / "정성문제_개선_요약.pdf"
SCRATCH_FEAT = Path("C:/Temp/claude/20a22fb4ed9220aa/0d2f707a-4a78-46eb-b07f-7084983de831/scratchpad/feat")
BROWSERS = [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Google\Chrome\Application\chrome.exe"]
TYPE_NAME = {"enumeration": "나열", "interpretation": "원인·해석 설명", "descriptive": "서술(주석 속 계약·위험·보증)"}
SHORT = {"enumeration": "나열", "interpretation": "원인·해석", "descriptive": "서술"}


def load(path):
    return [json.loads(line) for line in open(path, encoding="utf-8")]


def grades(*names):
    out = {}
    for name in names:
        for f in sorted(glob.glob(str(HERE / name))):
            out.update(json.load(open(f, encoding="utf-8"))["grades"])
    return out


def bar(value, total, color):
    pct = 0 if not total else value / total * 100
    return (f'<div class="bar"><div class="fill" style="width:{pct:.0f}%;background:{color}"></div>'
            f'<span>{value:g} / {total} ({pct:.0f}%)</span></div>')


def main() -> None:
    questions = {q["id"]: q for q in load(HERE / "qualitative.jsonl")}
    subtype = {}
    for f in glob.glob(str(SCRATCH_FEAT / "**" / "qualitative.jsonl"), recursive=True):
        for q in load(f):
            subtype[q["id"]] = q.get("item_subtype", "")
    before = grades("qualitative_grades_ai_combo.json", "qualitative_grades_ai_combo_deokyang.json", "qualitative_grades_ai_combo_more.json")
    after = grades("qualitative_grades_ai_fix*.json")
    done = [qid for qid in questions if qid in before and qid in after]

    def tally(ids, g, vital=False):
        got = full = 0
        for qid in ids:
            for c in questions[qid]["checklist"]:
                if vital and c["importance"] != "vital":
                    continue
                got += g[qid][c["id"]][0]
                full += 1
        return got, full

    b_all, n_all = tally(done, before)
    a_all, _ = tally(done, after)
    b_v, n_v = tally(done, before, True)
    a_v, _ = tally(done, after, True)
    by_type = {}
    for qid in done:
        t = subtype.get(qid, "")
        by_type.setdefault(t, []).append(qid)
    rows = []
    for qid in done:
        b, n = tally([qid], before)
        a, _ = tally([qid], after)
        rows.append((qid, questions[qid]["company"], SHORT.get(subtype.get(qid, ""), ""), b, a, n))
    pending = [qid for qid in questions if qid not in after and qid in before]

    type_rows = ""
    for t, ids in by_type.items():
        b, n = tally(ids, before)
        a, _ = tally(ids, after)
        type_rows += (f"<tr><td>{TYPE_NAME.get(t, t)}</td><td>{len(ids)}</td><td>{bar(b, n, '#9aa5b1')}</td><td>{bar(a, n, '#2f7d5b')}</td></tr>")
    q_rows = "".join(
        f"<tr><td>{qid}</td><td>{co}</td><td>{ty}</td><td>{b:g} / {n}</td><td class='{'up' if a > b else 'down' if a < b else ''}'>{a:g} / {n}</td></tr>"
        for qid, co, ty, b, a, n in rows)
    note_pending = (f"<p class='small'>아직 채점하지 않은 문제: {', '.join(pending)} (조이시티 실행이 끝나기 전). 위 점수는 채점한 {len(done)}문제 기준입니다.</p>"
                    if pending else "")

    html = f"""<!doctype html><html lang="ko"><head><meta charset="utf-8"><title>정성 문제 개선 요약</title>
<style>
@page {{ size: A4; margin: 16mm 15mm; }}
body {{ font-family: 'Malgun Gothic','Nanum Gothic',sans-serif; font-size: 10.5pt; line-height: 1.55; color: #1f2933; }}
h1 {{ font-size: 20pt; margin: 0 0 4px; }} h2 {{ font-size: 14pt; margin: 22px 0 6px; border-bottom: 2px solid #2f7d5b; padding-bottom: 3px; }}
h3 {{ font-size: 11.5pt; margin: 14px 0 4px; }}
.sub {{ color: #52606d; margin-bottom: 10px; }}
table {{ border-collapse: collapse; width: 100%; margin: 6px 0 10px; font-size: 9.6pt; }}
th, td {{ border: 1px solid #cbd2d9; padding: 4px 7px; text-align: left; vertical-align: top; }}
th {{ background: #eef2f5; }} td:first-child {{ white-space: nowrap; }}
.box {{ background: #f1f8f4; border-left: 4px solid #2f7d5b; padding: 8px 12px; margin: 8px 0; }}
.small {{ font-size: 9pt; color: #52606d; }}
.bar {{ position: relative; background: #eef2f5; height: 16px; border-radius: 3px; min-width: 150px; }}
.fill {{ height: 16px; border-radius: 3px; }} .bar span {{ position: absolute; left: 6px; top: 0; font-size: 8.8pt; line-height: 16px; color: #111; }}
.up {{ color: #1b7a4b; font-weight: bold; }} .down {{ color: #b3261e; font-weight: bold; }}
tr {{ page-break-inside: avoid; }}
</style></head><body>
<h1>정성 문제 개선 요약</h1>
<div class="sub">재무 분석 평가용 벤치마크 · 2026-12-12 · 채점: AI 채점관(claude-haiku-5-5, 3번 판정의 가운데 값)</div>

<div class="box"><b>한 줄 요약.</b> 숫자는 어떤 설정에서도 만점이라 변별되지 않았고, 정성 문제(공시 속 원인·약정 설명)는 보고서에서 절반 넘게 빠졌습니다.
빠지는 곳을 찾아 3가지를 고쳤더니 같은 {len(done)}문제에서 정성 점수가 <b>{b_all:g}점 → {a_all:g}점 / {n_all}점 ({b_all/n_all:.0%} → {a_all/n_all:.0%})</b>로 올랐고,
특히 주석 속 서술형이 14%에서 54%로 좋아졌습니다.</div>

<h2>1. 현재 문제 구성</h2>
<table>
<tr><th>구분</th><th>내용</th></tr>
<tr><td>보고서 과제(report_bench)</td><td>회사 18곳 중 17곳 채점(두산밥캣은 원화가 아니라 제외). 숫자 정답 262개(회사당 16개, 금융사는 11개). DART 원문과 대조해 검증함</td></tr>
<tr><td>정성 문제</td><td>18문제 · 체크리스트 항목 78개(꼭 필요한 항목 62개). 13개 회사. 문제마다 공시 원문 문장을 정답 근거로 붙임</td></tr>
<tr><td>정성 문제 유형</td><td>나열 4 · 원인·해석 설명 8 · 서술(주석 속 계약·위험·보증·담보) 6</td></tr>
<tr><td>실험 설정</td><td>JJAIYA(SAI Research Office), 브랜치 hyeonkyu/office-error-fixes2. 모델 조합 B 딥시크 · C 클로드 · D 클로드 · E 딥시크 · F 클로드</td></tr>
</table>
<p class="small">정성 점수는 체크리스트 항목마다 1 / 0.5 / 0점입니다. 문제 하나가 항목 3~5개라, 한 문제의 점수는 크게 움직입니다.</p>

<h2>2. 무엇을 알아봤나</h2>
<table>
<tr><th>실험</th><th>결과</th><th>알게 된 것</th></tr>
<tr><td>숫자 채점 자동화</td><td>13개 회사 모두 16/16</td><td>숫자는 DB에서 코드가 옮겨서 쉬움. 변별력 없음</td></tr>
<tr><td>정성 문제로 첫 채점 (4개 회사 · 20점)</td><td>보고서 + GPT: 6점 (30%)</td><td>숫자 98.7%와 큰 차이. 원인·약정 설명이 약함</td></tr>
<tr><td>AI 채점관 시험</td><td>사람 채점과 17/20 일치</td><td>값싼 모델로도 채점 가능. 갈린 3개를 원문과 대조해 사람 점수 1개를 고침</td></tr>
<tr><td>같은 질문을 직접 물음</td><td>14.5점 (73%)</td><td>보고서로 시킨 것(9점)보다 훨씬 높음 → 조사 능력보다 보고서로 옮기는 단계가 문제</td></tr>
<tr><td>모델 조합 바꿈 (GPT → 딥·클·클·딥·클)</td><td>6점 → 9점</td><td>모델 효과는 작음(+3점, 문제별로 방향이 엇갈림)</td></tr>
<tr><td>문제 18개로 확대 (조합 보고서)</td><td>26 / 78점 (33%)</td><td>서술형이 14%로 가장 약함. 숫자 만점인 시스템도 정성은 3분의 1</td></tr>
<tr><td>덕양에너젠 중단 원인</td><td>검증이 맞는 숫자를 막음</td><td>조회는 표준 계정 코드로, 검증은 이름으로만 비교해 서로 어긋남 → 코드까지 비교하도록 수정</td></tr>
</table>

<h3>어디서 빠지나 (78개 항목 분석)</h3>
<table>
<tr><th>단계</th><th>항목</th><th>설명</th></tr>
<tr><td>원문을 가져옴</td><td>56 (72%)</td><td>못 가져온 22개는 경영진 분석 '개요' 문단, 연결자본변동표 줄 등</td></tr>
<tr><td>보고서에 반영됨</td><td>27 (가져온 것의 48%)</td><td>가져오고도 못 쓴 29개가 가장 큼</td></tr>
<tr><td>└ 조사 결과가 인용하지 않음</td><td>16</td><td>서술형이 11개. 정답이 주석에 있는데 질문이 그 내용을 묻지 않음</td></tr>
<tr><td>└ 인용했으나 초안에서 빠짐</td><td>13</td><td>원인 설명 6, 나열 5. 섹션 길이 상한과 점검 부재</td></tr>
</table>

<h2>3. 어디를 고쳤나</h2>
<table>
<tr><th style='width:15%'>수정</th><th>내용</th><th style='width:26%'>대상</th></tr>
<tr><td>① 작성 뒤 점검</td><td>조사에서 근거를 확인한 문장이 본문에 없으면(문장의 숫자로 판단) 그 문장만 이어 쓰게 함. 원인·계약 문장 우선, 섹션당 최대 4개. 섹션 길이 상한을 3~6문장에서 6~12문장으로 완화</td><td>writer.py, note_coverage.py(신규), writer.md</td></tr>
<tr><td>② 훑기 질문</td><td>수익성·재무 안정성·리스크마다 질문 2개를 앞쪽에 고정: 경영진 분석 개요와 영업외손익 / 자본 변동·지배주주 몫과 대여금·약정·보증 / 재무위험관리와 후속사건·재작성</td><td>report_template.yaml, brief.py</td></tr>
<tr><td>③ 수집 보강</td><td>②의 질문에 공시 제목('이사의 경영진단 및 분석의견 개요' 등)을 넣어 검색이 놓치던 부분을 찾게 함</td><td>같음</td></tr>
<tr><td>검증 오류 수정</td><td>근거 기록에 표준 계정 코드 칸을 추가하고, 검증이 코드까지 비교</td><td>fact_ledger.py 외 3곳</td></tr>
</table>
<p class="small">JJAIYA 브랜치: hyeonkyu/benchmark-guard-fix(검증 수정), hyeonkyu/report-coverage-fixes(위 ①②③). 테스트 958개 통과. 푸시는 하지 않았습니다.</p>

<h2>4. 점수는 어떻게 올랐나</h2>
<p>수정 전·후 모두 같은 모델 조합, 같은 AI 채점관, 같은 체크리스트입니다. 채점한 {len(done)}문제 · 항목 {n_all}개 기준입니다.</p>
<table>
<tr><th></th><th>수정 전</th><th>수정 후</th></tr>
<tr><td>정성 점수 전체</td><td>{bar(b_all, n_all, '#9aa5b1')}</td><td>{bar(a_all, n_all, '#2f7d5b')}</td></tr>
<tr><td>꼭 필요한 항목(vital)</td><td>{bar(b_v, n_v, '#9aa5b1')}</td><td>{bar(a_v, n_v, '#2f7d5b')}</td></tr>
</table>
<h3>유형별</h3>
<table><tr><th>유형</th><th>문제 수</th><th>수정 전</th><th>수정 후</th></tr>{type_rows}</table>
<h3>문제별</h3>
<table><tr><th>문제</th><th>회사</th><th>유형</th><th>수정 전</th><th>수정 후</th></tr>{q_rows}</table>
{note_pending}

<h2>5. 한계와 다음 할 일</h2>
<ul>
<li><b>한 번씩만 돌렸습니다.</b> 항목마다 ±0.5점쯤 흔들리고, 실행 간 흔들림은 재 보지 않았습니다.</li>
<li><b>채점관이 AI입니다.</b> 사람과 17/20 일치였지만 새 문제는 사람 확인을 하지 않았습니다. 수정 전 덕양 BQ-Q18만 사람이 고친 점수라 비교가 약간 유리하게 잡혔습니다.</li>
<li><b>점수가 떨어진 문제가 있습니다</b>(케이바이오랩스 BQ-Q14, 화일약품 BQ-Q08). 질문을 앞쪽에 고정하며 기존 질문이 밀린 영향인지 확인이 필요합니다.</li>
<li><b>여전히 못 푸는 문제</b>(아셈스, 대양금속, 케이바이오 BQ-Q13)는 원인을 따로 봐야 합니다.</li>
<li><b>비용:</b> 회사 하나를 돌리는 데 토큰 약 390만~440만, 약 24분(동시 실행 기준)입니다.</li>
<li>최종 승인은 어떤 실행에도 기록하지 않았습니다.</li>
</ul>
</body></html>"""
    OUT_HTML.write_text(html, encoding="utf-8")
    browser = next((b for b in BROWSERS if Path(b).exists()), None)
    if browser is None:
        sys.exit("Edge나 Chrome을 찾지 못했다. HTML만 만들었다: " + str(OUT_HTML))
    subprocess.run([browser, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={OUT_PDF}", OUT_HTML.as_uri()], check=True, timeout=120,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print("만들었다:", OUT_PDF, f"({OUT_PDF.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
