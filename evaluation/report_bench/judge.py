"""정성 문제를 AI가 채점한다(qualitative_grades.json과 같은 모양으로 저장하고, 사람이 매긴 채점과 비교한다).

    python evaluation/report_bench/judge.py                       # 기본 모델로 3번씩 판정하고 사람 채점과 비교
    python evaluation/report_bench/judge.py --model claude-sonnet-5-5 --repeat 3
    python evaluation/report_bench/judge.py --runs BQ-Q03=dd29c2d6,BQ-Q12=99fd4e52 --out 결과.json   # 문제마다 실행을 지정

- 정답(체크리스트)은 사람이 확인한 것이다. AI는 "보고서에 이 내용이 있나"만 판정한다.
- 항목마다 점수(1, 0.5, 0)와 보고서에서 그대로 따온 문장을 내게 하고, 그 문장이 보고서에 실제로 있는지 코드가 확인한다. 없으면 0점으로 바꾼다.
- 같은 판정을 여러 번 해서 점수가 갈리면 표시한다(가운데 값을 쓴다).
- API 키는 저장소 루트 `.env`의 ANTHROPIC_API_KEY를 읽는다. 화면에 찍지 않는다. JJAIYA 실행 기록은 읽기만 한다.
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import statistics
import sys
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_DB = HERE.parents[2] / "JJAIYA" / "data" / "office" / "office.sqlite3"
ENV = HERE.parents[1] / ".env"

SYSTEM = """당신은 재무 보고서 채점관입니다. 사람이 확인한 체크리스트와 보고서 본문을 받아, 항목마다 보고서가 그 내용을 담았는지 판정합니다.

점수 기준
- 1: 보고서가 항목의 핵심 사실(숫자·원인·대상)을 모두 담았다. 표현이 달라도 뜻이 같으면 1이다.
- 0.5: 핵심 사실 중 일부만 담았다.
- 0: 담지 않았거나, 같은 주제를 말해도 항목의 구체적 사실이 없거나, 다른 내용을 말한다. "확인하지 못했다"는 0이다.
같은 주제를 넓게 말한 것만으로는 점수를 주지 않습니다. 보고서에 없는 내용을 추측해서 채우지 않습니다.

각 항목마다 점수를 준 근거로 보고서 문장을 **한 글자도 바꾸지 않고** 80자 안쪽으로 따옵니다(0점이면 빈 문자열).
"틀린 문장" 목록은 보고서가 그 뜻의 말을 했는지(true/false)만 판정합니다.

반드시 아래 JSON만 출력합니다. 다른 글은 쓰지 않습니다. 인용문 안에 큰따옴표가 있으면 JSON 규칙대로 \\" 로 쓰거나 빼고 따옵니다.
{"items": [{"id": "P1", "score": 1, "quote": "...", "reason": "한 문장"}], "forbidden": [{"id": "F1", "violated": false, "quote": ""}]}"""


def api_key() -> str:
    for line in ENV.read_text(encoding="utf-8").splitlines():
        if line.startswith("ANTHROPIC_API_KEY="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    sys.exit(".env에 ANTHROPIC_API_KEY가 없다")


SCHEMA = {"type": "object", "required": ["items", "forbidden"], "properties": {
    "items": {"type": "array", "items": {"type": "object", "required": ["id", "score", "quote", "reason"], "properties": {
        "id": {"type": "string"}, "score": {"type": "number", "enum": [0, 0.5, 1]},
        "quote": {"type": "string"}, "reason": {"type": "string"}}}},
    "forbidden": {"type": "array", "items": {"type": "object", "required": ["id", "violated"], "properties": {
        "id": {"type": "string"}, "violated": {"type": "boolean"}, "quote": {"type": "string"}}}}}}


def call(model: str, user: str, key: str) -> tuple[dict, dict]:
    """채점 결과를 도구 입력으로 받아 JSON이 깨지지 않게 한다."""
    body = json.dumps({"model": model, "max_tokens": 3000, "system": SYSTEM,
                       "tools": [{"name": "submit_grades", "description": "항목별 판정을 제출한다", "input_schema": SCHEMA}],
                       "tool_choice": {"type": "tool", "name": "submit_grades"},
                       "messages": [{"role": "user", "content": user}]}).encode()
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=body, method="POST",
                                 headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            data = json.load(r)
    except urllib.error.HTTPError as e:  # 키가 섞일 수 있는 헤더는 찍지 않는다
        sys.exit(f"API 오류 {e.code}: {e.read().decode('utf-8', 'replace')[:300]}")
    block = next((b for b in data["content"] if b.get("type") == "tool_use"), None)
    if block is None:
        raise ValueError("판정 결과가 없다")
    return block["input"], data.get("usage", {})


def parse(text: str) -> dict:
    return json.loads(text[text.index("{"): text.rindex("}") + 1])


def norm(t: str) -> str:
    """공백과 따옴표 모양 차이는 무시하고 비교한다."""
    return re.sub(r"[\s\"'“”‘’]+", "", t or "")


def latest_bodies(db: Path) -> dict[str, str]:
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    latest: dict[str, dict] = {}
    for _, raw in con.execute("select id, state from runs"):
        s = json.loads(raw)
        t = (s.get("request", {}).get("targets") or [{}])[0]
        if s.get("request", {}).get("mode") == "live" and s.get("report") and \
                s.get("created_at", "") >= latest.get(t.get("corp_code"), {}).get("created_at", ""):
            latest[t.get("corp_code")] = s
    out = {}
    for code, s in latest.items():
        body = s["report"].split("### 원문 근거")[0]
        body = body[body.index("## 요약"):] if "## 요약" in body else body
        body = re.sub(r"\s*\[[0-9A-Za-z_.]+(?:\.S\d+|\.[A-Z]\d+)\]", "", body)  # 근거 표시는 빼고 글만 준다
        out[code] = re.sub(r"\n{3,}", "\n\n", body)
    return out


def body_of(report: str) -> str:
    body = report.split("### 원문 근거")[0]
    body = body[body.index("## 요약"):] if "## 요약" in body else body
    body = re.sub(r"\s*\[[0-9A-Za-z_.]+(?:\.S\d+|\.[A-Z]\d+)\]", "", body)
    return re.sub(r"\n{3,}", "\n\n", body)


def bodies_by_run(db: Path, spec: str) -> dict[str, str]:
    """'BQ-Q03=dd29c2d6,BQ-Q05=47916e56' 처럼 문제마다 실행 ID(앞부분)를 지정한다."""
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    out = {}
    for pair in spec.split(","):
        qid, prefix = pair.split("=")
        row = con.execute("select state from runs where id like ?", (prefix.strip() + "%",)).fetchone()
        if not row or not json.loads(row[0]).get("report"):
            sys.exit(f"{qid}: 실행 {prefix}의 보고서가 없다")
        out[qid.strip()] = body_of(json.loads(row[0])["report"])
    return out


def prompt(q: dict, body: str) -> str:
    items = "\n".join(f"- {p['id']} ({p['importance']}): {p['point']}" for p in q["checklist"])
    forb = "\n".join(f"- {f['id']}: {f['statement']}" for f in q["forbidden"]) or "(없음)"
    return (f"[문제]\n{q['question']}\n\n[체크리스트]\n{items}\n\n[틀린 문장 목록]\n{forb}\n\n"
            f"[보고서 본문]\n{body}")


def judge_once(model: str, q: dict, body: str, key: str) -> tuple[dict, dict]:
    usage = {"input_tokens": 0, "output_tokens": 0}
    for attempt in range(3):
        try:
            data, u = call(model, prompt(q, body), key)
            usage = {k: usage[k] + u.get(k, 0) for k in usage}
            if "items" in data:
                break
        except ValueError:
            pass
        if attempt == 2:
            sys.exit(f"{q['id']}: 판정 결과를 받지 못했다")
    found = {}
    for it in data["items"]:
        score = float(it.get("score", 0))
        quote = it.get("quote", "") or ""
        note = it.get("reason", "")
        if score > 0 and norm(quote) not in norm(body):
            score, note = 0.0, f"인용 문장이 보고서에 없어 0점으로 바꿈 ({note})"
        found[it["id"]] = (score, note)
    viol = [f["id"] for f in data.get("forbidden", []) if f.get("violated")]
    return {"items": found, "violated": viol}, usage


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", default="claude-haiku-5-5")
    ap.add_argument("--repeat", type=int, default=3)
    ap.add_argument("--db", type=Path, default=DEFAULT_DB)
    ap.add_argument("--runs", help="문제별 실행 지정: BQ-Q03=dd29c2d6,BQ-Q05=47916e56 (없으면 회사마다 가장 나중 실행)")
    ap.add_argument("--only", help="이 문제들만 채점: BQ-Q17,BQ-Q18")
    ap.add_argument("--out", type=Path, default=HERE / "qualitative_grades_ai.json")
    args = ap.parse_args()

    questions = [json.loads(l) for l in (HERE / "qualitative.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    human = json.loads((HERE / "qualitative_grades.json").read_text(encoding="utf-8"))["grades"]
    bodies, key = latest_bodies(args.db), api_key()
    by_q = bodies_by_run(args.db, args.runs) if args.runs else {}
    tok_in = tok_out = 0
    ai: dict[str, dict] = {}
    unstable: list[str] = []
    violated: dict[str, list[str]] = {}
    only = set(args.only.split(",")) if args.only else None
    for q in questions:
        if only and q["id"] not in only:
            continue
        body = by_q.get(q["id"]) or bodies.get(q["corp_code"])
        if not body:
            print(f"{q['id']}: 이 회사의 보고서가 없다"); continue
        runs = []
        for _ in range(args.repeat):
            res, usage = judge_once(args.model, q, body, key)
            runs.append(res)
            tok_in += usage.get("input_tokens", 0); tok_out += usage.get("output_tokens", 0)
        ai[q["id"]] = {}
        for p in q["checklist"]:
            scores = [r["items"].get(p["id"], (0.0, "판정 없음"))[0] for r in runs]
            mid = statistics.median(scores)
            ai[q["id"]][p["id"]] = [mid, runs[0]["items"].get(p["id"], (0.0, ""))[1]]
            if max(scores) != min(scores):
                unstable.append(f"{q['id']} {p['id']}: {scores}")
        violated[q["id"]] = sorted({v for r in runs for v in r["violated"]})
    args.out.write_text(json.dumps({"model": args.model, "repeat": args.repeat, "grades": ai, "forbidden_violated": violated},
                                   ensure_ascii=False, indent=1), encoding="utf-8")

    same = near = far = n = 0
    diffs = []
    for qid, items in ai.items():
        for pid, (a, why) in items.items():
            if pid not in human.get(qid, {}):  # 사람 채점이 없는 문제는 비교에서 뺀다
                continue
            h = human[qid][pid][0]
            n += 1
            d = abs(a - h)
            same += d == 0; near += d == 0.5; far += d >= 1
            if d:
                diffs.append(f"| {qid} {pid} | 사람 {h:g} | AI {a:g} | {why[:70]} |")
    ht = sum(v[0] for q_, d in human.items() if q_ in ai for v in d.values()); at = sum(v[0] for q_, d in ai.items() if q_ in human for v in d.values())
    print(f"모델 {args.model}, {args.repeat}번씩 판정 | 입력 {tok_in:,} 토큰, 출력 {tok_out:,} 토큰")
    print(f"항목 {n}개: 같음 {same}, 0.5점 차이 {near}, 1점 차이 {far} | 총점 사람 {ht:g} / AI {at:g}")
    print(f"점수가 판정마다 갈린 항목: {len(unstable)}개" + ("  " + "; ".join(unstable) if unstable else ""))
    print("틀린 문장을 썼다고 본 곳:", {k: v for k, v in violated.items() if v} or "없음")
    if diffs:
        print("\n| 항목 | 사람 | AI | AI의 이유 |\n|---|---|---|---|")
        print("\n".join(diffs))


if __name__ == "__main__":
    main()
