#!/usr/bin/env python3
"""Run reproducible Antigravity `/goal` vs. `floating-loop` benchmarks."""

from __future__ import annotations

import argparse
import dataclasses
import json
import os
import platform
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List

BENCH_DIR = Path(__file__).resolve().parent
REPO_ROOT = BENCH_DIR.parent
if str(BENCH_DIR) not in sys.path:
    sys.path.insert(0, str(BENCH_DIR))

from harness import (  # noqa: E402
    LOOP_CTL,
    ScenarioSpec,
    init_git_repo,
    run_floating_loop_arm,
    run_goal_arm,
    utc_now_iso,
)
from scenarios import ALL_SCENARIOS  # noqa: E402


def _cmd_out(cmd: List[str]) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=10).stdout.strip()
    except Exception:
        return "unknown"


def _atomic_write_json(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def run_dry_checks(scenarios: List[ScenarioSpec]) -> int:
    """Validate every scenario repo, PRD schema, and baseline holdout grader offline (zero API calls)."""
    print(f"Dry-run checking {len(scenarios)} benchmark scenario(s) offline...")
    for spec in scenarios:
        with tempfile.TemporaryDirectory(prefix=f"fl-dry-{spec.id}-") as tmp:
            repo = Path(tmp) / "repo"
            init_git_repo(repo, spec.starter_files)

            # Validate prd.json strictly whenever the scenario defines one
            if spec.prd_data is not None:
                prd_file = repo / "prd.json"
                prd_file.write_text(json.dumps(spec.prd_data, indent=2) + "\n", encoding="utf-8")
                v = subprocess.run(
                    [sys.executable, str(LOOP_CTL), "validate-prd", str(prd_file), "--strict", "--json"],
                    capture_output=True,
                    text=True,
                )
                if v.returncode != 0:
                    sys.stderr.write(f"FAIL [{spec.id}]: PRD validation failed:\n{v.stdout}\n{v.stderr}\n")
                    return 1

            # Confirm baseline metric command works for autoresearch
            if spec.metric_cmd:
                m = subprocess.run(spec.metric_cmd, shell=True, cwd=str(repo), capture_output=True, text=True)
                if m.returncode != 0:
                    sys.stderr.write(f"FAIL [{spec.id}]: Baseline metric_cmd failed:\n{m.stdout}\n{m.stderr}\n")
                    return 1

            # Confirm holdout grader executes cleanly against starter repo
            assert spec.grader is not None, f"{spec.id} missing grader"
            grade = spec.grader(repo, {"arm": "baseline", "exit_code": 0, "telemetry": {}})
            if spec.id in ("s1", "s2", "s5") and grade.passed:
                sys.stderr.write(f"FAIL [{spec.id}]: Starter repo unexpectedly passed holdout grader!\n")
                return 1
            print(
                f"  OK {spec.id} ({spec.short_title}): mode={spec.fl_mode}, "
                f"baseline_holdout={grade.tests_passed}/{grade.tests_total}, "
                f"baseline_metric={grade.metric_value}"
            )
    print("All benchmark dry-run checks passed.")
    return 0


def run_preflight(model: str) -> int:
    """Quick 1-turn live pre-flight verifying `/goal` expansion & telemetry capture."""
    with tempfile.TemporaryDirectory(prefix="fl-preflight-") as tmp:
        repo = Path(tmp) / "repo"
        init_git_repo(repo, {"README.md": "# Preflight\n"})
        spec = ScenarioSpec(
            id="preflight",
            title="Preflight",
            short_title="Preflight",
            fl_mode="stop",
            fl_mode_label="Stop Hook",
            description="Pre-flight check",
            goal_prompt="Create preflight.txt containing exactly 'ok' and verify it exists.",
            starter_files={"README.md": "# Preflight\n"},
            goal_timeout_s=90,
        )
        tlog = Path(tmp) / "tel.jsonl"
        res = run_goal_arm(spec, repo, model=model, telemetry_log=tlog, timeout_s=90)
        ok = (repo / "preflight.txt").is_file() and res["telemetry"]["peak_context_tokens"] > 0
        print(json.dumps({"ok": ok, "wall_seconds": res["wall_seconds"], "telemetry": res["telemetry"]}, indent=2))
        return 0 if ok else 1


def main() -> int:
    p = argparse.ArgumentParser(description="Run reproducible Antigravity /goal vs. floating-loop benchmarks")
    p.add_argument("--scenarios", default="all", help="Comma-separated scenario IDs (s1,s2,s3,s4,s5) or 'all'")
    p.add_argument("--model", default="gemini-4-neon-high", help="Antigravity model slug (from `agy models`)")
    p.add_argument("--trials", type=int, default=1, help="Number of trials per scenario (default: 1)")
    p.add_argument("--timeout", type=int, default=0, help="Optional global per-arm timeout override in seconds")
    p.add_argument("--output", default=str(BENCH_DIR / "results" / "latest.json"), help="Output JSON results path")
    p.add_argument("--dry-run", action="store_true", help="Validate all scenarios and graders offline (no API calls)")
    p.add_argument("--preflight-only", action="store_true", help="Run a single live /goal telemetry pre-flight check")
    p.add_argument("--resume", action="store_true", help="Resume and append to existing --output JSON file")
    args = p.parse_args()

    by_id = {s.id: s for s in ALL_SCENARIOS}
    if args.scenarios.strip().lower() == "all":
        selected = list(ALL_SCENARIOS)
    else:
        ids = [x.strip() for x in args.scenarios.split(",") if x.strip()]
        unknown = [x for x in ids if x not in by_id]
        if unknown:
            sys.stderr.write(f"Error: Unknown scenario ID(s): {unknown}. Valid: {list(by_id)}\n")
            return 1
        selected = [by_id[x] for x in ids]

    if args.dry_run:
        return run_dry_checks(selected)
    if args.preflight_only:
        return run_preflight(args.model)

    out_path = Path(args.output).resolve()
    report: Dict[str, Any]
    if args.resume and out_path.is_file():
        report = json.loads(out_path.read_text(encoding="utf-8"))
    else:
        report = {
            "meta": {
                "timestamp": utc_now_iso(),
                "model": args.model,
                "trials_requested": args.trials,
                "agy_version": _cmd_out(["agy", "--version"]),
                "git_commit": _cmd_out(["git", "-C", str(REPO_ROOT), "rev-parse", "--short", "HEAD"]),
                "os": f"{platform.system()} {platform.release()} ({platform.machine()})",
                "python_version": platform.python_version(),
            },
            "scenarios": {},
        }

    for spec in selected:
        sc_entry = report["scenarios"].setdefault(
            spec.id,
            {
                "id": spec.id,
                "title": spec.title,
                "short_title": spec.short_title,
                "fl_mode": spec.fl_mode,
                "fl_mode_label": spec.fl_mode_label,
                "description": spec.description,
                "trials": [],
            },
        )
        done_trial_nums = {int(t["trial"]) for t in sc_entry["trials"]}

        for trial_idx in range(1, args.trials + 1):
            if trial_idx in done_trial_nums:
                print(f"[SKIP] {spec.id} trial {trial_idx}/{args.trials} already recorded.")
                continue

            print(f"\n==================================================================")
            print(f"  BENCHMARK {spec.id.upper()}: {spec.title} (trial {trial_idx}/{args.trials}, model={args.model})")
            print(f"==================================================================")

            with tempfile.TemporaryDirectory(prefix=f"fl-bench-{spec.id}-t{trial_idx}-") as tmp:
                tmp_path = Path(tmp)

                # Arm 1: Stock Antigravity /goal
                goal_repo = tmp_path / "goal-repo"
                init_git_repo(goal_repo, spec.starter_files)
                goal_log = tmp_path / "goal-telemetry.jsonl"
                print(f"  -> Running Arm 1: stock agy /goal (timeout={args.timeout or spec.goal_timeout_s}s)...", flush=True)
                goal_run = run_goal_arm(
                    spec,
                    goal_repo,
                    model=args.model,
                    telemetry_log=goal_log,
                    timeout_s=args.timeout or None,
                )
                assert spec.grader is not None
                goal_grade = dataclasses.asdict(spec.grader(goal_repo, goal_run))
                print(
                    f"     /goal result: pass={goal_grade['passed']} ({goal_grade['tests_passed']}/{goal_grade['tests_total']}) "
                    f"wall={goal_run['wall_seconds']}s peak_ctx={goal_run['telemetry']['peak_context_tokens']:,} "
                    f"billable_tok={goal_run['telemetry']['billable_total_tokens']:,} "
                    f"metric={goal_grade['metric_value']}",
                    flush=True,
                )

                # Arm 2: floating-loop
                fl_repo = tmp_path / "fl-repo"
                init_git_repo(fl_repo, spec.starter_files)
                fl_log = tmp_path / "fl-telemetry.jsonl"
                print(f"  -> Running Arm 2: floating-loop ({spec.fl_mode_label}, timeout={args.timeout or spec.fl_timeout_s}s)...", flush=True)
                fl_run = run_floating_loop_arm(
                    spec,
                    fl_repo,
                    model=args.model,
                    telemetry_log=fl_log,
                    timeout_s=args.timeout or None,
                )
                fl_grade = dataclasses.asdict(spec.grader(fl_repo, fl_run))
                print(
                    f"     floating-loop result: pass={fl_grade['passed']} ({fl_grade['tests_passed']}/{fl_grade['tests_total']}) "
                    f"wall={fl_run['wall_seconds']}s peak_ctx={fl_run['telemetry']['peak_context_tokens']:,} "
                    f"billable_tok={fl_run['telemetry']['billable_total_tokens']:,} "
                    f"metric={fl_grade['metric_value']}",
                    flush=True,
                )

                trial_record = {
                    "trial": trial_idx,
                    "timestamp": utc_now_iso(),
                    "goal": {"run": goal_run, "grade": goal_grade},
                    "floating_loop": {"run": fl_run, "grade": fl_grade},
                }
                sc_entry["trials"].append(trial_record)
                report["meta"]["updated_at"] = utc_now_iso()
                _atomic_write_json(out_path, report)
                print(f"  Saved trial checkpoint -> {out_path}", flush=True)

    print(f"\nBenchmark run complete. Raw results: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
