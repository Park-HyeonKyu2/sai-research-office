"""정성 문제(회사가 밝힌 원인·배경)를 보고서에 적었는지 보는 채점표와, 빠진 내용이 어느 단계에서 빠졌는지 추적하는 도구.

    python evaluation/report_bench/qualitative.py table             # 채점표를 보여 주고 qualitative_grades.md를 다시 쓴다
    python evaluation/report_bench/qualitative.py funnel            # JJAIYA 실행 기록에서 단계별로 추적한다(읽기 전용)
    python evaluation/report_bench/qualitative.py funnel --runs BQ-Q03=dd29c2d6,BQ-Q12=99fd4e52   # 문제마다 실행을 지정

문제는 사람이 확인한 57문항의 정성 문제 중 이 과제의 회사와 겹치는 5개다(qualitative.jsonl).
BQ-Q09(화일약품 결산 뒤 사건)는 보고서가 원래 다루지 않는 영역이라 뺐다.
항목마다 1 = 들어 있음, 0.5 = 일부만, 0 = 없음으로 센다. 채점(qualitative_grades.json)은 사람이나 AI가 보고서를 읽고 적는다.
funnel은 항목의 핵심 낱말(probes)이 ① 수집한 근거 조각 ② 조사 결과 ③ 초안 ④ 최종 보고서에 있는지 센다. 낱말이 있는지만 보므로 채점이 아니라 진단용이다.
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_DB = HERE.parents[2] / "JJAIYA" / "data" / "office" / "office.sqlite3"


def load_questions() -> list[dict]:
    return [json.loads(l) for l in (HERE / "qualitative.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]


def table(write: bool) -> str:
    grades = json.loads((HERE / "qualitative_grades.json").read_text(encoding="utf-8"))
    out = [f"# 정성 문제 채점 ({grades['date']})", "", grades["setup"], "",
           "| 문제 | 과제 | 회사 | 얻은 점수 / 전체 | 꼭 필요한 항목(vital) |", "|---|---|---|---:|---:|"]
    detail, tot, ptot, vt, vtot = [], 0.0, 0, 0.0, 0
    for q in load_questions():
        g = grades["grades"][q["id"]]
        imp = {p["id"]: p["importance"] for p in q["checklist"]}
        got = sum(v[0] for v in g.values())
        vg = sum(v[0] for k, v in g.items() if imp[k] == "vital")
        vn = sum(1 for k in g if imp[k] == "vital")
        tot, ptot, vt, vtot = tot + got, ptot + len(g), vt + vg, vtot + vn
        out.append(f"| {q['id']} | {q['task']} | {q['company']} | {got:g} / {len(g)} | {vg:g} / {vn} |")
        detail += ["", f"## {q['id']} {q['company']}", "", f"> {q['question']}", "",
                   "| 항목 | 중요도 | 내용 | 점수 | 근거 |", "|---|---|---|:-:|---|"]
        detail += [f"| {p['id']} | {p['importance']} | {p['point']} | {g[p['id']][0]:g} | {g[p['id']][1]} |" for p in q["checklist"]]
        if q["forbidden"]:
            detail += ["", "금지 문장을 쓴 곳: 없음 (" + "; ".join(f["statement"] for f in q["forbidden"]) + ")"]
    out.append(f"| **합계** | | | **{tot:g} / {ptot}** ({tot / ptot * 100:.1f}%) | **{vt:g} / {vtot}** ({vt / vtot * 100:.1f}%) |")
    text = "\n".join(out + detail) + "\n"
    if write:
        (HERE / "qualitative_grades.md").write_text(text, encoding="utf-8")
    return text


def funnel(db: Path, runs: str | None = None) -> str:
    norm = lambda t: re.sub(r"\s+", "", t or "")
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    latest: dict[str, dict] = {}
    for _, raw in con.execute("select id, state from runs"):
        s = json.loads(raw)
        t = (s.get("request", {}).get("targets") or [{}])[0]
        if s.get("request", {}).get("mode") == "live" and s.get("report") and \
                s.get("created_at", "") >= latest.get(t.get("corp_code"), {}).get("created_at", ""):
            latest[t.get("corp_code")] = s
    by_q: dict[str, dict] = {}
    for pair in (runs.split(",") if runs else []):  # 'BQ-Q03=dd29c2d6,...' 문제마다 실행을 지정
        qid, prefix = pair.split("=")
        row = con.execute("select state from runs where id like ?", (prefix.strip() + "%",)).fetchone()
        if row:
            by_q[qid.strip()] = json.loads(row[0])
    steps = ["수집", "조사결과", "초안", "최종"]
    count = [0] * 4
    total = 0
    out = ["| 문제 | 항목 | " + " | ".join(steps) + " |", "|---|---|:-:|:-:|:-:|:-:|"]
    for q in load_questions():
        s = by_q.get(q["id"]) or latest.get(q["corp_code"])
        if not s:
            out.append(f"| {q['id']} | (이 회사의 실행이 없다) | | | | |")
            continue
        report = s["report"]
        body = report.split("### 원문 근거")[0]
        stages = [
            norm(" ".join(e.get("text", "") for v in s["evidences"].values() for e in v)),
            norm(" ".join(json.dumps(f, ensure_ascii=False) for v in s["findings"].values() for f in v)),
            norm(" ".join(s["drafts"].values())),
            norm(body[body.index("## 요약"):] if "## 요약" in body else body),
        ]
        for p in q["checklist"]:
            seen = ["O" if any(norm(t) in st for t in p["probes"]) else "-" for st in stages] if p["probes"] else ["·"] * 4  # 낱말이 없으면 판단하지 않는다
            for i, x in enumerate(seen):
                count[i] += x == "O"
            total += 1
            out.append(f"| {q['id']} | {p['id']} [{p['importance']}] {p['label']} | " + " | ".join(seen) + " |")
    out.append("")
    out.append(f"**항목 {total}개 중** " + " → ".join(f"{n} {c}개" for n, c in zip(steps, count)))
    return "\n".join(out)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["table", "funnel"])
    ap.add_argument("--db", type=Path, default=DEFAULT_DB)
    ap.add_argument("--runs", help="funnel에서 문제별 실행 지정: BQ-Q03=dd29c2d6,BQ-Q05=47916e56")
    args = ap.parse_args()
    print(table(write=True) if args.command == "table" else funnel(args.db, args.runs))


if __name__ == "__main__":
    main()
