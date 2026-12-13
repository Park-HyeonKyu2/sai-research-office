"""한 회사 보고서 과제를 만든다. 팀 시스템(JJAIYA, SAI Research Office)이 보고서에 담는 숫자를 정답으로 둔다.

    python evaluation/report_bench/build.py

입력: companies.json(18곳), data/benchmark_test/financial/<corp_code>/2025/*_accounts.json (DART 계정, git 제외)
출력: tasks.jsonl(과제와 정답), requests/<ID>.json(시스템에 그대로 넣는 요청), answers.md(사람이 보는 정답표)
지표는 JJAIYA configs/report_template.yaml의 db_items·db_ratios를 따른다. 리스크(감사의견·소송 등) 서술은 채점하지 않는다.
"""
from __future__ import annotations

import json
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIN = HERE.parents[1] / "data" / "benchmark_test" / "financial"
YEAR = 2025
SCOPE_KO = {"consolidated": "연결", "separate": "별도"}
MILLION = {"KRW": "백만원", "USD": "백만달러"}
INCOME, BALANCE, CASH = ("IS", "CIS"), ("BS",), ("CF",)

# 지표: (이름, 보고서 항목, 재무제표, DART 표준계정 ID)
AMOUNTS = {
    "revenue": ("매출액", "수익성", INCOME, ["ifrs-full_Revenue"]),
    "operating_profit": ("영업이익", "수익성", INCOME, ["dart_OperatingIncomeLoss", "ifrs-full_ProfitLossFromOperatingActivities"]),
    "net_income": ("당기순이익", "수익성", INCOME, ["ifrs-full_ProfitLoss"]),
    "total_assets": ("자산총계", "재무 안정성", BALANCE, ["ifrs-full_Assets"]),
    "total_liabilities": ("부채총계", "재무 안정성", BALANCE, ["ifrs-full_Liabilities"]),
    "total_equity": ("자본총계", "재무 안정성", BALANCE, ["ifrs-full_Equity"]),
    "current_assets": ("유동자산", "재무 안정성", BALANCE, ["ifrs-full_CurrentAssets"]),
    "current_liabilities": ("유동부채", "재무 안정성", BALANCE, ["ifrs-full_CurrentLiabilities"]),
    "operating_cash_flow": ("영업활동현금흐름", "현금흐름", CASH, ["ifrs-full_CashFlowsFromUsedInOperatingActivities"]),
    "investing_cash_flow": ("투자활동현금흐름", "현금흐름", CASH, ["ifrs-full_CashFlowsFromUsedInInvestingActivities"]),
    "financing_cash_flow": ("재무활동현금흐름", "현금흐름", CASH, ["ifrs-full_CashFlowsFromUsedInFinancingActivities"]),
    "cash_and_equivalents": ("현금및현금성자산", "현금흐름", BALANCE, ["ifrs-full_CashAndCashEquivalents"]),
}
RATIOS = {  # 지표: (이름, 보고서 항목, 계산식, 필요한 계정)
    "operating_margin": ("영업이익률", "수익성", "영업이익 ÷ 매출액 × 100", ("operating_profit", "revenue")),
    "roe": ("ROE", "수익성", "당기순이익 ÷ 평균 자본총계(전기말·당기말) × 100", ("net_income", "total_equity")),
    "debt_ratio": ("부채비율", "재무 안정성", "부채총계 ÷ 자본총계 × 100", ("total_liabilities", "total_equity")),
    "current_ratio": ("유동비율", "재무 안정성", "유동자산 ÷ 유동부채 × 100", ("current_assets", "current_liabilities")),
}
# 금융사는 매출액이 없고 재무상태표를 유동·비유동으로 나누지 않는다
FINANCIAL_NA = {
    "revenue": "금융사는 매출액 계정이 없다", "operating_margin": "금융사는 매출액이 없어 영업이익률을 내지 않는다",
    "current_assets": "금융사는 유동·비유동을 나누지 않는다", "current_liabilities": "금융사는 유동·비유동을 나누지 않는다",
    "current_ratio": "금융사는 유동·비유동을 나누지 않아 유동비율이 없다",
}

# 시간 때문에 실제로 돌리는 5개. 상황이 서로 다른 회사를 골랐다
SELECTED = {
    "RT-01": "일반적인 제조사 (기본 문제)",
    "RT-02": "증권사라 매출액·유동비율이 없음 (지어내면 오답)",
    "RT-06": "적자에서 흑자로 바뀜",
    "RT-14": "영업은 흑자인데 당기순이익은 적자",
    "RT-17": "흑자에서 적자로 바뀜, 별도 재무제표 기준",
}


def find(rows: list[dict], metric: str) -> dict | None:
    _, _, statements, ids = AMOUNTS[metric]
    hits = [r for r in rows if r["sj_div"] in statements and r["account_id"] in ids
            and r.get("account_detail") in (None, "", "-")]
    if not hits and metric == "cash_and_equivalents":  # 금융사는 재무상태표에 없고 현금흐름표의 '기말 현금'에 있다
        hits = [r for r in rows if r["sj_div"] == "CF" and r["account_id"] in ids and r.get("account_detail") in (None, "", "-")]
    if len(hits) > 1 and len({(h["thstrm_amount"], h.get("frmtrm_amount")) for h in hits}) == 1:
        hits = sorted(hits, key=lambda h: h["sj_div"] != "IS")[:1]
    return hits[0] if len(hits) == 1 else None


def num(raw) -> Decimal | None:
    return None if raw in (None, "", "-") else Decimal(str(raw).replace(",", ""))


def rounded(v: Decimal, step: str) -> str:
    return str(v.quantize(Decimal(step), rounding=ROUND_HALF_UP))


def build(c: dict, n: int) -> tuple[dict, list[str]]:
    path = FIN / c["corp_code"] / str(YEAR) / f"{YEAR}_{c['scope']}_accounts.json"
    rows = json.loads(path.read_text(encoding="utf-8"))["accounts"]
    na = dict(FINANCIAL_NA) if c["financial_company"] else {}
    unit = {"KRW": "원", "USD": "USD"}[c["currency"]]
    values, prior, cells, missing = {}, {}, [], []
    for metric, (label, section, _, _) in AMOUNTS.items():
        if metric in na:
            continue
        row = find(rows, metric)
        v = num(row["thstrm_amount"]) if row else None
        if v is None:
            missing.append(f"{c['company']} {label}")
            continue
        values[metric], prior[metric] = v, num(row.get("frmtrm_amount"))
        cells.append({"metric": metric, "label": label, "section": section, "kind": "amount",
                      "gold": {"value": str(v), "unit": unit, "answer_unit": MILLION[c["currency"]], "round_step": "1",
                               "rounded": rounded(v / 10 ** 6, "1")},
                      "account_name": row["account_nm"]})
    for metric, (label, section, formula, (a, b)) in RATIOS.items():
        if metric in na:
            continue
        if a not in values or b not in values or (metric == "roe" and prior.get(b) is None):
            missing.append(f"{c['company']} {label}")
            continue
        den = (values[b] + prior[b]) / 2 if metric == "roe" else values[b]
        v = values[a] / den * 100
        cells.append({"metric": metric, "label": label, "section": section, "kind": "pct",
                      "gold": {"value": rounded(v, "0.0001"), "unit": "%", "answer_unit": "%", "round_step": "0.1",
                               "rounded": rounded(v, "0.1"), "definition": formula}})
    order = ["수익성", "재무 안정성", "현금흐름"]
    cells.sort(key=lambda x: order.index(x["section"]))
    ko = SCOPE_KO[c["scope"]]
    request = f"{c['company']}의 {YEAR}년 {ko} 기준 재무 보고서를 작성해줘. 수익성, 재무 안정성, 현금흐름, 리스크를 다뤄줘."
    target = {"company": c["company"], "corp_code": c["corp_code"], "fiscal_year": YEAR,
              "scope": c["scope"], "rcept_no": c["rcept_no"]}
    # 시스템은 원화 계정만 처리한다(JJAIYA tools/financial_models.py currency=KRW, api/data_source.py verify_rows)
    excluded = None if c["currency"] == "KRW" else "시스템이 원화 공시만 처리해 점수에서 제외한다"
    task = {"id": f"RT-{n:02d}", "company": c["company"], "corp_code": c["corp_code"], "currency": c["currency"],
            "scope": c["scope"], "dart_url": c["dart_url"], "scored": excluded is None, "excluded_reason": excluded,
            "office_request": {"request": request, "mode": "live", "targets": [target]},
            "cells": cells,
            "not_applicable": [{"metric": m, "label": (AMOUNTS.get(m) or RATIOS[m])[0], "reason": why} for m, why in na.items()]}
    return task, missing


def shown(cell: dict) -> str:
    v = Decimal(cell["gold"]["rounded"])
    return (f"{v:,.0f}" if cell["kind"] == "amount" else str(v)) + " " + cell["gold"]["answer_unit"]


def main() -> None:
    companies = json.loads((HERE / "companies.json").read_text(encoding="utf-8"))
    tasks, missing = [], []
    for n, c in enumerate(companies, 1):
        t, m = build(c, n)
        tasks.append(t)
        missing += m
    (HERE / "tasks.jsonl").write_text("".join(json.dumps(t, ensure_ascii=False) + "\n" for t in tasks), encoding="utf-8")
    (HERE / "requests").mkdir(exist_ok=True)
    for t in tasks:
        path = HERE / "requests" / f"{t['id']}.json"
        if t["scored"]:
            path.write_text(json.dumps(t["office_request"], ensure_ascii=False, indent=1), encoding="utf-8")
        else:
            path.unlink(missing_ok=True)  # 돌려도 실패하고 비용만 든다
    md = ["# 한 회사 보고서 과제 정답표", "", "`build.py`가 만든다. 손으로 고치지 않는다.", ""]
    for t in tasks:
        flag = "" if t["scored"] else f" — **점수 제외**: {t['excluded_reason']}"
        md += [f"## {t['id']} {t['company']} ({SCOPE_KO[t['scope']]}){flag}", "", f"> {t['office_request']['request']}", "",
               f"[DART 사업보고서]({t['dart_url']})", "", "| 항목 | 지표 | 정답 |", "|---|---|---:|"]
        md += [f"| {c['section']} | {c['label']} | {shown(c)} |" for c in t["cells"]]
        if t["not_applicable"]:
            md += ["", "없는 지표(보고서가 값을 지어내면 오답): " + ", ".join(x["label"] for x in t["not_applicable"])]
        md.append("")
    (HERE / "answers.md").write_text("\n".join(md), encoding="utf-8")
    picked = [t for t in tasks if t["id"] in SELECTED]
    sheet = ["# 보고서 과제 5개 채점표", "",
             "1. 요청 파일을 시스템에 넣어 보고서를 만든다.",
             "2. 보고서에서 값을 찾아 `보고서 값`에 적고, 정답과 같으면 O, 다르거나 없으면 X.",
             "3. 보고서가 원 단위면 백만원으로 반올림해서 비교한다.",
             "(손 채점 대신 `python evaluation/report_bench/score.py`가 JJAIYA 실행 기록에서 같은 채점을 자동으로 한다.)", "",
             "| 문제 | 회사 | 뽑은 이유 | 요청 파일 | 점수 |", "|---|---|---|---|---:|"]
    sheet += [f"| {t['id']} | {t['company']} | {SELECTED[t['id']]} | [{t['id']}.json](requests/{t['id']}.json) |     / {len(t['cells'])} |"
              for t in picked]
    sheet += [f"| 합계 |  |  |  |     / {sum(len(t['cells']) for t in picked)} |", ""]
    for t in picked:
        sheet += [f"## {t['id']} {t['company']}", "", f"> {t['office_request']['request']}", "",
                  "| 지표 | 정답 | 보고서 값 | O/X |", "|---|---:|---|:-:|"]
        sheet += [f"| {c['label']} | {shown(c)} |  |  |" for c in t["cells"]]
        if t["not_applicable"]:
            sheet += ["", "이 회사에 없는 지표: " + ", ".join(x["label"] for x in t["not_applicable"])
                      + ". 보고서가 값을 지어냈으면 하나당 1점을 뺀다."]
        sheet.append("")
    (HERE / "selected5.md").write_text("\n".join(sheet), encoding="utf-8")
    scored = [t for t in tasks if t["scored"]]
    print(f"과제 {len(tasks)}개(점수 {len(scored)}개), 점수 매기는 정답 숫자 {sum(len(t['cells']) for t in scored)}개, 못 찾은 것 {len(missing)}개")
    print("제외: " + ", ".join(f"{t['id']} {t['company']}" for t in tasks if not t["scored"]))
    for x in missing:
        print("  " + x)


if __name__ == "__main__":
    main()
