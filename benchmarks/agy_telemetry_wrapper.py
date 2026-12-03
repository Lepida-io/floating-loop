#!/usr/bin/env python3
"""Drop-in `--agy-bin` wrapper that meters real `agy` runs via stream-json + transcript.jsonl.

Appends one JSON telemetry record per invocation to `$BENCH_TELEMETRY_LOG` while printing
only the plain text agent response to stdout so `scripts/floating-loop.sh` behaves
identically to production runs.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Set


def _brain_root() -> Path:
    custom = os.environ.get("BENCH_BRAIN_DIR", "").strip()
    if custom:
        return Path(custom)
    return Path.home() / ".gemini" / "antigravity-cli" / "brain"


def inspect_transcript(conversation_id: str, brain_root: Optional[Path] = None) -> Dict[str, Any]:
    """Parse Antigravity transcript.jsonl for exact per-step context tokens and token totals."""
    root = brain_root or _brain_root()
    tpath = root / conversation_id / ".system_generated" / "logs" / "transcript.jsonl"
    out: Dict[str, Any] = {
        "conversation_id": conversation_id,
        "transcript_found": False,
        "planner_steps": 0,
        "tool_steps": 0,
        "first_context_tokens": 0,
        "peak_context_tokens": 0,
        "last_context_tokens": 0,
        "input_tokens": 0,
        "cache_read_tokens": 0,
        "output_tokens": 0,
        "goal_complete_emitted": False,
        "child_conversation_ids": [],
    }
    if not tpath.is_file():
        return out

    out["transcript_found"] = True
    child_ids: Set[str] = set()
    try:
        with tpath.open("r", encoding="utf-8", errors="replace") as fh:
            for raw in fh:
                raw = raw.strip()
                if not raw:
                    continue
                try:
                    obj = json.loads(raw)
                except json.JSONDecodeError:
                    continue
                if not isinstance(obj, dict):
                    continue
                step_type = obj.get("type")
                if step_type == "PLANNER_RESPONSE" and obj.get("source") in (None, "MODEL"):
                    out["planner_steps"] += 1
                    inp = int(obj.get("input_tokens") or 0)
                    cache = int(obj.get("cache_read_tokens") or 0)
                    otp = int(obj.get("output_tokens") or 0)
                    ctx = inp + cache
                    out["input_tokens"] += inp
                    out["cache_read_tokens"] += cache
                    out["output_tokens"] += otp
                    if ctx > 0:
                        if out["first_context_tokens"] == 0:
                            out["first_context_tokens"] = ctx
                        if ctx > out["peak_context_tokens"]:
                            out["peak_context_tokens"] = ctx
                        out["last_context_tokens"] = ctx
                    content = str(obj.get("content") or "")
                    if "<!-- GOAL_COMPLETE -->" in content:
                        out["goal_complete_emitted"] = True
                    tcalls = obj.get("tool_calls")
                    if isinstance(tcalls, list):
                        out["tool_steps"] += len(tcalls)
                # Look for subagent conversation IDs referenced in generic/tool output
                for key in ("conversation_id", "conversationId"):
                    val = obj.get(key)
                    if isinstance(val, str) and val and val != conversation_id:
                        child_ids.add(val)
    except OSError:
        pass

    out["child_conversation_ids"] = sorted(child_ids)
    return out


def parse_stream_json_lines(lines: List[str]) -> Dict[str, Any]:
    """Parse NDJSON lines produced by `agy --output-format stream-json`."""
    conversation_id = ""
    model = ""
    status = ""
    error = ""
    response_parts: List[str] = []
    final_response: Optional[str] = None
    duration_seconds = 0.0
    num_turns = 0
    result_usage: Dict[str, int] = {}
    step_contexts: List[int] = []
    tool_steps = 0
    subagent_cids: Set[str] = set()

    for raw in lines:
        raw = raw.strip()
        if not raw:
            continue
        try:
            ev = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if not isinstance(ev, dict):
            continue
        etype = ev.get("event")
        if etype == "init":
            conversation_id = str(ev.get("conversation_id") or conversation_id)
            init_obj = ev.get("init") or {}
            if isinstance(init_obj, dict) and init_obj.get("model"):
                model = str(init_obj["model"])
        elif etype == "step_update":
            su = ev.get("step_update") or {}
            if not isinstance(su, dict):
                continue
            if not conversation_id and su.get("conversation_id"):
                conversation_id = str(su["conversation_id"])
            if su.get("state") == "DONE":
                stype = su.get("step_type")
                if stype == "tool":
                    tool_steps += 1
                if stype == "agent_response":
                    td = su.get("text_delta")
                    if isinstance(td, str) and td:
                        response_parts.append(td)
                usage = su.get("usage")
                if isinstance(usage, dict) and stype == "agent_response":
                    ctx = int(usage.get("input_tokens") or 0) + int(usage.get("cache_read_tokens") or 0)
                    if ctx > 0:
                        step_contexts.append(ctx)
                sub_info = su.get("subagent_info")
                if isinstance(sub_info, dict):
                    subs = sub_info.get("subagents") or []
                    if isinstance(subs, list):
                        for s in subs:
                            if isinstance(s, dict) and s.get("conversation_id"):
                                subagent_cids.add(str(s["conversation_id"]))
        elif etype == "result":
            res = ev.get("result") or {}
            if not isinstance(res, dict):
                continue
            if res.get("conversation_id"):
                conversation_id = str(res["conversation_id"])
            status = str(res.get("status") or "")
            error = str(res.get("error") or "")
            if isinstance(res.get("response"), str):
                final_response = res["response"]
            if res.get("duration_seconds") is not None:
                try:
                    duration_seconds = float(res["duration_seconds"])
                except (TypeError, ValueError):
                    pass
            if res.get("num_turns") is not None:
                try:
                    num_turns = int(res["num_turns"])
                except (TypeError, ValueError):
                    pass
            usage = res.get("usage")
            if isinstance(usage, dict):
                result_usage = {
                    "input_tokens": int(usage.get("input_tokens") or 0),
                    "output_tokens": int(usage.get("output_tokens") or 0),
                    "thinking_tokens": int(usage.get("thinking_tokens") or 0),
                    "cache_read_tokens": int(usage.get("cache_read_tokens") or 0),
                    "total_tokens": int(usage.get("total_tokens") or 0),
                }

    response_text = final_response if final_response is not None else "".join(response_parts)
    return {
        "conversation_id": conversation_id,
        "model": model,
        "status": status,
        "error": error,
        "response": response_text,
        "duration_seconds": duration_seconds,
        "num_turns": num_turns,
        "usage": result_usage,
        "step_contexts": step_contexts,
        "tool_steps": tool_steps,
        "subagent_cids": sorted(subagent_cids),
    }


def main() -> int:
    real_agy = os.environ.get("BENCH_REAL_AGY", "agy")
    telemetry_log = os.environ.get("BENCH_TELEMETRY_LOG", "").strip()
    arm_tag = os.environ.get("BENCH_ARM_TAG", "")
    scenario_id = os.environ.get("BENCH_SCENARIO_ID", "")
    hard_timeout_env = os.environ.get("BENCH_HARD_TIMEOUT", "").strip()
    hard_timeout: Optional[float] = float(hard_timeout_env) if hard_timeout_env else None

    cli_args = list(sys.argv[1:])
    has_out_fmt = any(a == "--output-format" or a.startswith("--output-format=") for a in cli_args)
    cmd = [real_agy]
    if not has_out_fmt:
        cmd += ["--output-format", "stream-json"]
    cmd += cli_args

    t0 = time.monotonic()
    timed_out = False
    captured_lines: List[str] = []
    stderr_text = ""
    rc = 0

    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
    )
    try:
        assert proc.stdout is not None
        assert proc.stderr is not None
        # Read stdout with an overall wall-clock deadline if configured
        if hard_timeout is None:
            for line in proc.stdout:
                captured_lines.append(line)
            stderr_text = proc.stderr.read()
            rc = proc.wait()
        else:
            import select

            deadline = t0 + hard_timeout
            fds = [proc.stdout.fileno(), proc.stderr.fileno()]
            stdout_buf = ""
            stderr_buf = ""
            while fds:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    timed_out = True
                    proc.terminate()
                    try:
                        proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait()
                    rc = 124
                    break
                rlist, _, _ = select.select(fds, [], [], min(1.0, remaining))
                for fd in rlist:
                    chunk = os.read(fd, 65536).decode("utf-8", errors="replace")
                    if not chunk:
                        fds.remove(fd)
                        continue
                    if fd == proc.stdout.fileno():
                        stdout_buf += chunk
                        while "\n" in stdout_buf:
                            ln, stdout_buf = stdout_buf.split("\n", 1)
                            captured_lines.append(ln + "\n")
                    else:
                        stderr_buf += chunk
            if stdout_buf:
                captured_lines.append(stdout_buf)
            stderr_text = stderr_buf
            if not timed_out:
                rc = proc.wait()
    except KeyboardInterrupt:
        proc.terminate()
        proc.wait()
        return 130

    wall_seconds = round(time.monotonic() - t0, 3)
    parsed = parse_stream_json_lines(captured_lines)
    # agy exits with code 3 / DEADLINE_EXCEEDED when --print-timeout fires
    if (
        rc == 3
        or parsed["status"] == "DEADLINE_EXCEEDED"
        or "print_timeout" in stderr_text
        or "print timeout" in stderr_text.lower()
    ):
        timed_out = True

    tr = inspect_transcript(parsed["conversation_id"]) if parsed["conversation_id"] else {}
    step_ctxs = parsed["step_contexts"]
    peak_ctx = max([tr.get("peak_context_tokens", 0)] + step_ctxs) if step_ctxs else tr.get("peak_context_tokens", 0)
    first_ctx = tr.get("first_context_tokens", 0) or (step_ctxs[0] if step_ctxs else 0)
    last_ctx = tr.get("last_context_tokens", 0) or (step_ctxs[-1] if step_ctxs else 0)

    usage = dict(parsed["usage"])
    if not usage and tr.get("transcript_found"):
        inp = tr.get("input_tokens", 0)
        otp = tr.get("output_tokens", 0)
        cache = tr.get("cache_read_tokens", 0)
        usage = {
            "input_tokens": inp,
            "output_tokens": otp,
            "thinking_tokens": 0,
            "cache_read_tokens": cache,
            "total_tokens": inp + otp,
        }

    # Sum nested subagent usage if stream-json reported subagent conversation IDs
    sub_cids = sorted(set(parsed["subagent_cids"]) | set(tr.get("child_conversation_ids") or []))
    subagent_usage = {"input_tokens": 0, "cache_read_tokens": 0, "output_tokens": 0, "planner_steps": 0}
    for scid in sub_cids:
        str_info = inspect_transcript(scid)
        if str_info.get("transcript_found"):
            subagent_usage["input_tokens"] += str_info["input_tokens"]
            subagent_usage["cache_read_tokens"] += str_info["cache_read_tokens"]
            subagent_usage["output_tokens"] += str_info["output_tokens"]
            subagent_usage["planner_steps"] += str_info["planner_steps"]

    record = {
        "scenario_id": scenario_id,
        "arm_tag": arm_tag,
        "conversation_id": parsed["conversation_id"],
        "model": parsed["model"],
        "status": "TIMEOUT" if timed_out else (parsed["status"] or ("SUCCESS" if rc == 0 else "ERROR")),
        "error": parsed["error"] or (f"Hard timeout after {hard_timeout}s" if timed_out else ""),
        "exit_code": rc,
        "timed_out": timed_out,
        "wall_seconds": wall_seconds,
        "duration_seconds": parsed["duration_seconds"] or wall_seconds,
        "num_turns": parsed["num_turns"],
        "planner_steps": tr.get("planner_steps", len(step_ctxs)),
        "tool_steps": max(parsed["tool_steps"], tr.get("tool_steps", 0)),
        "first_context_tokens": first_ctx,
        "peak_context_tokens": peak_ctx,
        "last_context_tokens": last_ctx,
        "goal_complete_emitted": bool(tr.get("goal_complete_emitted", False)),
        "usage": usage,
        "subagent_cids": sub_cids,
        "subagent_usage": subagent_usage,
    }

    if telemetry_log:
        log_path = Path(telemetry_log)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record) + "\n")

    if parsed["response"]:
        sys.stdout.write(parsed["response"])
        if not parsed["response"].endswith("\n"):
            sys.stdout.write("\n")
    elif stderr_text and rc != 0:
        sys.stderr.write(stderr_text)

    return rc


if __name__ == "__main__":
    raise SystemExit(main())
