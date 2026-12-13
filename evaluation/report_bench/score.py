"""팀 시스템(JJAIYA)이 쓴 보고서를 정답(tasks.jsonl)과 맞춰 채점한다. 표준 라이브러리만 쓰고 API를 부르지 않는다.

    python evaluation/report_bench/score.py                      # JJAIYA 실행 기록에서 끝난 실행을 모두 채점
    python evaluation/report_bench/score.py --run 5eb1bfa9       # 실행 ID 앞부분으로 하나만
    python evaluation/report_bench/score.py --report r.md --task RT-01   # 파일로 저장한 보고서
    python evaluation/report_bench/score.py --json 결과.json       # 결과를 파일로도 저장

JJAIYA의 data/office/office.sqlite3는 읽기 전용으로만 연다. 쓰지 않는다.

채점 규칙
- 보고서의 표(계정·검증된 수치 장부)와 "영업이익률은 4.8%입니다" 같은 문장에서 지표 이름이 같은 숫자를 찾는다.
- 금액: 백만원으로 반올림해 정답과 같으면 맞음. 보고서가 억원·조원 단위면 그 단위의 반올림 범위 안이면 맞음.
- 비율: 정답(소수 넷째 자리)과 0.05 이내면 맞음. 보고서가 소수 둘째 자리까지 적어도 공정하다.
- 같은 이름의 숫자가 여러 개면 하나라도 맞으면 맞음. 다른 값도 있으면 '확인' 칸에 적으니 사람이 본다.
- 이 회사에 없는 지표(금융사의 매출액 등)에 숫자가 있으면 지어낸 것으로 보고 하나당 1점을 뺀다. 점수는 0 밑으로 내려가지 않는다.
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_DB = HERE.parents[2] / "JJAIYA" / "data" / "office" / "office.sqlite3"

# 보고서에 나오는 이름들. 띄어쓰기는 지우고 비교한다
ALIASES = {
    "revenue": ["매출액"],
    "operating_profit": ["영업이익", "영업이익(손실)"],
    "net_income": ["당기순이익", "당기순이익(손실)", "당기순손익"],
    "total_assets": ["자산총계"],
    "total_liabilities": ["부채총계"],
    "total_equity": ["자본총계"],
    "current_assets": ["유동자산"],
    "current_liabilities": ["유동부채"],
    "operating_cash_flow": ["영업활동현금흐름"],
    "investing_cash_flow": ["투자활동현금흐름"],
    "financing_cash_flow": ["재무활동현금흐름"],
    "cash_and_equivalents": ["현금및현금성자산"],
    "operating_margin": ["영업이익률"],
    "roe": ["ROE", "자기자본이익률", "자기자본이익률(ROE)"],
    "debt_ratio": ["부채비율"],
    "current_ratio": ["유동비율"],
}
LABEL_TO_METRIC = {re.sub(r"\s+", "", a): m for m, names in ALIASES.items() for a in names}
SCALE = {"원": Decimal(1), "천원": Decimal(10 ** 3), "백만원": Decimal(10 ** 6), "억원": Decimal(10 ** 8), "조원": Decimal(10 ** 12)}
NUMBER = r"[-−△(]?\s*\d[\d,]*(?:\.\d+)?\)?"


def norm(text: str) -> str:
    return re.sub(r"\s+", "", text.replace("**", "").replace("`", ""))


def to_decimal(raw: str) -> Decimal | None:
    neg = raw.strip().startswith(("-", "−", "△", "("))
    digits = re.sub(r"[^\d.]", "", raw)
    try:
        value = Decimal(digits)
    except InvalidOperation:
        return None
    return -value if neg else value


@dataclass
class Found:
    value: Decimal          # 보고서에 적힌 숫자 그대로
    unit: str               # '%' 또는 원·백만원·억원·조원
    where: str              # 어디서 찾았는지(사람이 확인할 때 쓴다)


def find_numbers(report: str, year: int) -> dict[str, list[Found]]:
    """보고서에서 지표 이름별로 숫자 후보를 모은다."""
    found: dict[str, list[Found]] = {}
    unit_now = "원"
    header: list[str] = []
    # 보고서 뒤쪽 '원문 근거'에는 공시 원문 인용과 에이전트 대화가 길게 붙는다. 시스템이 쓴 본문만 읽는다
    body = report.split("### 원문 근거")[0]
    for line in body.splitlines():
        stripped = line.strip()
        if stripped.startswith(">") or '"speech"' in stripped:
            continue
        if m := re.search(r"단위\s*[:：]\s*(원|천원|백만원|억원|조원)", stripped):
            unit_now = m.group(1)
        if stripped.startswith("|"):
            cells = [c.strip() for c in stripped.strip("|").split("|")]
            if all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                continue
            if not any(norm(c) in LABEL_TO_METRIC for c in cells[:2]):
                if norm(cells[0]) in ("계정", "구분", "항목", "과목"):
                    header = cells  # 제목 줄: 몇 번째 칸이 해당 연도인지 알려 준다
                continue
            for idx in (0, 1):
                metric = LABEL_TO_METRIC.get(norm(cells[idx])) if idx < len(cells) else None
                if not metric:
                    continue
                col = next((j for j, h in enumerate(header) if f"{year}년" in h and j > idx), idx + 1)
                if col >= len(cells):
                    continue
                cell = cells[col]
                pct = re.match(rf"\s*({NUMBER})\s*%", cell)
                if pct and (v := to_decimal(pct.group(1))) is not None:
                    found.setdefault(metric, []).append(Found(v, "%", f"표: {stripped[:70]}"))
                    break
                amount = re.match(rf"\s*({NUMBER})\s*(백만원|억원|조원|천원|원)?", cell)
                if amount and (v := to_decimal(amount.group(1))) is not None:
                    found.setdefault(metric, []).append(Found(v, amount.group(2) or unit_now, f"표: {stripped[:70]}"))
                break
            continue
        header = []
        for label, metric in LABEL_TO_METRIC.items():
            spaced = r"\s*".join(map(re.escape, label))
            pattern = rf"{spaced}\s*(?:은|는|이|가)?\s*({NUMBER})\s*(%|백만원|억원|조원|천원|원)(?!\s*(?:증가|감소|늘|줄|증감|상승|하락|개선|악화|차이|변동))"
            for m in re.finditer(pattern, stripped):
                v = to_decimal(m.group(1))
                if v is not None:
                    found.setdefault(metric, []).append(Found(v, m.group(2), f"문장: {stripped[:70]}"))
    return found


def right(cell: dict, f: Found) -> bool:
    gold = cell["gold"]
    exact = Decimal(gold["value"])
    if cell["kind"] == "pct":
        return f.unit == "%" and abs(f.value - exact) <= Decimal("0.05")
    if f.unit == "%":
        return False
    scale = SCALE[f.unit]
    if scale <= 10 ** 6:
        shown = (f.value * scale / Decimal(10 ** 6)).quantize(Decimal(1), rounding=ROUND_HALF_UP)
        return str(shown) == gold["rounded"]
    return abs(f.value * scale - exact) <= scale / 2  # 억원·조원: 그 단위의 반올림 범위 안


def show(f: Found) -> str:
    return f"{f.value:,.2f}".rstrip("0").rstrip(".") + (f.unit if f.unit == "%" else f" {f.unit}")


@dataclass
class Result:
    task: dict
    rows: list[dict] = field(default_factory=list)
    fabricated: list[str] = field(default_factory=list)
    run_id: str = ""
    note: str = ""

    @property
    def correct(self) -> int:
        return sum(r["verdict"] == "O" for r in self.rows)

    @property
    def total(self) -> int:
        return len(self.rows)

    @property
    def score(self) -> int:
        return max(0, self.correct - len(self.fabricated))


def score_report(task: dict, report: str, run_id: str = "") -> Result:
    year = task["office_request"]["targets"][0]["fiscal_year"]
    found = find_numbers(report, year)
    result = Result(task, run_id=run_id)
    for cell in task["cells"]:
        want_pct = cell["kind"] == "pct"
        cands = [f for f in found.get(cell["metric"], []) if (f.unit == "%") == want_pct]
        hits = [f for f in cands if right(cell, f)]
        near = lambda f: cell["kind"] == "pct" and any(abs(f.value - h.value) <= Decimal("0.1") for h in hits)
        others = sorted({show(f) for f in cands if f not in hits and not near(f)})
        if hits:
            verdict, got = "O", show(hits[0])
        elif cands:
            verdict, got = "X", show(cands[0])
        else:
            verdict, got = "없음", ""
        result.rows.append({"metric": cell["metric"], "label": cell["label"], "gold": cell["gold"]["rounded"],
                            "unit": cell["gold"]["answer_unit"], "got": got, "verdict": verdict,
                            "check": ("다른 값도 있음: " + ", ".join(others)) if hits and others else ""})
    for na in task["not_applicable"]:
        want_pct = na["metric"] in ("operating_margin", "roe", "debt_ratio", "current_ratio")
        cands = [f for f in found.get(na["metric"], []) if (f.unit == "%") == want_pct]
        if cands:
            result.fabricated.append(f"{na['label']} {show(cands[0])}")
    return result


def load_tasks() -> dict[tuple[str, str], dict]:
    tasks = [json.loads(l) for l in (HERE / "tasks.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    return {(t["corp_code"], t["scope"]): t for t in tasks if t["scored"]}


def runs_from_db(db: Path, prefix: str | None):
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    for run_id, raw in con.execute("select id, state from runs"):
        if prefix and not run_id.startswith(prefix):
            continue
        yield run_id, json.loads(raw)


def render(results: list[Result]) -> str:
    out = []
    for r in results:
        t = r.task
        out += [f"## {t['id']} {t['company']}" + (f"  (실행 {r.run_id[:8]})" if r.run_id else ""), ""]
        if r.note:
            out += [f"- {r.note}", ""]
        out += ["| 지표 | 정답 | 보고서 | 판정 | 확인 |", "|---|---:|---:|:-:|---|"]
        out += [f"| {x['label']} | {x['gold']} {x['unit']} | {x['got']} | {x['verdict']} | {x['check']} |" for x in r.rows]
        if r.fabricated:
            out += ["", "지어낸 값(1개당 1점 감점): " + ", ".join(r.fabricated)]
        out += ["", f"**{r.correct}/{r.total} 맞음, 감점 {len(r.fabricated)} → {r.score}점**", ""]
    total = sum(r.score for r in results)
    full = sum(r.total for r in results)
    out.append(f"# 합계 {total} / {full}점 (과제 {len(results)}개)" + (f" = {total / full * 100:.1f}%" if full else ""))
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", type=Path, default=DEFAULT_DB, help="JJAIYA office.sqlite3 (기본: 옆 폴더의 JJAIYA)")
    ap.add_argument("--run", help="실행 ID 앞부분")
    ap.add_argument("--report", type=Path, help="보고서 파일(.md). --task와 같이 쓴다")
    ap.add_argument("--task", help="예: RT-01")
    ap.add_argument("--all-statuses", action="store_true", help="끝나지 않은 실행도 채점한다(기본은 completed만)")
    ap.add_argument("--json", type=Path, help="결과를 저장할 파일")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    tasks = load_tasks()
    results: list[Result] = []
    skipped = 0
    if args.report:
        by_id = {t["id"]: t for t in tasks.values()}
        if args.task not in by_id:
            sys.exit(f"--task는 {', '.join(sorted(by_id))} 중 하나여야 한다")
        results.append(score_report(by_id[args.task], args.report.read_text(encoding="utf-8")))
    else:
        if not args.db.exists():
            sys.exit(f"실행 기록이 없다: {args.db}")
        latest: dict[str, tuple[str, dict]] = {}
        for run_id, state in runs_from_db(args.db, args.run):
            target = (state.get("request", {}).get("targets") or [{}])[0]
            task = tasks.get((target.get("corp_code"), target.get("scope")))
            if not task or state.get("request", {}).get("mode") != "live":
                skipped += 1
                continue
            if state.get("status") != "completed" and not args.all_statuses:
                skipped += 1
                continue
            # 같은 과제를 여러 번 돌렸으면 가장 나중 실행만 본다
            if task["id"] not in latest or state.get("created_at", "") >= latest[task["id"]][1].get("created_at", ""):
                latest[task["id"]] = (run_id, state)
        by_id = {t["id"]: t for t in tasks.values()}
        for tid in sorted(latest):
            run_id, state = latest[tid]
            report = state.get("report") or ""
            res = score_report(by_id[tid], report, run_id)
            if not report:
                res.note = "보고서가 비어 있다(실행이 끝나지 않았거나 실패)"
            elif state.get("status") != "completed":
                res.note = f"실행 상태 {state.get('status')}"
            results.append(res)
    if not results:
        print(f"채점할 실행이 없다(건너뜀 {skipped}개: 과제에 없는 회사·모의 실행·끝나지 않은 실행).")
        return 1
    print(render(results))
    if skipped:
        print(f"\n(채점하지 않은 실행 {skipped}개: 과제에 없는 회사·모의 실행·끝나지 않은 실행)")
    if args.json:
        args.json.write_text(json.dumps([{"task": r.task["id"], "run": r.run_id, "correct": r.correct, "total": r.total,
                                          "fabricated": r.fabricated, "score": r.score, "rows": r.rows} for r in results],
                                        ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
