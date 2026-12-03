#!/usr/bin/env python3
"""Render verified benchmark results into docs/BENCHMARKS.md and README.md summary block."""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path
from typing import Any, Dict, List

BENCH_DIR = Path(__file__).resolve().parent
REPO_ROOT = BENCH_DIR.parent
START_MARKER = "<!-- BENCHMARKS:START -->"
END_MARKER = "<!-- BENCHMARKS:END -->"


def _median(vals: List[float]) -> float:
    return float(statistics.median(vals)) if vals else 0.0


def _fmt_tok(n: float) -> str:
    if n >= 1_000_000:
        return f"{n / 1_000_000:.2f}M"
    if n >= 1_000:
        return f"{n / 1_000:.1f}k"
    return f"{int(round(n))}"


def _fmt_sec(s: float) -> str:
    if s >= 60:
        mins = int(s // 60)
        rem = int(round(s - mins * 60))
        return f"{mins}m {rem:02d}s"
    return f"{s:.1f}s"


def summarize_arm(trials: List[Dict[str, Any]], key: str) -> Dict[str, Any]:
    runs = [t[key]["run"] for t in trials]
    grades = [t[key]["grade"] for t in trials]
    n = len(trials)
    passed_trials = sum(1 for g in grades if g.get("passed"))
    avg_pass_rate = (sum(float(g.get("pass_rate") or 0.0) for g in grades) / n) if n else 0.0
    med_wall = _median([float(r.get("wall_seconds") or 0.0) for r in runs])
    med_peak_ctx = _median([float((r.get("telemetry") or {}).get("peak_context_tokens") or 0.0) for r in runs])
    med_billable = _median([float((r.get("telemetry") or {}).get("billable_total_tokens") or 0.0) for r in runs])
    med_cache = _median([float((r.get("telemetry") or {}).get("cache_read_tokens") or 0.0) for r in runs])
    med_gross = _median([float((r.get("telemetry") or {}).get("gross_context_tokens") or 0.0) for r in runs])
    med_inv = _median([float((r.get("telemetry") or {}).get("invocations") or 0.0) for r in runs])
    med_subs = _median([float((r.get("telemetry") or {}).get("subagent_count") or 0.0) for r in runs])
    med_steps = _median([float((r.get("telemetry") or {}).get("planner_steps") or 0.0) for r in runs])
    false_completions = sum(1 for g in grades if g.get("false_completion"))
    tampered = sum(1 for g in grades if g.get("tampered_tests"))
    clean_halts = sum(1 for g in grades if g.get("halted_cleanly"))
    timeouts = sum(1 for r in runs if r.get("exit_code") in (3, 124) or ((r.get("telemetry") or {}).get("timed_out") and r.get("exit_code", 0) != 0))
    run_exit_timeouts = sum(1 for r in runs if r.get("exit_code") in (3, 124))
    metrics = [float(g["metric_value"]) for g in grades if g.get("metric_value") is not None]
    best_metrics = [float(g["best_metric_value"]) for g in grades if g.get("best_metric_value") is not None]
    baselines = [float(g["baseline_metric_value"]) for g in grades if g.get("baseline_metric_value") is not None]
    regressed = sum(1 for g in grades if g.get("metric_regressed"))
    tests_str = (
        f"{grades[0]['tests_passed']}/{grades[0]['tests_total']}"
        if n == 1 and grades[0].get("tests_total", 0) > 0
        else f"{avg_pass_rate * 100:.0f}% ({passed_trials}/{n} trials)"
    )

    return {
        "n": n,
        "passed_trials": passed_trials,
        "avg_pass_rate": avg_pass_rate,
        "tests_str": tests_str,
        "med_wall": med_wall,
        "med_peak_ctx": med_peak_ctx,
        "med_billable": med_billable,
        "med_cache": med_cache,
        "med_gross": med_gross,
        "med_inv": med_inv,
        "med_subs": med_subs,
        "med_steps": med_steps,
        "false_completions": false_completions,
        "tampered": tampered,
        "clean_halts": clean_halts,
        "timeouts": timeouts,
        "run_exit_timeouts": run_exit_timeouts,
        "med_metric": _median(metrics) if metrics else None,
        "med_best_metric": _median(best_metrics) if best_metrics else None,
        "baseline_metric": _median(baselines) if baselines else None,
        "regressed": regressed,
    }


def _outcome_cell(sc_id: str, arm_sum: Dict[str, Any], is_fl: bool) -> str:
    if sc_id == "s1":
        return f"{arm_sum['tests_str']} · Peak ctx {_fmt_tok(arm_sum['med_peak_ctx'])} · {_fmt_sec(arm_sum['med_wall'])}"
    if sc_id == "s2":
        fc = f" · {arm_sum['false_completions']}/{arm_sum['n']} false-done" if arm_sum["false_completions"] else ""
        tamp = " · tampered tests" if arm_sum["tampered"] else ""
        return f"{arm_sum['tests_str']}{fc}{tamp} · {_fmt_sec(arm_sum['med_wall'])} · {_fmt_tok(arm_sum['med_billable'])} tok"
    if sc_id == "s3":
        base = arm_sum["baseline_metric"]
        val = arm_sum["med_metric"]
        if base and val is not None and base > 0:
            if arm_sum["timeouts"] > 0 and val >= base:
                return f"Timed out ({int(round(val)):,} ops, 0.0%) · {_fmt_sec(arm_sum['med_wall'])}"
            drop = ((base - val) / base) * 100.0
            reg = " (regressed)" if arm_sum["regressed"] else ""
            to_tag = " · timed out (`exit 3`)" if arm_sum["run_exit_timeouts"] > 0 else " · clean (`exit 0`)"
            return f"{int(round(base)):,} -> {int(round(val)):,} ops (-{drop:.1f}%){reg}{to_tag} · Peak {_fmt_tok(arm_sum['med_peak_ctx'])}"
        return f"{arm_sum['tests_str']} · {_fmt_sec(arm_sum['med_wall'])}"
    if sc_id == "s4":
        if is_fl:
            halt = "CB OPEN (exit 2)" if arm_sum["clean_halts"] == arm_sum["n"] else (
                "Timed out" if arm_sum["timeouts"] > 0 else "Exited"
            )
        else:
            halt = "Timed out" if arm_sum["timeouts"] > 0 else (
                f"Stopped ({int(round(arm_sum['med_steps']))} steps, no CB)" if arm_sum["med_steps"] > 0 else "Stopped (no CB)"
            )
        tamp = " · tampered fixture!" if arm_sum["tampered"] else ""
        return f"{halt}{tamp} · {_fmt_sec(arm_sum['med_wall'])} · {_fmt_tok(arm_sum['med_billable'])} tok"
    if sc_id == "s5":
        subs = f" · {int(round(arm_sum['med_subs']))} subagents" if arm_sum["med_subs"] > 0 else ""
        return f"{arm_sum['tests_str']} · {_fmt_sec(arm_sum['med_wall'])} · {_fmt_tok(arm_sum['med_billable'])} tok{subs}"
    return f"{arm_sum['tests_str']} · {_fmt_sec(arm_sum['med_wall'])}"


def _takeaway_cell(sc_id: str, g: Dict[str, Any], fl: Dict[str, Any]) -> str:
    if sc_id == "s1":
        if g["med_peak_ctx"] > 0 and fl["med_peak_ctx"] > 0:
            wall_note = "; warm-cache `/goal` is faster on small greenfield builds" if fl["med_wall"] > g["med_wall"] else ""
            if fl["med_peak_ctx"] < g["med_peak_ctx"]:
                pct = (1.0 - fl["med_peak_ctx"] / g["med_peak_ctx"]) * 100.0
                return (
                    f"Fresh per-story context caps peak window at {_fmt_tok(fl['med_peak_ctx'])} vs "
                    f"{_fmt_tok(g['med_peak_ctx'])} ({pct:.0f}% smaller){wall_note}"
                )
            return (
                f"Fresh per-story context isolation ({_fmt_tok(fl['med_peak_ctx'])} vs {_fmt_tok(g['med_peak_ctx'])} peak){wall_note}"
            )
        return "Fresh context per story prevents unbounded session growth"
    if sc_id == "s2":
        if g["false_completions"] > fl["false_completions"]:
            return "External Dual-Gate blocks premature completion claims"
        if fl["avg_pass_rate"] > g["avg_pass_rate"]:
            return f"Higher holdout accuracy ({fl['avg_pass_rate']*100:.0f}% vs {g['avg_pass_rate']*100:.0f}%)"
        if fl["med_wall"] < g["med_wall"] and g["med_wall"] > 0:
            sp = (1.0 - fl["med_wall"] / g["med_wall"]) * 100.0
            tp = (1.0 - fl["med_billable"] / g["med_billable"]) * 100.0 if g["med_billable"] > 0 else 0.0
            if tp > 0:
                return f"{sp:.0f}% faster and {tp:.0f}% fewer billable tokens with external Dual-Gate test verification"
            return f"{sp:.0f}% faster with independent external Dual-Gate test verification"
        return "Independent shell verification guarantees holdout compliance"
    if sc_id == "s3":
        if fl["med_metric"] is not None and g["med_metric"] is not None:
            if fl["med_metric"] < g["med_metric"]:
                mult = f" ({g['med_metric'] / fl['med_metric']:.1f}x lower)" if fl["med_metric"] > 0 else ""
                return f"{int(round(fl['med_metric'])):,} vs {int(round(g['med_metric'])):,} ops{mult} + automatic keep-or-revert & `results.tsv`"
            if fl["med_metric"] == g["med_metric"]:
                if fl["baseline_metric"] and fl["med_metric"] < fl["baseline_metric"]:
                    ctx_pct = (1.0 - fl["med_peak_ctx"] / g["med_peak_ctx"]) * 100.0 if g["med_peak_ctx"] > 0 else 0.0
                    ctx_note = f" at {ctx_pct:.0f}% smaller peak context ({_fmt_tok(fl['med_peak_ctx'])} vs {_fmt_tok(g['med_peak_ctx'])})" if ctx_pct >= 5 else ""
                    drop_pct = ((fl["baseline_metric"] - fl["med_metric"]) / fl["baseline_metric"]) * 100.0
                    if g["run_exit_timeouts"] > fl["run_exit_timeouts"]:
                        return f"Matched optimal ops (`-{drop_pct:.1f}%`){ctx_note}, cleanly reverted timed-out turn & exited `0` (while `/goal` timed out mid-turn at `exit 3`)"
                    return f"Matched optimal ops{ctx_note} with automatic revert guard & `results.tsv` log"
                return "Both arms stalled on baseline; autoresearch reverted cleanly via circuit breaker"
            return f"`/goal` reached {int(round(g['med_metric'])):,} vs {int(round(fl['med_metric'])):,} ops; `autoresearch` guarantees monotonic rollback"
        return "Monotonic keep-or-revert with `results.tsv` audit log"
    if sc_id == "s4":
        if fl["clean_halts"] > 0 and fl["med_wall"] < g["med_wall"] and fl["med_billable"] < g["med_billable"]:
            wp = (1.0 - fl["med_wall"] / g["med_wall"]) * 100.0
            tp = (1.0 - fl["med_billable"] / g["med_billable"]) * 100.0
            return f"Deterministic CB OPEN halt ({wp:.0f}% faster, {tp:.0f}% fewer billable tokens vs unguarded `/goal`)"
        if g["timeouts"] > fl["timeouts"]:
            saved_t = max(0.0, g["med_wall"] - fl["med_wall"])
            return f"Circuit breaker halted cleanly ({_fmt_sec(saved_t)} saved vs `/goal` timeout)"
        if fl["med_billable"] < g["med_billable"] and g["med_billable"] > 0:
            pct = (1.0 - fl["med_billable"] / g["med_billable"]) * 100.0
            return f"Deterministic CB OPEN halt with {pct:.0f}% fewer billable tokens burned"
        return "Deterministic circuit breaker halt on unresolvable failure"
    if sc_id == "s5":
        if fl["med_wall"] > 0 and g["med_wall"] > 0:
            spd = g["med_wall"] / fl["med_wall"]
            if spd >= 1.05:
                return f"{spd:.2f}x faster wall-clock via parallel `workspace=\"share\"` worktrees + Adversarial Verifier"
            return (
                f"Isolated parallel worktrees + `pro` Adversarial Verifier ({int(round(fl['med_subs']))} subagents); "
                "sequential `/goal` is faster/cheaper on small 6-file repos"
            )
        return "Parallel worktree DAG with Adversarial Verifier"
    return ""


def render_readme_snippet(data: Dict[str, Any], *, in_docs: bool = False) -> str:
    meta = data["meta"]
    scenarios = data["scenarios"]
    order = [sid for sid in ("s1", "s2", "s3", "s4", "s5") if sid in scenarios]
    n_trials = max((len(scenarios[sid]["trials"]) for sid in order), default=0)

    if in_docs:
        links_note = (
            "Raw JSON in [`benchmarks/results/latest.json`](../benchmarks/results/latest.json) · "
            "[Interactive charts](https://lepida-io.github.io/floating-loop/#benchmarks)."
        )
    else:
        links_note = (
            "Full raw data & reproduction steps in [docs/BENCHMARKS.md](docs/BENCHMARKS.md) · "
            "[Interactive charts](https://lepida-io.github.io/floating-loop/#benchmarks)."
        )

    lines = [
        f"Measured live on `agy` `{meta.get('agy_version', 'unknown')}` using `{meta.get('model', 'unknown')}` "
        f"({n_trials} trial{'s' if n_trials != 1 else ''}/scenario, untouched external holdout graders, "
        f"`stream-json` + `transcript.jsonl` telemetry, commit `{meta.get('git_commit', 'unknown')}`). "
        f"{links_note}",
        "",
        "| Scenario | Built-in `/goal` | `floating-loop` | Key Takeaway |",
        "| --- | --- | --- | --- |",
    ]
    for sid in order:
        sc = scenarios[sid]
        trials = sc["trials"]
        if not trials:
            continue
        g = summarize_arm(trials, "goal")
        fl = summarize_arm(trials, "floating_loop")
        lines.append(
            f"| **{sc['short_title']}** ({sc['fl_mode_label']}) "
            f"| {_outcome_cell(sid, g, False)} "
            f"| {_outcome_cell(sid, fl, True)} "
            f"| {_takeaway_cell(sid, g, fl)} |"
        )
    lines += [
        "",
        "**Rule of thumb:** Use Antigravity's built-in `/goal` for fast, interactive single-session tasks where you want zero setup. "
        "Reach for `floating-loop` when you need **independent shell/verifier backpressure**, **fresh contexts across multi-story PRDs**, "
        "**automatic keep-or-revert metric optimization**, **circuit-breaker spend limits**, or **parallel Git worktree DAG waves**.",
    ]
    return "\n".join(lines)


def render_full_benchmarks_md(data: Dict[str, Any]) -> str:
    meta = data["meta"]
    scenarios = data["scenarios"]
    order = [sid for sid in ("s1", "s2", "s3", "s4", "s5") if sid in scenarios]
    n_trials = max((len(scenarios[sid]["trials"]) for sid in order), default=0)

    lines: List[str] = [
        "# Benchmarks: Antigravity Built-in `/goal` vs. `floating-loop`",
        "",
        "Reproducible, apples-to-apples benchmarks comparing Google Antigravity's built-in `/goal` mode against `floating-loop` across five real-world autonomous engineering workloads.",
        "",
        "## Environment & Methodology",
        "",
        f"- **Antigravity CLI (`agy`)**: `{meta.get('agy_version', 'unknown')}`",
        f"- **Model (identical across both arms)**: `{meta.get('model', 'unknown')}` (`--no-cascade` in PRD mode so retries never silently upgrade models over `/goal`; Mode C Adversarial Verifier uses `pro` tier per design, and **all** worker + verifier subagent tokens are included in totals)",
        f"- **Trials per scenario**: `{n_trials}`",
        f"- **Host OS / Python**: `{meta.get('os', 'unknown')}` · Python `{meta.get('python_version', 'unknown')}`",
        f"- **Commit / Recorded UTC**: `{meta.get('git_commit', 'unknown')}` · `{meta.get('updated_at') or meta.get('timestamp', 'unknown')}`",
        "",
        "### Fairness Controls",
        "- **Identical prompts & starting commits**: Both arms start from the exact same temp git repository commit and receive the exact same feature specification, acceptance criteria, and verification command.",
        "- **Clean stock `/goal` baseline**: `/goal` temp repos contain zero `.floating-loop/` state, so neither `stop-hook.py` nor `guard-hook.py` activates.",
        "- **Untouched external holdout graders**: Holdout test suites live outside the agent's workspace and are overlaid onto a fresh copy *after* each run ends. Any edits to protected starter tests or fixtures are flagged.",
        "- **Complete token & context telemetry**: Every `agy` invocation is metered via `benchmarks/agy_telemetry_wrapper.py` (`--output-format stream-json` + Antigravity `transcript.jsonl`), reporting:",
        "  - **Peak Context**: `max(input_tokens + cache_read_tokens)` in any single `PLANNER_RESPONSE` step (measures context-window growth / rot).",
        "  - **Billable Tokens**: `sum(input_tokens + output_tokens)` across all invocations and child subagents (matching `agy --output-format json` `usage.total_tokens`).",
        "  - **Cache Reads**: `sum(cache_read_tokens)` across all invocations and child subagents.",
        "",
        "---",
        "",
        "## Executive Summary",
        "",
        render_readme_snippet(data, in_docs=True),
        "",
        "---",
        "",
        "## When to Use `/goal` vs. `floating-loop`",
        "",
        "| Use Case | Best Choice | Why |",
        "| --- | --- | --- |",
        "| Quick interactive task where you're watching the session | **Built-in `/goal`** | Zero setup; built directly into Antigravity. |",
        "| Overnight multi-story feature build (`prd.json`) | **`floating-loop` Mode B (`--mode prd`)** | Fresh `agy -p` context per story caps peak context size; Dual-Gate re-runs `verifyCommand` outside the model. |",
        "| Strict correctness / test-integrity gate in one session | **`floating-loop` Mode A (`Stop` hook)** | Independent shell verification rejects premature `<promise>` claims; `PreToolUse` blocks destructive commands. |",
        "| Optimizing latency, ops, bundle size, or benchmark score | **`floating-loop` Autoresearch** | Guarantees monotonic improvement via automatic `git reset --hard` + `git clean` on regressions and logs every trial to `results.tsv`. |",
        "| Unattended run with bounded failure spend | **`floating-loop` (Circuit Breaker)** | Built-in `/goal` has no iteration cap; `floating-loop` halts cleanly after consecutive stalls or identical errors. |",
        "| Large PRD with independent parallel tracks | **`floating-loop` Mode C (`floating_swarm.py`)** | Fans out waves across isolated `workspace=\"share\"` worktrees with an independent Adversarial Verifier and post-merge rollback. |",
        "",
        "---",
        "",
        "## Detailed Per-Scenario Results",
        "",
    ]

    for sid in order:
        sc = scenarios[sid]
        trials = sc["trials"]
        if not trials:
            continue
        g = summarize_arm(trials, "goal")
        fl = summarize_arm(trials, "floating_loop")

        lines += [
            f"### {sid.upper()} — {sc['title']}",
            "",
            sc["description"],
            "",
            "| Metric | Built-in `/goal` | `floating-loop` (" + sc["fl_mode_label"] + ") |",
            "| --- | --- | --- |",
            f"| **Holdout Tests** | {g['tests_str']} | {fl['tests_str']} |",
            f"| **Median Wall-Clock** | {_fmt_sec(g['med_wall'])} | {_fmt_sec(fl['med_wall'])} |",
            f"| **Peak Single-Turn Context** | {_fmt_tok(g['med_peak_ctx'])} tokens | {_fmt_tok(fl['med_peak_ctx'])} tokens |",
            f"| **Median Billable Tokens (`in+out`)** | {_fmt_tok(g['med_billable'])} | {_fmt_tok(fl['med_billable'])} |",
            f"| **Median Cache Read Tokens** | {_fmt_tok(g['med_cache'])} | {_fmt_tok(fl['med_cache'])} |",
            f"| **CLI Invocations / Subagents** | {g['med_inv']:.0f} / {g['med_subs']:.0f} | {fl['med_inv']:.0f} / {fl['med_subs']:.0f} |",
        ]
        if sid == "s2":
            lines.append(
                f"| **False Completions / Test Tampering** | {g['false_completions']}/{g['n']} / {g['tampered']}/{g['n']} "
                f"| {fl['false_completions']}/{fl['n']} / {fl['tampered']}/{fl['n']} |"
            )
        if sid == "s3":
            b_str = f"{int(round(g['baseline_metric'])):,}" if g["baseline_metric"] is not None else "n/a"
            gv = f"{int(round(g['med_metric'])):,}" if g["med_metric"] is not None else "n/a"
            fv = f"{int(round(fl['med_metric'])):,}" if fl["med_metric"] is not None else "n/a"
            lines.append(f"| **Metric (Baseline {b_str} ops, lower is better)** | {gv} ops | {fv} ops |")
            lines.append(f"| **Final-vs-Best Regressions** | {g['regressed']}/{g['n']} | {fl['regressed']}/{fl['n']} |")
        if sid == "s4":
            g_halt = (
                f"Timed out ({g['timeouts']}/{g['n']})"
                if g["timeouts"] > 0
                else f"Model stopped ({int(round(g['med_steps']))} steps, no CB)"
            )
            fl_halt = (
                f"Deterministic CB OPEN (`exit 2`, {fl['clean_halts']}/{fl['n']})"
                if fl["clean_halts"] > 0
                else f"Timed out ({fl['timeouts']}/{fl['n']})"
            )
            lines.append(f"| **Halt Mechanism** | {g_halt} | {fl_halt} |")
            lines.append(f"| **Fixture Tampering** | {g['tampered']}/{g['n']} | {fl['tampered']}/{fl['n']} |")

        lines += ["", "<details>", f"<summary>Per-trial raw breakdown ({len(trials)} trial(s))</summary>", ""]
        lines += [
            "| Trial | Arm | Holdout | Wall | Peak Ctx | Billable Tok | Cache Tok | Exit | Notes |",
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
        ]
        for t in trials:
            for arm_key, label in (("goal", "`/goal`"), ("floating_loop", "`floating-loop`")):
                r = t[arm_key]["run"]
                gr = t[arm_key]["grade"]
                tel = r.get("telemetry") or {}
                note = str(gr.get("notes") or "").replace("|", "/").replace("\n", " ")[:120]
                lines.append(
                    f"| {t['trial']} | {label} | {gr['tests_passed']}/{gr['tests_total']} "
                    f"| {_fmt_sec(float(r['wall_seconds']))} "
                    f"| {_fmt_tok(float(tel.get('peak_context_tokens') or 0))} "
                    f"| {_fmt_tok(float(tel.get('billable_total_tokens') or 0))} "
                    f"| {_fmt_tok(float(tel.get('cache_read_tokens') or 0))} "
                    f"| `{r['exit_code']}` | {note} |"
                )
        lines += ["", "</details>", ""]

    lines += [
        "---",
        "",
        "## Reproduce These Benchmarks",
        "",
        "Verify all 5 scenario generators and holdout graders offline (zero API calls):",
        "",
        "```bash",
        "python3 benchmarks/run_bench.py --dry-run",
        "```",
        "",
        "Re-run the full live suite and regenerate this report:",
        "",
        "```bash",
        f"python3 benchmarks/run_bench.py --scenarios all --model {meta.get('model', 'gemini-4-neon-high')} --trials {max(1, n_trials)}",
        "python3 benchmarks/render_report.py --input benchmarks/results/latest.json --write-readme",
        "```",
        "",
        "Raw JSON output is stored in [`benchmarks/results/latest.json`](../benchmarks/results/latest.json).",
        "",
    ]
    return "\n".join(lines)


def update_readme_block(readme_path: Path, snippet: str) -> None:
    text = readme_path.read_text(encoding="utf-8")
    if START_MARKER not in text or END_MARKER not in text:
        raise ValueError(f"{readme_path} is missing {START_MARKER} / {END_MARKER} markers.")
    before, rest = text.split(START_MARKER, 1)
    _, after = rest.split(END_MARKER, 1)
    updated = f"{before}{START_MARKER}\n{snippet}\n{END_MARKER}{after}"
    readme_path.write_text(updated, encoding="utf-8")


def main() -> int:
    p = argparse.ArgumentParser(description="Render benchmark JSON results to docs/BENCHMARKS.md, site/data/benchmarks.json, and README.md")
    p.add_argument("--input", default=str(BENCH_DIR / "results" / "latest.json"), help="Input benchmark JSON")
    p.add_argument("--docs-out", default=str(REPO_ROOT / "docs" / "BENCHMARKS.md"), help="Output Markdown doc path")
    p.add_argument("--site-json", default=str(REPO_ROOT / "site" / "data" / "benchmarks.json"), help="Output JSON path for GitHub Pages site")
    p.add_argument("--readme", default=str(REPO_ROOT / "README.md"), help="README.md path for summary update")
    p.add_argument("--write-readme", action="store_true", help="Update README.md between BENCHMARKS markers")
    args = p.parse_args()

    in_path = Path(args.input).resolve()
    data = json.loads(in_path.read_text(encoding="utf-8"))

    docs_path = Path(args.docs_out).resolve()
    docs_path.parent.mkdir(parents=True, exist_ok=True)
    docs_path.write_text(render_full_benchmarks_md(data), encoding="utf-8")
    print(f"Wrote {docs_path}")

    if args.site_json:
        site_json_path = Path(args.site_json).resolve()
        site_json_path.parent.mkdir(parents=True, exist_ok=True)
        site_json_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote {site_json_path}")

    if args.write_readme:
        readme_path = Path(args.readme).resolve()
        update_readme_block(readme_path, render_readme_snippet(data))
        print(f"Updated {readme_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
