"""벤치마크를 한꺼번에 돌리고 채점한다. JJAIYA 폴더에서 프로젝트 가상환경의 파이썬으로 실행한다.

    # 보고서 과제 17개 (숫자 + 정성)
    .venv\\Scripts\\python.exe -X utf8 evaluation\\report_bench\\run_bench.py report --name 첫실행 --actor 이름 --allow-api-calls
    # 정성 문항 18개를 질문 그대로
    .venv\\Scripts\\python.exe -X utf8 evaluation\\report_bench\\run_bench.py direct --name 질문실행 --actor 이름 --allow-api-calls
    # 이미 돌린 것 다시 채점만
    .venv\\Scripts\\python.exe -X utf8 evaluation\\report_bench\\run_bench.py report --name 첫실행 --grade-only

- 모델을 호출하므로 비용이 든다. --allow-api-calls 를 줘야 실행한다. --dry-run 은 무엇을 돌릴지만 보여 준다.
- 계획 승인은 --actor 이름으로 기록한다. 최종 승인은 하지 않는다.
- 실행 결과와 로그는 evaluation/report_bench/runs/<name>/ 에 남는다. 같은 --name 으로 다시 부르면 남은 것만 돌린다.
- 정성 채점은 저장소 루트 .env 의 ANTHROPIC_API_KEY 를 쓴다. --no-judge 를 주면 숫자만 채점한다(비용 없음).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DB = ROOT / "data" / "office" / "office.sqlite3"
MODELS = {"B": "deepseek", "C": "claude", "D": "claude", "E": "deepseek", "F": "claude"}
DONE = ("awaiting_final_approval", "completed")
RETRY = (None, "create_failed", "driver_error")
ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def questions() -> list[dict]:
    lines = (HERE / "qualitative.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def saved_runs() -> dict[str, dict]:
    if not DB.exists():
        return {}
    con = sqlite3.connect(DB.as_uri() + "?mode=ro", uri=True, timeout=60)
    try:
        return {d["run_id"]: d for d in (json.loads(s) for (s,) in con.execute("select state from runs"))}
    finally:
        con.close()


def load_requests(kind: str, only: str | None, limit: int) -> dict[str, dict]:
    folder = HERE / ("requests" if kind == "report" else "direct_requests")
    picked = set(only.split(",")) if only else None
    found = {}
    for path in sorted(folder.glob("*.json")):
        if picked and path.stem not in picked:
            continue
        req = read_json(path)
        req.setdefault("agent_models", MODELS)
        req.update(max_total_tokens=limit, max_llm_calls=300, max_execution_seconds=3600)
        found[path.stem] = req
    if not found:
        sys.exit(f"{folder}: 돌릴 요청이 없다")
    return found


class Batch:
    def __init__(self, out: Path, actor: str):
        self.out, self.actor, self.lock = out, actor, threading.Lock()
        self.path = out / "results.json"
        self.results = read_json(self.path) if self.path.exists() else {}

    def save(self, key: str, **values) -> None:
        with self.lock:
            self.results.setdefault(key, {}).update(values)
            write_json(self.path, self.results)

    def cli(self, key: str, step: str, *args: str) -> int:
        with open(self.out / f"{key}_{step}.log", "w", encoding="utf-8") as log:
            return subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "scripts" / "run_office.py"), *args],
                                  cwd=ROOT, env=ENV, stdin=subprocess.DEVNULL, stdout=log,
                                  stderr=subprocess.STDOUT).returncode

    def one(self, key: str, req: dict) -> None:
        path = self.out / f"{key}_request.json"
        write_json(path, req)
        before = set(saved_runs())

        def created() -> list[str]:
            return [i for i, d in saved_runs().items() if i not in before and d["request"]["request"] == req["request"]]

        # 윈도우에서 여러 개를 동시에 시작하면 이벤트 루프 생성이 가끔 실패해 다시 시도한다.
        for _ in range(3):
            self.cli(key, "create", "create", "--input", str(path), "--allow-api-calls")
            if created():
                break
        if not created():
            self.save(key, status="create_failed")
            print(key, "create_failed", f"({key}_create.log 확인)", flush=True)
            return
        run_id = created()[-1]
        self.save(key, run_id=run_id, company=req["targets"][0]["company"], status="created")
        for _ in range(3):
            if self.cli(key, "approve", "approve", run_id, "--stage", "plan", "--actor", self.actor) == 0:
                break
        for _ in range(2):
            self.cli(key, "advance", "advance", run_id, "--allow-api-calls")
            if saved_runs()[run_id]["status"] != "ready":
                break
        run = saved_runs()[run_id]
        error = (run.get("error") or {}).get("code", "")
        self.save(key, status=run["status"], tokens=(run.get("usage") or {}).get("total_tokens"), error=error)
        print(key, req["targets"][0]["company"], run_id[:8], run["status"], error, flush=True)

    def safe(self, item: tuple[str, dict]) -> None:
        key, req = item
        try:
            self.one(key, req)
        except Exception as exc:  # 한 건이 실패해도 나머지는 계속 돌린다.
            self.save(key, status="driver_error", error=repr(exc)[:200])
            print(key, "driver_error", repr(exc)[:200], flush=True)


def numbers(run_id: str) -> tuple[int, int, str] | None:
    out = subprocess.run([sys.executable, "-X", "utf8", str(HERE / "score.py"), "--db", str(DB), "--run", run_id[:8],
                          "--all-statuses"], capture_output=True, text=True, encoding="utf-8", env=ENV).stdout
    found = re.search(r"\*\*(\d+)/(\d+) 맞음, 감점 (\S+) → ", out)
    return (int(found[1]), int(found[2]), found[3]) if found else None


def judge(out: Path, pairs: dict[str, str]) -> dict:
    grades = {}
    for qid, run_id in pairs.items():
        target = out / f"judge_{qid}_{run_id[:8]}.json"
        for _ in range(3):  # 채점 모델이 형식을 어기면 judge.py가 죽으므로 문항마다 따로 부른다.
            if target.exists():
                break
            subprocess.run([sys.executable, "-X", "utf8", str(HERE / "judge.py"), "--db", str(DB), "--only", qid,
                            "--runs", f"{qid}={run_id[:8]}", "--out", str(target)],
                           capture_output=True, text=True, encoding="utf-8", env=ENV)
        if target.exists():
            grades.update(read_json(target)["grades"])
        else:
            print(qid, "정성 채점 실패 (ANTHROPIC_API_KEY 확인)")
    write_json(out / "qualitative_grades.json", grades)
    return grades


def grade(kind: str, out: Path, results: dict, use_judge: bool) -> None:
    runs = saved_runs()
    state = {key: runs[v["run_id"]] for key, v in results.items() if v.get("run_id") in runs}
    done = {key: run for key, run in state.items() if run["status"] in DONE}
    pairs = {}
    for q in questions():
        key = q["task"] if kind == "report" else q["id"]
        if key in done:
            pairs[q["id"]] = done[key]["run_id"]
    grades = judge(out, pairs) if use_judge else {}

    lines = [f"# {out.name} ({'보고서 과제' if kind == 'report' else '질문 직접 입력'})", "",
             "| 과제 | 회사 | 상태 | 숫자 | 정성 | 토큰 |", "|---|---|---|---|---|---:|"]
    right = total = 0
    score = full = 0.0
    for key in sorted(results):
        run = state.get(key)
        if run is None:
            lines.append(f"| {key} | - | 실행 없음 | - | - | - |")
            continue
        company = run["request"]["targets"][0]["company"]
        tokens = (run.get("usage") or {}).get("total_tokens") or 0
        num_text = qual_text = "-"
        if key in done and kind == "report":
            found = numbers(run["run_id"])
            if found:
                right, total = right + found[0], total + found[1]
                num_text = f"{found[0]}/{found[1]}" + ("" if found[2] == "0" else f" (감점 {found[2]})")
        ids = [q["id"] for q in questions() if (q["task"] if kind == "report" else q["id"]) == key]
        if ids and all(i in grades for i in ids):
            got = sum(v[0] for i in ids for v in grades[i].values())
            most = sum(len(grades[i]) for i in ids)
            score, full = score + got, full + most
            qual_text = f"{got:g}/{most}"
        status = "완주" if key in done else f"멈춤 ({(run.get('error') or {}).get('code') or run['status']})"
        lines.append(f"| {key} | {company} | {status} | {num_text} | {qual_text} | {tokens:,} |")
    used = sum((run.get("usage") or {}).get("total_tokens") or 0 for run in state.values())
    lines += ["", f"- 완주 {len(done)} / {len(results)}", f"- 숫자 {right}/{total}" if total else "- 숫자 채점 없음",
              f"- 정성 {score:g}/{full:g} (완주한 실행만)" if full else "- 정성 채점 없음", f"- 토큰 {used:,}"]
    (out / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"\n저장: {out / 'summary.md'}")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kind", choices=("report", "direct"), help="report=보고서 과제, direct=정성 문항을 질문 그대로")
    ap.add_argument("--name", required=True, help="이번 실행 이름 (결과 폴더 이름)")
    ap.add_argument("--actor", help="계획을 승인한 사람 이름")
    ap.add_argument("--limit", type=int, default=800000, help="실행당 토큰 상한 (기본 80만)")
    ap.add_argument("--workers", type=int, default=3, help="동시에 돌릴 개수")
    ap.add_argument("--only", help="일부만: RT-05,RT-14 또는 BQ-Q17,BQ-Q18")
    ap.add_argument("--allow-api-calls", action="store_true", help="실제 모델을 호출한다")
    ap.add_argument("--dry-run", action="store_true", help="돌릴 목록만 보여 준다")
    ap.add_argument("--grade-only", action="store_true", help="실행하지 않고 채점만")
    ap.add_argument("--no-judge", action="store_true", help="정성 채점을 건너뛴다")
    args = ap.parse_args()

    out = HERE / "runs" / args.name
    if args.grade_only:
        if not (out / "results.json").exists():
            sys.exit(f"{out}: 실행 기록이 없다")
        grade(args.kind, out, read_json(out / "results.json"), not args.no_judge)
        return

    requests = load_requests(args.kind, args.only, args.limit)
    if args.dry_run:
        for key, req in requests.items():
            print(key, req["targets"][0]["company"], f"상한 {req['max_total_tokens']:,}")
        print(f"{len(requests)}건")
        return
    if not args.allow_api_calls or not args.actor:
        sys.exit("실제로 돌리려면 --actor 이름 과 --allow-api-calls 가 필요하다 (--dry-run 으로 먼저 확인)")

    out.mkdir(parents=True, exist_ok=True)
    batch = Batch(out, args.actor)
    todo = [(k, r) for k, r in requests.items() if batch.results.get(k, {}).get("status") in RETRY]
    print(f"{len(todo)}건 실행, 동시에 {args.workers}개", flush=True)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(batch.safe, todo))
    grade(args.kind, out, batch.results, not args.no_judge)


if __name__ == "__main__":
    main()
