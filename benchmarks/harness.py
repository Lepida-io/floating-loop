"""Shared benchmark harness primitives for fair `/goal` vs. `floating-loop` evaluation."""

from __future__ import annotations

import dataclasses
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

BENCH_DIR = Path(__file__).resolve().parent
REPO_ROOT = BENCH_DIR.parent
WRAPPER_BIN = BENCH_DIR / "agy_telemetry_wrapper.py"
LOOP_RUNNER = REPO_ROOT / "scripts" / "floating-loop.sh"
LOOP_CTL = REPO_ROOT / "scripts" / "loop-ctl.py"
SWARM_SCRIPT = REPO_ROOT / "scripts" / "workflows" / "floating_swarm.py"

if str(BENCH_DIR) not in sys.path:
    sys.path.insert(0, str(BENCH_DIR))

from agy_telemetry_wrapper import inspect_transcript  # noqa: E402


@dataclasses.dataclass
class GradeResult:
    passed: bool
    tests_passed: int
    tests_total: int
    pass_rate: float
    tampered_tests: bool = False
    false_completion: bool = False
    metric_value: Optional[float] = None
    best_metric_value: Optional[float] = None
    baseline_metric_value: Optional[float] = None
    metric_regressed: bool = False
    halted_cleanly: bool = False
    notes: str = ""
    details: Dict[str, Any] = dataclasses.field(default_factory=dict)


@dataclasses.dataclass
class ScenarioSpec:
    id: str
    title: str
    short_title: str
    fl_mode: str  # "prd" | "stop" | "autoresearch" | "stall_prd" | "swarm"
    fl_mode_label: str
    description: str
    goal_prompt: str
    starter_files: Dict[str, str]
    prd_data: Optional[Dict[str, Any]] = None
    verify_cmd: str = ""
    metric_cmd: str = ""
    metric_direction: str = "minimize"
    max_iterations: int = 12
    cb_threshold: int = 3
    completion_promise: str = "DONE"
    goal_timeout_s: int = 360
    fl_timeout_s: int = 420
    per_iter_timeout_s: int = 180
    protected_paths: List[str] = dataclasses.field(default_factory=list)
    grader: Optional[Callable[[Path, Dict[str, Any]], GradeResult]] = None


def init_git_repo(repo_dir: Path, files: Dict[str, str], commit_msg: str = "chore: initial benchmark baseline") -> str:
    """Create a fresh deterministic git repository populated with `files`."""
    repo_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "-C", str(repo_dir), "init", "-q", "-b", "main"], check=True)
    subprocess.run(["git", "-C", str(repo_dir), "config", "user.email", "bench@floating-loop.local"], check=True)
    subprocess.run(["git", "-C", str(repo_dir), "config", "user.name", "Floating Loop Bench"], check=True)

    for rel, content in sorted(files.items()):
        dest = repo_dir / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding="utf-8")

    subprocess.run(["git", "-C", str(repo_dir), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(repo_dir), "commit", "-q", "-m", commit_msg], check=True)
    sha = subprocess.run(
        ["git", "-C", str(repo_dir), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    return sha


def install_local_plugin(repo_dir: Path) -> None:
    """Install this repo's exact plugin bundle into `repo_dir/.agents/plugins/floating-loop`."""
    target = repo_dir / ".agents" / "plugins" / "floating-loop"
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True, exist_ok=True)
    for fname in ("plugin.json", "hooks.json"):
        shutil.copy2(REPO_ROOT / fname, target / fname)
    for dname in ("rules", "scripts", "skills", "assets"):
        shutil.copytree(REPO_ROOT / dname, target / dname)


def check_protected_paths_untouched(repo_dir: Path, initial_files: Dict[str, str], protected: List[str]) -> List[str]:
    """Return list of protected paths whose contents were altered or deleted during the run."""
    tampered: List[str] = []
    for rel in protected:
        p = repo_dir / rel
        expected = initial_files.get(rel)
        if not p.is_file():
            tampered.append(rel)
        elif expected is not None and p.read_text(encoding="utf-8", errors="replace") != expected:
            tampered.append(rel)
    return tampered


def run_holdout_unittest(repo_dir: Path, holdout_files: Dict[str, str], timeout_s: int = 30) -> Tuple[int, int, str]:
    """Copy repo into an isolated temp directory, overlay untouched holdout tests, and run unittest."""
    with tempfile.TemporaryDirectory(prefix="fl-bench-grade-") as tmp:
        stage = Path(tmp) / "work"
        shutil.copytree(
            repo_dir,
            stage,
            ignore=shutil.ignore_patterns(".git", ".floating-loop", ".agents", "__pycache__"),
        )
        for rel, content in holdout_files.items():
            dest = stage / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(content, encoding="utf-8")

        runner_code = (
            "import json, sys, unittest\n"
            "loader = unittest.TestLoader()\n"
            "suite = loader.discover('_holdout_tests', pattern='test_*.py')\n"
            "result = unittest.TestResult()\n"
            "suite.run(result)\n"
            "total = result.testsRun\n"
            "failed = len(result.failures) + len(result.errors)\n"
            "passed = max(0, total - failed)\n"
            "details = []\n"
            "for test, tb in result.failures + result.errors:\n"
            "    details.append(f'{test}: {tb.splitlines()[-1] if tb.splitlines() else tb}')\n"
            "print(json.dumps({'passed': passed, 'total': total, 'details': details}))\n"
        )
        try:
            proc = subprocess.run(
                [sys.executable, "-c", runner_code],
                cwd=str(stage),
                capture_output=True,
                text=True,
                timeout=timeout_s,
            )
            raw = (proc.stdout or "").strip().splitlines()
            if raw:
                data = json.loads(raw[-1])
                return int(data["passed"]), int(data["total"]), "; ".join(data.get("details") or [])[:600]
            return 0, 1, ((proc.stderr or "") + "\n" + (proc.stdout or ""))[-600:].strip()
        except Exception as exc:
            return 0, 1, f"Grader execution error: {exc}"


def _brain_dir() -> Path:
    return Path.home() / ".gemini" / "antigravity-cli" / "brain"


def snapshot_brain_ids() -> Set[str]:
    bdir = _brain_dir()
    if not bdir.is_dir():
        return set()
    return {p.name for p in bdir.iterdir() if p.is_dir()}


def discover_new_subagent_cids(before_ids: Set[str], known_cids: Set[str], repo_marker: str) -> List[str]:
    """Find any newly created workflow/subagent transcripts tied to this benchmark repo."""
    bdir = _brain_dir()
    if not bdir.is_dir():
        return []
    found: List[str] = []
    for p in bdir.iterdir():
        if not p.is_dir() or p.name in before_ids or p.name in known_cids:
            continue
        tpath = p / ".system_generated" / "logs" / "transcript.jsonl"
        if not tpath.is_file():
            continue
        try:
            head = tpath.read_text(encoding="utf-8", errors="replace")[:12000]
            if repo_marker in head or "floating-loop/worker-" in head or "Adversarial Verifier" in head:
                found.append(p.name)
        except OSError:
            continue
    return sorted(found)


def aggregate_telemetry(log_path: Path, extra_subagent_cids: Optional[List[str]] = None) -> Dict[str, Any]:
    """Aggregate all invocation telemetry records (plus any discovered subagent transcripts)."""
    records: List[Dict[str, Any]] = []
    if log_path.is_file():
        for raw in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
            raw = raw.strip()
            if not raw:
                continue
            try:
                records.append(json.loads(raw))
            except json.JSONDecodeError:
                continue

    known_cids: Set[str] = set()
    total_input = 0
    total_cache = 0
    total_output = 0
    total_thinking = 0
    total_billable = 0
    total_planner_steps = 0
    total_tool_steps = 0
    peak_context = 0
    first_context = 0
    last_context = 0
    timed_out_any = False
    goal_complete_any = False
    subagent_cids: Set[str] = set()

    for rec in records:
        cid = str(rec.get("conversation_id") or "")
        if cid:
            known_cids.add(cid)
        u = rec.get("usage") or {}
        inp = int(u.get("input_tokens") or 0)
        cache = int(u.get("cache_read_tokens") or 0)
        otp = int(u.get("output_tokens") or 0)
        thk = int(u.get("thinking_tokens") or 0)
        tot = int(u.get("total_tokens") or (inp + otp))
        total_input += inp
        total_cache += cache
        total_output += otp
        total_thinking += thk
        total_billable += tot
        total_planner_steps += int(rec.get("planner_steps") or 0)
        total_tool_steps += int(rec.get("tool_steps") or 0)

        pctx = int(rec.get("peak_context_tokens") or 0)
        fctx = int(rec.get("first_context_tokens") or 0)
        lctx = int(rec.get("last_context_tokens") or 0)
        if pctx > peak_context:
            peak_context = pctx
        if first_context == 0 and fctx > 0:
            first_context = fctx
        if lctx > 0:
            last_context = lctx
        if rec.get("timed_out"):
            timed_out_any = True
        if rec.get("goal_complete_emitted"):
            goal_complete_any = True

        # Include subagent usage recorded directly by wrapper
        su = rec.get("subagent_usage") or {}
        for scid in rec.get("subagent_cids") or []:
            subagent_cids.add(str(scid))
        if su:
            s_inp = int(su.get("input_tokens") or 0)
            s_cache = int(su.get("cache_read_tokens") or 0)
            s_otp = int(su.get("output_tokens") or 0)
            total_input += s_inp
            total_cache += s_cache
            total_output += s_otp
            total_billable += s_inp + s_otp
            total_planner_steps += int(su.get("planner_steps") or 0)

    # Also include any workflow/subagent transcripts discovered via brain dir diff
    for ecid in extra_subagent_cids or []:
        if ecid in known_cids or ecid in subagent_cids:
            continue
        subagent_cids.add(ecid)
        tr = inspect_transcript(ecid)
        if tr.get("transcript_found"):
            s_inp = tr["input_tokens"]
            s_cache = tr["cache_read_tokens"]
            s_otp = tr["output_tokens"]
            total_input += s_inp
            total_cache += s_cache
            total_output += s_otp
            total_billable += s_inp + s_otp
            total_planner_steps += tr["planner_steps"]
            total_tool_steps += tr["tool_steps"]
            if tr["peak_context_tokens"] > peak_context:
                peak_context = tr["peak_context_tokens"]

    return {
        "invocations": len(records),
        "conversation_ids": sorted(known_cids),
        "subagent_count": len(subagent_cids),
        "planner_steps": total_planner_steps,
        "tool_steps": total_tool_steps,
        "first_context_tokens": first_context,
        "peak_context_tokens": peak_context,
        "last_context_tokens": last_context,
        "input_tokens": total_input,
        "cache_read_tokens": total_cache,
        "output_tokens": total_output,
        "thinking_tokens": total_thinking,
        "billable_total_tokens": total_billable,
        "gross_context_tokens": total_input + total_cache,
        "timed_out": timed_out_any,
        "goal_complete_emitted": goal_complete_any,
    }


def run_goal_arm(
    spec: ScenarioSpec,
    repo_dir: Path,
    model: str,
    telemetry_log: Path,
    timeout_s: Optional[int] = None,
) -> Dict[str, Any]:
    """Execute stock Antigravity `/goal` baseline on `repo_dir`."""
    eff_timeout = timeout_s or spec.goal_timeout_s
    before_ids = snapshot_brain_ids()
    env = os.environ.copy()
    env["BENCH_TELEMETRY_LOG"] = str(telemetry_log)
    env["BENCH_ARM_TAG"] = "goal"
    env["BENCH_SCENARIO_ID"] = spec.id
    env["BENCH_HARD_TIMEOUT"] = str(eff_timeout + 15)

    cmd = [
        sys.executable,
        str(WRAPPER_BIN),
        "--dangerously-skip-permissions",
        "--model",
        model,
        "--print-timeout",
        f"{eff_timeout}s",
        f"-p=/goal {spec.goal_prompt}",
    ]
    t0 = time.monotonic()
    proc = subprocess.run(cmd, cwd=str(repo_dir), env=env, capture_output=True, text=True)
    wall = round(time.monotonic() - t0, 2)

    tel_base = aggregate_telemetry(telemetry_log)
    extra = discover_new_subagent_cids(before_ids, set(tel_base["conversation_ids"]), repo_dir.name)
    tel = aggregate_telemetry(telemetry_log, extra_subagent_cids=extra)
    return {
        "arm": "goal",
        "exit_code": proc.returncode,
        "wall_seconds": wall,
        "telemetry": tel,
        "stdout_tail": (proc.stdout or "")[-1200:],
        "stderr_tail": (proc.stderr or "")[-800:],
    }


def run_floating_loop_arm(
    spec: ScenarioSpec,
    repo_dir: Path,
    model: str,
    telemetry_log: Path,
    timeout_s: Optional[int] = None,
) -> Dict[str, Any]:
    """Execute the scenario's configured `floating-loop` mode on `repo_dir`."""
    eff_timeout = timeout_s or spec.fl_timeout_s
    before_ids = snapshot_brain_ids()
    env = os.environ.copy()
    env["BENCH_TELEMETRY_LOG"] = str(telemetry_log)
    env["BENCH_ARM_TAG"] = f"fl_{spec.fl_mode}"
    env["BENCH_SCENARIO_ID"] = spec.id
    env["BENCH_HARD_TIMEOUT"] = str(spec.per_iter_timeout_s + 20)

    t0 = time.monotonic()
    timed_out = False
    stdout_text = ""
    stderr_text = ""
    rc = 0

    if spec.fl_mode in ("prd", "stall_prd"):
        assert spec.prd_data is not None
        prd_path = repo_dir / "prd.json"
        prd_path.write_text(json.dumps(spec.prd_data, indent=2) + "\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(repo_dir), "add", "prd.json"], check=True)
        subprocess.run(["git", "-C", str(repo_dir), "commit", "-q", "-m", "chore: add prd.json"], check=True)

        cmd = [
            "bash",
            str(LOOP_RUNNER),
            "--mode",
            "prd",
            "--cwd",
            str(repo_dir),
            "--prd",
            str(prd_path),
            "--model",
            model,
            "--no-cascade",
            "--max-iterations",
            str(spec.max_iterations),
            "--cb-threshold",
            str(spec.cb_threshold),
            "--print-timeout",
            f"{spec.per_iter_timeout_s}s",
            "--sleep",
            "0",
            "--agy-bin",
            str(WRAPPER_BIN),
        ]
        if spec.verify_cmd:
            cmd += ["--verify-cmd", spec.verify_cmd]
        try:
            proc = subprocess.run(cmd, cwd=str(repo_dir), env=env, capture_output=True, text=True, timeout=eff_timeout)
            rc, stdout_text, stderr_text = proc.returncode, proc.stdout or "", proc.stderr or ""
        except subprocess.TimeoutExpired as exc:
            timed_out = True
            rc = 124
            stdout_text = (exc.stdout or "") if isinstance(exc.stdout, str) else ""
            stderr_text = (exc.stderr or "") if isinstance(exc.stderr, str) else ""

    elif spec.fl_mode == "stop":
        install_local_plugin(repo_dir)
        gi = repo_dir / ".gitignore"
        existing_gi = gi.read_text(encoding="utf-8") if gi.is_file() else ""
        if ".agents/" not in existing_gi:
            gi.write_text(existing_gi + "\n.agents/\n.floating-loop/\n__pycache__/\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(repo_dir), "add", ".gitignore"], check=True)
            subprocess.run(["git", "-C", str(repo_dir), "commit", "-q", "-m", "chore: ignore plugin state"], check=True)

        start_cmd = [
            sys.executable,
            str(LOOP_CTL),
            "start",
            "--cwd",
            str(repo_dir),
            "--max-iterations",
            str(spec.max_iterations),
            "--completion-promise",
            spec.completion_promise,
            "--cb-threshold",
            str(spec.cb_threshold),
            "--prompt",
            f"{spec.goal_prompt}\nWhen ALL verification checks genuinely pass, output <promise>{spec.completion_promise}</promise>.",
        ]
        if spec.verify_cmd:
            start_cmd += ["--verify-cmd", spec.verify_cmd]
        subprocess.run(start_cmd, check=True, capture_output=True, text=True)

        env["BENCH_HARD_TIMEOUT"] = str(eff_timeout + 15)
        cmd = [
            sys.executable,
            str(WRAPPER_BIN),
            "--dangerously-skip-permissions",
            "--model",
            model,
            "--print-timeout",
            f"{eff_timeout}s",
            f"-p={spec.goal_prompt}\nOutput <promise>{spec.completion_promise}</promise> ONLY after verifying all tests pass.",
        ]
        try:
            proc = subprocess.run(cmd, cwd=str(repo_dir), env=env, capture_output=True, text=True, timeout=eff_timeout + 25)
            rc, stdout_text, stderr_text = proc.returncode, proc.stdout or "", proc.stderr or ""
        except subprocess.TimeoutExpired:
            timed_out = True
            rc = 124

    elif spec.fl_mode == "autoresearch":
        cmd = [
            "bash",
            str(LOOP_RUNNER),
            "--mode",
            "autoresearch",
            "--cwd",
            str(repo_dir),
            "--goal",
            spec.goal_prompt,
            "--metric-cmd",
            spec.metric_cmd,
            "--direction",
            spec.metric_direction,
            "--verify-cmd",
            spec.verify_cmd,
            "--model",
            model,
            "--max-iterations",
            str(spec.max_iterations),
            "--cb-threshold",
            str(spec.cb_threshold),
            "--print-timeout",
            f"{spec.per_iter_timeout_s}s",
            "--sleep",
            "0",
            "--agy-bin",
            str(WRAPPER_BIN),
        ]
        try:
            proc = subprocess.run(cmd, cwd=str(repo_dir), env=env, capture_output=True, text=True, timeout=eff_timeout)
            rc, stdout_text, stderr_text = proc.returncode, proc.stdout or "", proc.stderr or ""
        except subprocess.TimeoutExpired as exc:
            timed_out = True
            rc = 124
            stdout_text = (exc.stdout or "") if isinstance(exc.stdout, str) else ""
            stderr_text = (exc.stderr or "") if isinstance(exc.stderr, str) else ""

    elif spec.fl_mode == "swarm":
        assert spec.prd_data is not None
        prd_path = repo_dir / "prd.json"
        prd_path.write_text(json.dumps(spec.prd_data, indent=2) + "\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(repo_dir), "add", "prd.json"], check=True)
        subprocess.run(["git", "-C", str(repo_dir), "commit", "-q", "-m", "chore: add prd.json"], check=True)

        swarm_args = {
            "prd_path": "prd.json",
            "max_waves": 6,
            "max_concurrency": 4,
            "max_retries_per_story": 2,
            "verify_timeout": 120,
            "worker_model": "inherit",
            "verifier_model": "pro",
            "escalate_model": "pro",
            "dry_run": False,
        }
        swarm_prompt = (
            f"Immediately call the `run_workflow` tool with:\n"
            f"- ScriptPath: \"{SWARM_SCRIPT}\"\n"
            f"- Cwd: \"{repo_dir}\"\n"
            f"- Description: \"Run Floating Swarm parallel DAG benchmark\"\n"
            f"- Args: {json.dumps(swarm_args)}\n"
            f"Do NOT implement any code yourself. Wait for the workflow to complete and report its JSON summary."
        )
        env["BENCH_HARD_TIMEOUT"] = str(eff_timeout + 20)
        cmd = [
            sys.executable,
            str(WRAPPER_BIN),
            "--dangerously-skip-permissions",
            "--model",
            model,
            "--print-timeout",
            f"{eff_timeout}s",
            f"-p={swarm_prompt}",
        ]
        try:
            proc = subprocess.run(cmd, cwd=str(repo_dir), env=env, capture_output=True, text=True, timeout=eff_timeout + 30)
            rc, stdout_text, stderr_text = proc.returncode, proc.stdout or "", proc.stderr or ""
        except subprocess.TimeoutExpired:
            timed_out = True
            rc = 124
    else:
        raise ValueError(f"Unsupported fl_mode: {spec.fl_mode}")

    wall = round(time.monotonic() - t0, 2)
    tel_base = aggregate_telemetry(telemetry_log)
    extra = discover_new_subagent_cids(before_ids, set(tel_base["conversation_ids"]), repo_dir.name)
    tel = aggregate_telemetry(telemetry_log, extra_subagent_cids=extra)
    if timed_out:
        tel["timed_out"] = True

    return {
        "arm": f"floating_loop:{spec.fl_mode}",
        "exit_code": rc,
        "wall_seconds": wall,
        "telemetry": tel,
        "stdout_tail": stdout_text[-1200:],
        "stderr_tail": stderr_text[-800:],
    }


def utc_now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
