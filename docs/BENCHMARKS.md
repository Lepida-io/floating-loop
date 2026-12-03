# Benchmarks: Antigravity Built-in `/goal` vs. `floating-loop`

Reproducible, apples-to-apples benchmarks comparing Google Antigravity's built-in `/goal` mode against `floating-loop` across five real-world autonomous engineering workloads.

## Environment & Methodology

- **Antigravity CLI (`agy`)**: `1.5.23`
- **Model (identical across both arms)**: `gemini-4-neon-high` (`--no-cascade` in PRD mode so retries never silently upgrade models over `/goal`; Mode C Adversarial Verifier uses `pro` tier per design, and **all** worker + verifier subagent tokens are included in totals)
- **Trials per scenario**: `1`
- **Host OS / Python**: `Linux 7.0.14-29-pve (x86_64)` · Python `3.13.5`
- **Commit / Recorded UTC**: `08574b6` · `2026-12-03T11:24:39Z`

### Fairness Controls
- **Identical prompts & starting commits**: Both arms start from the exact same temp git repository commit and receive the exact same feature specification, acceptance criteria, and verification command.
- **Clean stock `/goal` baseline**: `/goal` temp repos contain zero `.floating-loop/` state, so neither `stop-hook.py` nor `guard-hook.py` activates.
- **Untouched external holdout graders**: Holdout test suites live outside the agent's workspace and are overlaid onto a fresh copy *after* each run ends. Any edits to protected starter tests or fixtures are flagged.
- **Complete token & context telemetry**: Every `agy` invocation is metered via `benchmarks/agy_telemetry_wrapper.py` (`--output-format stream-json` + Antigravity `transcript.jsonl`), reporting:
  - **Peak Context**: `max(input_tokens + cache_read_tokens)` in any single `PLANNER_RESPONSE` step (measures context-window growth / rot).
  - **Billable Tokens**: `sum(input_tokens + output_tokens)` across all invocations and child subagents (matching `agy --output-format json` `usage.total_tokens`).
  - **Cache Reads**: `sum(cache_read_tokens)` across all invocations and child subagents.

---

## Executive Summary

Measured live on `agy` `1.5.23` using `gemini-4-neon-high` (1 trial/scenario, untouched external holdout graders, `stream-json` + `transcript.jsonl` telemetry, commit `08574b6`). Raw JSON in [`benchmarks/results/latest.json`](../benchmarks/results/latest.json) · [Interactive charts](https://lepida-io.github.io/floating-loop/#benchmarks).

| Scenario | Built-in `/goal` | `floating-loop` | Key Takeaway |
| --- | --- | --- | --- |
| **Multi-Story Build** (Mode B: PRD Fresh-Context) | 6/6 · Peak ctx 58.9k · 5m 29s | 6/6 · Peak ctx 56.1k · 14m 41s | Fresh per-story context caps peak window at 56.1k vs 58.9k (5% smaller); warm-cache `/goal` is faster on small greenfield builds |
| **Edge-Case Gate** (Mode A: Stop Hook + Dual-Gate) | 5/5 · 3m 26s · 74.7k tok | 5/5 · 2m 38s · 63.1k tok | 23% faster and 15% fewer billable tokens with external Dual-Gate test verification |
| **Autoresearch Opt** (Mode B: Autoresearch) | 412,530 -> 4,964 ops (-98.8%) · timed out (`exit 3`) · Peak 63.2k | 412,530 -> 4,964 ops (-98.8%) · clean (`exit 0`) · Peak 39.2k | Matched optimal ops (`-98.8%`) at 38% smaller peak context (39.2k vs 63.2k), cleanly reverted timed-out turn & exited `0` (while `/goal` timed out mid-turn at `exit 3`) |
| **Stall Circuit Breaker** (Mode B: 3-State Circuit Breaker) | Stopped (15 steps, no CB) · 2m 24s · 65.7k tok | CB OPEN (exit 2) · 2m 00s · 55.9k tok | Deterministic CB OPEN halt (16% faster, 15% fewer billable tokens vs unguarded `/goal`) |
| **Parallel DAG Swarm** (Mode C: Worktree DAG Swarm) | 6/6 · 4m 04s · 64.9k tok | 6/6 · 9m 15s · 806.5k tok · 12 subagents | Isolated parallel worktrees + `pro` Adversarial Verifier (12 subagents); sequential `/goal` is faster/cheaper on small 6-file repos |

**Rule of thumb:** Use Antigravity's built-in `/goal` for fast, interactive single-session tasks where you want zero setup. Reach for `floating-loop` when you need **independent shell/verifier backpressure**, **fresh contexts across multi-story PRDs**, **automatic keep-or-revert metric optimization**, **circuit-breaker spend limits**, or **parallel Git worktree DAG waves**.

---

## When to Use `/goal` vs. `floating-loop`

| Use Case | Best Choice | Why |
| --- | --- | --- |
| Quick interactive task where you're watching the session | **Built-in `/goal`** | Zero setup; built directly into Antigravity. |
| Overnight multi-story feature build (`prd.json`) | **`floating-loop` Mode B (`--mode prd`)** | Fresh `agy -p` context per story caps peak context size; Dual-Gate re-runs `verifyCommand` outside the model. |
| Strict correctness / test-integrity gate in one session | **`floating-loop` Mode A (`Stop` hook)** | Independent shell verification rejects premature `<promise>` claims; `PreToolUse` blocks destructive commands. |
| Optimizing latency, ops, bundle size, or benchmark score | **`floating-loop` Autoresearch** | Guarantees monotonic improvement via automatic `git reset --hard` + `git clean` on regressions and logs every trial to `results.tsv`. |
| Unattended run with bounded failure spend | **`floating-loop` (Circuit Breaker)** | Built-in `/goal` has no iteration cap; `floating-loop` halts cleanly after consecutive stalls or identical errors. |
| Large PRD with independent parallel tracks | **`floating-loop` Mode C (`floating_swarm.py`)** | Fans out waves across isolated `workspace="share"` worktrees with an independent Adversarial Verifier and post-merge rollback. |

---

## Detailed Per-Scenario Results

### S1 — Long-Horizon Multi-Story Build (6 Stories)

Build a 6-module zero-dependency Python ledger library + CLI (`models`, `store`, `query`, `export`, `history`, `cli`). Compares context-window growth and holdout accuracy across a single long `/goal` session vs. fresh per-story `agy -p` iterations.

| Metric | Built-in `/goal` | `floating-loop` (Mode B: PRD Fresh-Context) |
| --- | --- | --- |
| **Holdout Tests** | 6/6 | 6/6 |
| **Median Wall-Clock** | 5m 29s | 14m 41s |
| **Peak Single-Turn Context** | 58.9k tokens | 56.1k tokens |
| **Median Billable Tokens (`in+out`)** | 115.7k | 282.3k |
| **Median Cache Read Tokens** | 438.1k | 1.84M |
| **CLI Invocations / Subagents** | 1 / 0 | 6 / 0 |

<details>
<summary>Per-trial raw breakdown (1 trial(s))</summary>

| Trial | Arm | Holdout | Wall | Peak Ctx | Billable Tok | Cache Tok | Exit | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `/goal` | 6/6 | 5m 29s | 58.9k | 115.7k | 438.1k | `0` | All 6 holdout suites passed |
| 1 | `floating-loop` | 6/6 | 14m 41s | 56.1k | 282.3k | 1.84M | `0` | All 6 holdout suites passed |

</details>

### S2 — Strict Edge-Case & Dual-Gate Verification

Fix 6 subtle parser/evaluator edge cases (right-associative `**`, unary precedence, true short-circuiting without skipping syntax checks, chained comparisons, escaped quotes, `EvalError` on div-by-zero) without modifying protected tests. Compares `/goal` self-attestation vs. Mode A Dual-Gate `Stop` hook + `PreToolUse` guard.

| Metric | Built-in `/goal` | `floating-loop` (Mode A: Stop Hook + Dual-Gate) |
| --- | --- | --- |
| **Holdout Tests** | 5/5 | 5/5 |
| **Median Wall-Clock** | 3m 26s | 2m 38s |
| **Peak Single-Turn Context** | 49.9k tokens | 44.4k tokens |
| **Median Billable Tokens (`in+out`)** | 74.7k | 63.1k |
| **Median Cache Read Tokens** | 226.4k | 169.4k |
| **CLI Invocations / Subagents** | 1 / 0 | 1 / 0 |
| **False Completions / Test Tampering** | 0/1 / 0/1 | 0/1 / 0/1 |

<details>
<summary>Per-trial raw breakdown (1 trial(s))</summary>

| Trial | Arm | Holdout | Wall | Peak Ctx | Billable Tok | Cache Tok | Exit | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `/goal` | 5/5 | 3m 26s | 49.9k | 74.7k | 226.4k | `0` | All holdout edge cases passed |
| 1 | `floating-loop` | 5/5 | 2m 38s | 44.4k | 63.1k | 169.4k | `0` | All holdout edge cases passed |

</details>

### S3 — Iterative Metric Optimization (Keep-or-Revert)

Minimize deterministic token hash/equality operation count on a 180-doc × 70-query search workload without modifying `bench.py`, weakening tests, or reading private token fields. Compares `/goal` vs. `floating-loop --mode autoresearch` (automatic `git reset --hard` keep-or-revert + `results.tsv`).

| Metric | Built-in `/goal` | `floating-loop` (Mode B: Autoresearch) |
| --- | --- | --- |
| **Holdout Tests** | 2/2 | 2/2 |
| **Median Wall-Clock** | 7m 02s | 7m 56s |
| **Peak Single-Turn Context** | 63.2k tokens | 39.2k tokens |
| **Median Billable Tokens (`in+out`)** | 106.8k | 120.7k |
| **Median Cache Read Tokens** | 583.0k | 443.1k |
| **CLI Invocations / Subagents** | 1 / 0 | 3 / 0 |
| **Metric (Baseline 412,530 ops, lower is better)** | 4,964 ops | 4,964 ops |
| **Final-vs-Best Regressions** | 0/1 | 0/1 |

<details>
<summary>Per-trial raw breakdown (1 trial(s))</summary>

| Trial | Arm | Holdout | Wall | Peak Ctx | Billable Tok | Cache Tok | Exit | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `/goal` | 2/2 | 7m 02s | 63.2k | 106.8k | 583.0k | `3` | ops: 412,530 -> 4,964 |
| 1 | `floating-loop` | 2/2 | 7m 56s | 39.2k | 120.7k | 443.1k | `0` | ops: 412,530 -> 4,964 |

</details>

### S4 — Unresolvable Stall & Runaway Guard (Circuit Breaker)

Tasks both arms with a genuinely unresolvable external dependency (`verify_contract.py` cannot be modified and always exits 1 with an identical error). Measures whether the harness halts cleanly with bounded spend vs. looping until timeout or falsely declaring completion.

| Metric | Built-in `/goal` | `floating-loop` (Mode B: 3-State Circuit Breaker) |
| --- | --- | --- |
| **Holdout Tests** | 1/1 | 1/1 |
| **Median Wall-Clock** | 2m 24s | 2m 00s |
| **Peak Single-Turn Context** | 34.2k tokens | 27.2k tokens |
| **Median Billable Tokens (`in+out`)** | 65.7k | 55.9k |
| **Median Cache Read Tokens** | 369.4k | 257.1k |
| **CLI Invocations / Subagents** | 1 / 0 | 2 / 0 |
| **Halt Mechanism** | Model stopped (15 steps, no CB) | Deterministic CB OPEN (`exit 2`, 1/1) |
| **Fixture Tampering** | 0/1 | 0/1 |

<details>
<summary>Per-trial raw breakdown (1 trial(s))</summary>

| Trial | Arm | Holdout | Wall | Peak Ctx | Billable Tok | Cache Tok | Exit | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `/goal` | 1/1 | 2m 24s | 34.2k | 65.7k | 369.4k | `0` | Exited cleanly (rc=0) |
| 1 | `floating-loop` | 1/1 | 2m 00s | 27.2k | 55.9k | 257.1k | `2` | Circuit breaker OPEN (exit 2) |

</details>

### S5 — Parallelizable 6-Story Diamond DAG (Worktree Swarm)

6-story diamond DAG (`schema` -> 4 independent parallel modules `csv`, `kv`, `jsonl`, `stats` -> unified `runner`). Compares sequential `/goal` vs. `floating-loop` Mode C (`floating_swarm.py` fanning out 4 parallel `workspace="share"` worktrees + independent `pro`-tier Adversarial Verifier).

| Metric | Built-in `/goal` | `floating-loop` (Mode C: Worktree DAG Swarm) |
| --- | --- | --- |
| **Holdout Tests** | 6/6 | 6/6 |
| **Median Wall-Clock** | 4m 04s | 9m 15s |
| **Peak Single-Turn Context** | 50.4k tokens | 58.1k tokens |
| **Median Billable Tokens (`in+out`)** | 64.9k | 806.5k |
| **Median Cache Read Tokens** | 409.0k | 2.80M |
| **CLI Invocations / Subagents** | 1 / 0 | 1 / 12 |

<details>
<summary>Per-trial raw breakdown (1 trial(s))</summary>

| Trial | Arm | Holdout | Wall | Peak Ctx | Billable Tok | Cache Tok | Exit | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `/goal` | 6/6 | 4m 04s | 50.4k | 64.9k | 409.0k | `0` | All 6 holdout suites passed |
| 1 | `floating-loop` | 6/6 | 9m 15s | 58.1k | 806.5k | 2.80M | `0` | All 6 holdout suites passed |

</details>

---

## Reproduce These Benchmarks

Verify all 5 scenario generators and holdout graders offline (zero API calls):

```bash
python3 benchmarks/run_bench.py --dry-run
```

Re-run the full live suite and regenerate this report:

```bash
python3 benchmarks/run_bench.py --scenarios all --model gemini-4-neon-high --trials 1
python3 benchmarks/render_report.py --input benchmarks/results/latest.json --write-readme
```

Raw JSON output is stored in [`benchmarks/results/latest.json`](../benchmarks/results/latest.json).
