"""Floating Loop — Antigravity `run_workflow` Parallel Worktree DAG Swarm.

Run via Antigravity's `run_workflow` tool:
    run_workflow(
        ScriptPath="/abs/path/to/scripts/workflows/floating_swarm.py",
        Description="Run Floating Loop parallel DAG swarm on prd.json",
        Args={
            "prd_path": "prd.json",
            "max_waves": 10,
            "max_concurrency": 4,
            "max_retries_per_story": 2,
            "verify_timeout": 300,
            "worker_model": "pro",
            "verifier_model": "pro",
            "escalate_model": "pro",
            "allow_implicit_parallel": False,
            "dry_run": False,
        },
    )

Note: Antigravity `run_workflow` executes scripts in an isolated Python process
where top-level `await`, `log`, `phase`, `agent`, `parallel`, `WORKSPACES`, and
`args` are injected as globals (and local modules are not importable).
"""

import datetime as dt
import json
import re
import subprocess
from pathlib import Path

# ---------------------------------------------------------------------------
# Structured JSON Schemas enforced on every worker & adversarial verifier
# ---------------------------------------------------------------------------

IMPLEMENTER_SCHEMA = {
    "type": "object",
    "required": ["storyId", "branch", "commitSha", "summary", "filesChanged", "checksRun", "selfVerified"],
    "properties": {
        "storyId": {"type": "string"},
        "branch": {"type": "string"},
        "commitSha": {"type": "string"},
        "summary": {"type": "string"},
        "filesChanged": {"type": "array", "items": {"type": "string"}},
        "checksRun": {"type": "array", "items": {"type": "string"}},
        "selfVerified": {"type": "boolean"},
        "learnings": {"type": "string"},
    },
}

VERIFIER_SCHEMA = {
    "type": "object",
    "required": ["storyId", "approved", "summary", "findings", "missingCriteria"],
    "properties": {
        "storyId": {"type": "string"},
        "approved": {"type": "boolean"},
        "summary": {"type": "string"},
        "findings": {"type": "array", "items": {"type": "string"}},
        "missingCriteria": {"type": "array", "items": {"type": "string"}},
    },
}

VALID_WORKFLOW_MODELS = {"inherit", "flash_lite", "flash", "pro"}


def _git(cwd: Path, git_args: list, check: bool = False) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(cwd), *git_args],
        capture_output=True,
        text=True,
        check=check,
    )


def _normalize_model(value: str, fallback: str = "inherit") -> str:
    if value in VALID_WORKFLOW_MODELS:
        return value
    return fallback if fallback in VALID_WORKFLOW_MODELS else "inherit"


def _slug(value: str) -> str:
    return re.sub(r"[^a-zA-Z0-9._-]+", "-", value.strip()).strip("-") or "story"


def _safe_delete_worker_branch(cwd: Path, branch: str, expected_branch: str, feature_branch: str) -> None:
    """Delete a temporary worker branch only when it matches the expected worker ref."""
    if (
        not branch
        or branch != expected_branch
        or not branch.startswith("floating-loop/worker-")
        or branch == feature_branch
    ):
        return
    if _git(cwd, ["show-ref", "--verify", "--quiet", f"refs/heads/{branch}"]).returncode == 0:
        _git(cwd, ["branch", "-D", branch])


def _stage_if_trackable(cwd: Path, path: Path) -> bool:
    """Stage path if it resides inside cwd and is not ignored by .gitignore."""
    try:
        rel = path.resolve().relative_to(cwd).as_posix()
    except ValueError:
        return False
    if _git(cwd, ["check-ignore", "-q", "--", rel]).returncode == 0:
        return False
    _git(cwd, ["add", "--", rel], check=True)
    return True


def _compute_ready_wave(prd: dict, exhausted_ids: set) -> tuple:
    stories = prd.get("userStories") or []
    passed_ids = {s["id"] for s in stories if s.get("passes") is True}
    ready = []
    blocked = []
    for idx, s in enumerate(stories):
        sid = s["id"]
        if s.get("passes") is True or sid in exhausted_ids:
            continue
        deps = s.get("dependsOn") or []
        missing = [d for d in deps if d not in passed_ids]
        if not missing:
            ready.append((int(s.get("priority", 9999)), idx, s))
        else:
            blocked.append((sid, missing))
    ready.sort(key=lambda item: (item[0], item[1]))
    return [item[2] for item in ready], blocked, len(passed_ids), len(stories)


def _ensure_feature_branch(cwd: Path, branch_name: str) -> None:
    cur = _git(cwd, ["rev-parse", "--abbrev-ref", "HEAD"]).stdout.strip()
    if cur == branch_name:
        return
    exists = _git(cwd, ["show-ref", "--verify", "--quiet", f"refs/heads/{branch_name}"]).returncode == 0
    if exists:
        _git(cwd, ["checkout", branch_name], check=True)
    else:
        _git(cwd, ["checkout", "-b", branch_name], check=True)


def _read_patterns_header(progress_path: Path) -> str:
    if not progress_path.is_file():
        return ""
    text = progress_path.read_text(encoding="utf-8", errors="replace")
    return text[:2500]


def _append_progress(progress_path: Path, story_id: str, title: str, summary: str, learnings: str) -> None:
    if not progress_path.is_file():
        progress_path.write_text(
            "# Floating Loop Progress Log\n\n## Codebase Patterns\n\n---\n",
            encoding="utf-8",
        )
    ts = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    entry = (
        f"\n## {ts} - {story_id}: {title}\n"
        f"- Summary: {summary}\n"
        f"- Learnings: {learnings or 'None noted'}\n"
        "---\n"
    )
    with progress_path.open("a", encoding="utf-8") as fh:
        fh.write(entry)


def _build_implementer_prompt(
    story: dict,
    feature_branch: str,
    worker_branch: str,
    base_sha: str,
    verify_cmd: str,
    patterns_excerpt: str,
    prior_feedback: str,
) -> str:
    criteria_lines = "\n".join(f"- {c}" for c in story.get("acceptanceCriteria", []))
    files_hint = ", ".join(story.get("filesHint") or []) or "(none specified)"
    hat = story.get("hat", "implementer")
    feedback_block = ""
    if prior_feedback:
        feedback_block = (
            "\n## Prior Adversarial Verifier / Merge Feedback (MUST ADDRESS)\n"
            f"{prior_feedback}\n"
        )
    return (
        f"Implement story {story['id']} ({story['title']}) in isolated worktree branch `{worker_branch}`.\n\n"
        f"## Role / Hat: {hat}\n"
        f"You are working inside an isolated `workspace='share'` copy of the repository.\n"
        f"Base feature branch: `{feature_branch}` (commit `{base_sha[:12]}`).\n\n"
        f"## Story Details\n"
        f"- ID: `{story['id']}`\n"
        f"- Title: {story['title']}\n"
        f"- Description: {story['description']}\n"
        f"- Suggested files scope: {files_hint}\n"
        f"- Acceptance Criteria:\n{criteria_lines}\n"
        f"{feedback_block}\n"
        f"## Codebase Patterns (from progress.txt)\n{patterns_excerpt or '(none yet)'}\n\n"
        "## Strict Execution Steps\n"
        f"1. Create and check out your dedicated worker branch from `{base_sha}`:\n"
        f"   `git checkout -B {worker_branch} {base_sha}`\n"
        "2. Implement ONLY this single story cleanly. Do NOT edit `prd.json` or `progress.txt` (the integrator updates those after verification and merge).\n"
        f"3. Run quality checks{f': `{verify_cmd}`' if verify_cmd else ' (typecheck/lint/tests)'}. Do NOT skip or weaken tests.\n"
        f"4. Commit all changes on `{worker_branch}` with message `feat: {story['id']} - {story['title']}` and confirm `git status` is clean.\n"
        "5. Call `finish` returning the exact JSON schema with `branch`, `commitSha`, `filesChanged`, `checksRun`, and `selfVerified`.\n"
    )


def _build_verifier_prompt(
    story: dict,
    impl_result: dict,
    base_sha: str,
    verify_cmd: str,
) -> str:
    criteria_lines = "\n".join(f"- {c}" for c in story.get("acceptanceCriteria", []))
    return (
        f"Adversarially verify worker branch `{impl_result['branch']}` for story {story['id']}.\n\n"
        "## Adversarial Verifier Mandate\n"
        "Your job is to FIND defects, unfulfilled acceptance criteria, edge-case bugs, skipped/weakened tests, or out-of-scope edits.\n"
        "Do NOT trust the implementer's summary without reading the real diff!\n\n"
        f"## Target Story: {story['id']} — {story['title']}\n"
        f"Description: {story['description']}\n"
        f"Acceptance Criteria:\n{criteria_lines}\n\n"
        "## Implementer Claim\n"
        f"```json\n{json.dumps(impl_result, indent=2)}\n```\n\n"
        "## Verification Procedure (Read-Only Inspection)\n"
        f"1. Inspect the exact diff against base `{base_sha}`:\n"
        f"   `git diff --stat {base_sha}..{impl_result['branch']}` and `git diff {base_sha}..{impl_result['branch']}`\n"
        "2. Confirm every single acceptance criterion is genuinely satisfied in the diff.\n"
        "3. Confirm no tests were deleted, skipped, or weakened, and no unrelated files or `prd.json` were modified.\n"
        f"4. Verify tests/checks cover the new behavior{f' (project verifyCommand: `{verify_cmd}`)' if verify_cmd else ''}.\n"
        "5. Do NOT modify files in the workspace. Call `finish` with `approved: true` ONLY if zero blocking issues exist; "
        "otherwise set `approved: false` and list exact actionable `findings` and `missingCriteria`.\n"
    )


async def run_floating_swarm() -> dict:
    if args.get("cwd"):
        cwd = Path(str(args["cwd"])).resolve()
    elif WORKSPACES:
        cwd = Path(WORKSPACES[0]).resolve()
    else:
        cwd = Path.cwd().resolve()
    prd_path = Path(args.get("prd_path", "prd.json"))
    if not prd_path.is_absolute():
        prd_path = cwd / prd_path
    progress_path = cwd / "progress.txt"

    if not prd_path.is_file():
        raise FileNotFoundError(f"PRD file not found: {prd_path}")

    prd = json.loads(prd_path.read_text(encoding="utf-8"))
    feature_branch = prd["branchName"]
    default_verify = prd.get("verifyCommand", "")
    max_waves = int(args.get("max_waves", 10))
    max_concurrency = max(1, int(args.get("max_concurrency", 4)))
    allow_implicit_parallel = bool(args.get("allow_implicit_parallel", False))
    max_retries = int(args.get("max_retries_per_story", prd.get("maxRetriesPerStory", 2)))
    verify_timeout = max(1, int(args.get("verify_timeout", 300)))
    worker_model_default = _normalize_model(str(args.get("worker_model", "pro")), "pro")
    verifier_model = _normalize_model(str(args.get("verifier_model", "pro")), "pro")
    escalate_model = _normalize_model(str(args.get("escalate_model", "pro")), "pro")
    dry_run = bool(args.get("dry_run", False))

    # Legacy snarktank/ralph PRDs omit `dependsOn` and rely on `priority` for sequential order.
    # Auto-serialize to concurrency=1 unless stories explicitly declare `dependsOn` or opted in.
    stories_all = prd.get("userStories") or []
    has_explicit_deps = any("dependsOn" in s for s in stories_all)
    if not has_explicit_deps and max_concurrency > 1 and not allow_implicit_parallel:
        max_concurrency = 1
        log(
            "Legacy prd.json detected (no 'dependsOn' fields): serializing waves to concurrency=1 "
            "in priority order. Add 'dependsOn' or set allow_implicit_parallel=True to parallelize."
        )

    phase("Plan")
    if dry_run:
        ready, blocked, passed_cnt, total_cnt = _compute_ready_wave(prd, set())
        log(f"[DRY-RUN] Project={prd['project']} Branch={feature_branch} ({passed_cnt}/{total_cnt} passed)")
        log(f"[DRY-RUN] Ready wave ({len(ready)}): {[s['id'] for s in ready[:max_concurrency]]}")
        log(f"[DRY-RUN] Blocked ({len(blocked)}): {blocked}")
        return {
            "dryRun": True,
            "readyWave": [s["id"] for s in ready[:max_concurrency]],
            "blocked": blocked,
        }

    # Ensure clean git working tree before starting parallel worktree waves
    dirty = _git(cwd, ["status", "--porcelain", "--", ".", ":(exclude).floating-loop"]).stdout.strip()
    if dirty:
        raise RuntimeError(f"Working tree is dirty. Commit or stash changes before running floating_swarm:\n{dirty}")

    _ensure_feature_branch(cwd, feature_branch)
    log(f"Floating Swarm active on branch `{feature_branch}` (max_waves={max_waves}, concurrency={max_concurrency})")

    retry_counts = {}
    retry_feedback = {}
    exhausted_ids = set()
    merged_stories = []

    for wave_idx in range(1, max_waves + 1):
        prd = json.loads(prd_path.read_text(encoding="utf-8"))
        ready, blocked, passed_cnt, total_cnt = _compute_ready_wave(prd, exhausted_ids)

        if passed_cnt == total_cnt:
            log(f"All {total_cnt}/{total_cnt} stories verified and merged!")
            break
        if not ready:
            log(f"Stopping: no ready stories remaining (exhausted={sorted(exhausted_ids)}, blocked={blocked}).")
            break

        batch = ready[:max_concurrency]
        base_sha = _git(cwd, ["rev-parse", "HEAD"], check=True).stdout.strip()
        patterns_excerpt = _read_patterns_header(progress_path)

        # Phase A + B: Pipelined parallel isolated worktree implementation -> pre-verifier -> Adversarial Verifier
        # Pipelining per story overlaps verification of faster stories with implementation of slower stories,
        # and catching per-story exceptions prevents a single transient subagent failure from cancelling the wave.
        phase(f"Wave {wave_idx}: Implement ({', '.join(s['id'] for s in batch)})")
        log(f"Dispatching {len(batch)} parallel worker(s) from base {base_sha[:12]}")

        expected_branches = {
            s["id"]: f"floating-loop/worker-{_slug(s['id'])}-w{wave_idx}-a{retry_counts.get(s['id'], 0) + 1}"
            for s in batch
        }
        try:
            prd_rel = prd_path.resolve().relative_to(cwd).as_posix()
        except ValueError:
            prd_rel = None

        async def _run_story_pipeline(story):
            sid = story["id"]
            attempt = retry_counts.get(sid, 0) + 1
            worker_branch = expected_branches[sid]
            story_verify = story.get("verifyCommand") or default_verify
            chosen_model = (
                escalate_model
                if attempt > 1
                else _normalize_model(str(story.get("model") or worker_model_default), worker_model_default)
            )
            prompt = _build_implementer_prompt(
                story=story,
                feature_branch=feature_branch,
                worker_branch=worker_branch,
                base_sha=base_sha,
                verify_cmd=story_verify,
                patterns_excerpt=patterns_excerpt,
                prior_feedback=retry_feedback.get(sid, ""),
            )
            try:
                raw_res = await agent(
                    prompt=prompt,
                    schema=IMPLEMENTER_SCHEMA,
                    role=f"Implement {sid} (attempt {attempt})",
                    workspace="share",
                    model=chosen_model,
                )
            except Exception as exc:
                log(f"WORKER ERROR {sid}: {exc}")
                return (
                    {"storyId": sid, "branch": "", "summary": f"Worker agent failed: {exc}"},
                    {
                        "storyId": sid,
                        "approved": False,
                        "summary": f"Worker agent runtime error: {exc}",
                        "findings": [str(exc)],
                        "missingCriteria": ["Retry story implementation after transient agent error"],
                    },
                )

            if isinstance(raw_res, dict):
                res = dict(raw_res)
                res["storyId"] = sid
            else:
                res = {"storyId": sid, "branch": "", "summary": "Malformed worker response"}

            # Pre-verifier branch & anti-tampering gate (read-only git queries; saves verifier tokens on bad branches)
            wbranch = str(res.get("branch") or "")
            if wbranch != worker_branch:
                return (
                    res,
                    {
                        "storyId": sid,
                        "approved": False,
                        "summary": f"Worker returned unexpected branch `{wbranch}` (expected `{worker_branch}`).",
                        "findings": [f"Branch mismatch: got `{wbranch}`, expected `{worker_branch}`"],
                        "missingCriteria": [f"Commit changes to assigned worker branch `{worker_branch}`"],
                    },
                )
            if _git(cwd, ["show-ref", "--verify", "--quiet", f"refs/heads/{wbranch}"]).returncode != 0:
                return (
                    res,
                    {
                        "storyId": sid,
                        "approved": False,
                        "summary": f"Worker branch `{wbranch}` does not exist in repository.",
                        "findings": [f"Missing branch ref: {wbranch}"],
                        "missingCriteria": ["Commit changes to dedicated worker branch"],
                    },
                )
            ahead = _git(cwd, ["rev-list", "--count", f"{base_sha}..{wbranch}"]).stdout.strip()
            if not ahead.isdigit() or int(ahead) == 0:
                return (
                    res,
                    {
                        "storyId": sid,
                        "approved": False,
                        "summary": f"Worker branch `{wbranch}` has zero commits ahead of base {base_sha[:12]}.",
                        "findings": ["No commits produced on worker branch"],
                        "missingCriteria": ["Implement story and commit changes"],
                    },
                )
            changed_files = [
                line.strip()
                for line in _git(cwd, ["diff", "--name-only", f"{base_sha}..{wbranch}"]).stdout.splitlines()
                if line.strip()
            ]
            if prd_rel is not None and prd_rel in changed_files:
                return (
                    res,
                    {
                        "storyId": sid,
                        "approved": False,
                        "summary": f"Worker modified `{prd_rel}` directly (forbidden in parallel swarm mode).",
                        "findings": [f"Forbidden modification to {prd_rel}"],
                        "missingCriteria": ["Do not modify prd.json inside worker branches"],
                    },
                )

            # Independent Adversarial Verifier starts immediately once this worker's branch passes pre-checks
            v_prompt = _build_verifier_prompt(story, res, base_sha, story_verify)
            try:
                raw_v = await agent(
                    prompt=v_prompt,
                    schema=VERIFIER_SCHEMA,
                    role=f"Adversarial Verifier {sid}",
                    workspace="inherit",
                    model=verifier_model,
                )
            except Exception as exc:
                log(f"VERIFIER ERROR {sid}: {exc}")
                return (
                    res,
                    {
                        "storyId": sid,
                        "approved": False,
                        "summary": f"Adversarial verifier runtime error: {exc}",
                        "findings": [str(exc)],
                        "missingCriteria": ["Retry story after transient verifier error"],
                    },
                )

            if isinstance(raw_v, dict):
                return res, raw_v
            return (
                res,
                {
                    "storyId": sid,
                    "approved": False,
                    "summary": "Adversarial verifier returned malformed verdict payload.",
                    "findings": ["Non-object verifier response"],
                    "missingCriteria": [],
                },
            )

        story_outcomes = await parallel(batch, _run_story_pipeline)
        story_by_id = {s["id"]: s for s in batch}
        impl_results = [pair[0] for pair in story_outcomes]
        verdict_by_id = {pair[0]["storyId"]: pair[1] for pair in story_outcomes}

        # Phase C: Sequential Integration, Post-Merge Backpressure & State Persistence
        phase(f"Wave {wave_idx}: Integrate & Gate")
        wave_merged = 0
        for res in impl_results:
            sid = res["storyId"]
            story = story_by_id[sid]
            verdict = verdict_by_id[sid]
            expected_branch = expected_branches[sid]
            wbranch = str(res.get("branch") or "")

            if not verdict.get("approved"):
                findings = verdict.get("findings") or []
                missing = verdict.get("missingCriteria") or []
                msg = (
                    f"Adversarial verifier rejected {sid}: {verdict.get('summary')}\n"
                    f"Findings: {findings}\nMissing criteria: {missing}"
                )
                log(f"REJECTED {sid}: {verdict.get('summary')}")
                retry_counts[sid] = retry_counts.get(sid, 0) + 1
                retry_feedback[sid] = msg
                _safe_delete_worker_branch(cwd, expected_branch, expected_branch, feature_branch)
                if retry_counts[sid] > max_retries:
                    exhausted_ids.add(sid)
                    log(f"CIRCUIT BREAKER: {sid} exceeded max_retries ({max_retries}).")
                continue

            pre_merge_sha = _git(cwd, ["rev-parse", "HEAD"], check=True).stdout.strip()
            merge_proc = _git(cwd, ["merge", "--no-ff", "--no-edit", wbranch])
            if merge_proc.returncode != 0:
                _git(cwd, ["merge", "--abort"])
                log(f"MERGE CONFLICT on {sid} ({wbranch}) — queued for clean retry on updated base.")
                retry_counts[sid] = retry_counts.get(sid, 0) + 1
                retry_feedback[sid] = (
                    f"Branch `{wbranch}` had a merge conflict against `{feature_branch}`. "
                    "Re-implement cleanly on top of the updated base commit."
                )
                _safe_delete_worker_branch(cwd, wbranch, expected_branch, feature_branch)
                if retry_counts[sid] > max_retries:
                    exhausted_ids.add(sid)
                continue

            story_verify = story.get("verifyCommand") or default_verify
            if story_verify:
                verify_failed_msg = ""
                try:
                    vproc = subprocess.run(
                        story_verify,
                        shell=True,
                        cwd=str(cwd),
                        capture_output=True,
                        text=True,
                        timeout=verify_timeout,
                    )
                    if vproc.returncode != 0:
                        tail = ((vproc.stdout or "") + "\n" + (vproc.stderr or ""))[-2500:].strip()
                        verify_failed_msg = (
                            f"Post-merge `{story_verify}` failed (exit {vproc.returncode}):\n{tail}"
                        )
                        log(f"POST-MERGE VERIFY FAILED for {sid} (exit {vproc.returncode}) — reverted merge.")
                except subprocess.TimeoutExpired as exc:
                    out = ""
                    if exc.stdout:
                        out += exc.stdout.decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else exc.stdout
                    if exc.stderr:
                        out += "\n" + (exc.stderr.decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else exc.stderr)
                    tail = out[-2500:].strip()
                    verify_failed_msg = (
                        f"Post-merge `{story_verify}` timed out after {verify_timeout}s:\n{tail}"
                    ).strip()
                    log(f"POST-MERGE VERIFY TIMED OUT for {sid} ({verify_timeout}s) — reverted merge.")

                if verify_failed_msg:
                    _git(cwd, ["reset", "--hard", pre_merge_sha], check=True)
                    retry_counts[sid] = retry_counts.get(sid, 0) + 1
                    retry_feedback[sid] = verify_failed_msg
                    _safe_delete_worker_branch(cwd, wbranch, expected_branch, feature_branch)
                    if retry_counts[sid] > max_retries:
                        exhausted_ids.add(sid)
                    continue

            # Persist passes=true in prd.json + append progress.txt and commit
            prd_latest = json.loads(prd_path.read_text(encoding="utf-8"))
            for item in prd_latest["userStories"]:
                if item["id"] == sid:
                    item["passes"] = True
                    item["notes"] = f"Verified & merged via floating_swarm wave {wave_idx}"
                    break
            prd_path.write_text(json.dumps(prd_latest, indent=2) + "\n", encoding="utf-8")
            _append_progress(
                progress_path,
                sid,
                story["title"],
                res.get("summary", ""),
                res.get("learnings", ""),
            )
            _stage_if_trackable(cwd, prd_path)
            _stage_if_trackable(cwd, progress_path)
            if _git(cwd, ["diff", "--cached", "--quiet"]).returncode != 0:
                _git(cwd, ["commit", "-m", f"chore(floating-loop): mark {sid} verified"], check=True)
            _safe_delete_worker_branch(cwd, wbranch, expected_branch, feature_branch)

            merged_stories.append(sid)
            wave_merged += 1
            log(f"MERGED & VERIFIED {sid} ({story['title']})")

        if wave_merged == 0 and all(sid in exhausted_ids for sid in story_by_id):
            log("Circuit breaker: zero stories merged in wave and retries exhausted. Halting.")
            break

    final_prd = json.loads(prd_path.read_text(encoding="utf-8"))
    _, final_blocked, final_passed, final_total = _compute_ready_wave(final_prd, exhausted_ids)
    summary = {
        "branchName": feature_branch,
        "passed": final_passed,
        "total": final_total,
        "allPassed": final_passed == final_total,
        "mergedInRun": merged_stories,
        "exhausted": sorted(exhausted_ids),
        "blocked": final_blocked,
    }
    log(f"Swarm finished: {json.dumps(summary)}")
    return summary


result = await run_floating_swarm()
print(json.dumps(result, indent=2))
