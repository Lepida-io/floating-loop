<p align="center">
  <img src="assets/logo.svg" width="96" height="96" alt="floating-loop logo" />
</p>

<h1 align="center">floating-loop</h1>

<p align="center">
  <strong>Autonomous Ralph-inspired iterative loops, keep-or-revert autoresearch, and parallel multi-agent worktree swarms built natively for Google Antigravity (<code>agy</code>)</strong><br />
  <em>Because in Antigravity, loops float.</em>
</p>

<p align="center">
  <a href="https://lepida-io.github.io/floating-loop/"><img src="https://img.shields.io/badge/docs%20%26%20benchmarks-GitHub%20Pages-0284C7.svg" alt="Docs and Benchmarks Site" /></a>
  <a href="https://github.com/Lepida-io/floating-loop/actions/workflows/ci.yml"><img src="https://github.com/Lepida-io/floating-loop/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="MIT License" /></a>
  <img src="https://img.shields.io/badge/Antigravity-Native%20Plugin-38BDF8.svg" alt="Google Antigravity Native Plugin" />
  <img src="https://img.shields.io/badge/dependencies-zero%20(Python%203.8%2B%20stdlib)-818CF8.svg" alt="Zero External Dependencies" />
</p>

<p align="center">
  <a href="https://lepida-io.github.io/floating-loop/"><strong>Website &amp; Interactive Benchmarks</strong></a> &middot;
  <a href="docs/BENCHMARKS.md"><strong>Benchmark Report</strong></a> &middot;
  <a href="https://github.com/Lepida-io/floating-loop/releases"><strong>Releases</strong></a>
</p>

---

## What Is Floating Loop?

`floating-loop` evolves the classic [Ralph Wiggum autonomous loop](https://ghuntley.com/ralph/) (`snarktank/ralph` + `claude-ralph-loop`) for Google Antigravity's native customization and orchestration primitives — adding mechanical verification, circuit breakers, context-rot telemetry, keep-or-revert metric optimization, and parallel Git worktree DAG swarms with **zero external dependencies**.

### Why Floating Loop vs. Classic Ralph Loops?

| Capability | Classic Ralph Loop | `floating-loop` |
| --- | --- | --- |
| **Completion Integrity** | Trusts `<promise>` text alone | **Dual-Gate Verification**: independently runs `verifyCommand` and rejects premature promises or fake `passes: true` |
| **Stall & Error Protection** | Loops until max iterations | **3-State Circuit Breaker** (`CLOSED -> HALF_OPEN -> OPEN`) on zero-diff stalls or repeated identical errors |
| **Context-Rot Defense** | None (in-session degrades silently) | Reads `input_tokens + cache_read_tokens` from Antigravity `transcript.jsonl` and pauses cleanly at ceiling |
| **Parallel Execution** | Sequential single-agent only | **Parallel Worktree DAG Swarm** (`dependsOn` waves in `workspace="share"` worktrees + `pro`-tier Adversarial Verifier) |
| **Optimization Loops** | Feature tasks only | **Autoresearch Keep-or-Revert Mode** (`results.tsv` + automatic `git reset --hard` on metric regression) |
| **Retry Intelligence** | Same model every attempt | **Role Hats & Model/Effort Cascade**: steps up model/effort automatically when verification fails |
| **Active-Loop Safety** | Relies on prompt instructions | **`PreToolUse` Guardrail**: blocks `rm -rf /`, `git push --force`, unauthorized `git reset --hard`, and state tampering |
| **Upstream Migration** | Start from scratch | **Mid-Run Takeover**: resume active `claude-ralph-loop`, Gemini Ralph, or `snarktank/ralph` runs without losing progress |

### Floating Loop vs. Antigravity Built-in `/goal` (Benchmarks)

<!-- BENCHMARKS:START -->
Measured live on `agy` `1.5.23` using `gemini-4-neon-high` (1 trial/scenario, untouched external holdout graders, `stream-json` + `transcript.jsonl` telemetry, commit `08574b6`). Full raw data & reproduction steps in [docs/BENCHMARKS.md](docs/BENCHMARKS.md) · [Interactive charts](https://lepida-io.github.io/floating-loop/#benchmarks).

| Scenario | Built-in `/goal` | `floating-loop` | Key Takeaway |
| --- | --- | --- | --- |
| **Multi-Story Build** (Mode B: PRD Fresh-Context) | 6/6 · Peak ctx 58.9k · 5m 29s | 6/6 · Peak ctx 56.1k · 14m 41s | Fresh per-story context caps peak window at 56.1k vs 58.9k (5% smaller); warm-cache `/goal` is faster on small greenfield builds |
| **Edge-Case Gate** (Mode A: Stop Hook + Dual-Gate) | 5/5 · 3m 26s · 74.7k tok | 5/5 · 2m 38s · 63.1k tok | 23% faster and 15% fewer billable tokens with external Dual-Gate test verification |
| **Autoresearch Opt** (Mode B: Autoresearch) | 412,530 -> 4,964 ops (-98.8%) · timed out (`exit 3`) · Peak 63.2k | 412,530 -> 4,964 ops (-98.8%) · clean (`exit 0`) · Peak 39.2k | Matched optimal ops (`-98.8%`) at 38% smaller peak context (39.2k vs 63.2k), cleanly reverted timed-out turn & exited `0` (while `/goal` timed out mid-turn at `exit 3`) |
| **Stall Circuit Breaker** (Mode B: 3-State Circuit Breaker) | Stopped (15 steps, no CB) · 2m 24s · 65.7k tok | CB OPEN (exit 2) · 2m 00s · 55.9k tok | Deterministic CB OPEN halt (16% faster, 15% fewer billable tokens vs unguarded `/goal`) |
| **Parallel DAG Swarm** (Mode C: Worktree DAG Swarm) | 6/6 · 4m 04s · 64.9k tok | 6/6 · 9m 15s · 806.5k tok · 12 subagents | Isolated parallel worktrees + `pro` Adversarial Verifier (12 subagents); sequential `/goal` is faster/cheaper on small 6-file repos |

**Rule of thumb:** Use Antigravity's built-in `/goal` for fast, interactive single-session tasks where you want zero setup. Reach for `floating-loop` when you need **independent shell/verifier backpressure**, **fresh contexts across multi-story PRDs**, **automatic keep-or-revert metric optimization**, **circuit-breaker spend limits**, or **parallel Git worktree DAG waves**.
<!-- BENCHMARKS:END -->

---

## Which Mode Should I Use?

| Mode | Best For | Context | Entrypoint |
| --- | --- | --- | --- |
| **Mode A — In-Session `Stop` Hook** | Fast interactive bug-fixing & test polishing | Shared session (with token ceiling) | `hooks.json` + `scripts/loop-ctl.py start` |
| **Mode B — Fresh-Context CLI (`prd` / `prompt`)** | Multi-story overnight feature builds | Fresh `agy -p` per iteration (zero rot) | `scripts/floating-loop.sh --mode prd` |
| **Mode B — Autoresearch** | Optimizing latency, bundle size, score, or benchmarks | Fresh `agy -p` + keep-or-revert | `scripts/floating-loop.sh --mode autoresearch` |
| **Mode C — Worktree DAG Swarm** | Large PRDs with independent parallelizable stories | Isolated `workspace="share"` worktrees | `floating-swarm` skill -> `floating_swarm.py` |
| **Mode D — Live `/swarm` Playbook** | Exploratory, cross-cutting epics needing coordination | Shared Antigravity `/swarm` board | `floating-swarm` skill |
| **Takeover** | Migrating an in-progress `claude-ralph-loop`, Gemini Ralph, or `snarktank/ralph` run | Preserves state, branch & `progress.txt` | `scripts/loop-ctl.py takeover` |

---

## Installation

### Prerequisites
- [Google Antigravity CLI (`agy`)](https://antigravity.google/docs/getting-started/) installed and authenticated ([download Antigravity](https://antigravity.google/download))
- Python `3.8+` (stdlib only — no `pip install`, `jq`, or Node required)
- `bash` 3.2+ and `git`

### Install from GitHub (Available Immediately)

```bash
agy plugin install https://github.com/Lepida-io/floating-loop
```

### Install from the Antigravity Plugin Marketplace

Partner install id: `floating-loop@antigravity-plugins-partners` *(submitted for Partner Marketplace review; use GitHub install above if not yet live in your catalog)*

```bash
agy plugin install floating-loop@antigravity-plugins-partners
```

Or open [Floating Loop in the Antigravity Marketplace](antigravity://customizations/marketplaces/antigravity-plugins-partners/plugins/floating-loop) (**Customizations → Marketplace**). Once listed, the catalog card appears on the [Marketplace plugins page](https://antigravity.google/docs/marketplace/?plugin=floating-loop#browse-marketplace-plugins).

### Local Development / Clone

```bash
git clone https://github.com/Lepida-io/floating-loop.git
cd floating-loop
agy plugin validate . --strict
agy plugin install .
```

Verify the plugin is installed and enabled:

```bash
agy plugin list
```

---

## Quickstart

> **Using an installed plugin?** Ask `agy` in natural language to invoke the bundled `prd`, `prd-to-loop`, `floating-loop`, or `floating-swarm` skills directly — or set `LOOP_ROOT="${HOME}/.gemini/config/plugins/floating-loop"` (use `LOOP_ROOT="."` in a local clone) to run the CLI scripts below from any project directory.

### 1. Author a PRD & Convert to `prd.json`
Inside `agy`, ask Antigravity to use the `prd` skill to plan your feature (`tasks/prd-<feature>.md`), then run `prd-to-loop` to produce a validated, dependency-tagged `prd.json`.

### 2. In-Session `Stop` Hook Loop (Mode A)
```bash
python3 "$LOOP_ROOT/scripts/loop-ctl.py" start \
  --cwd "$(pwd)" \
  --conversation-id "<your-conversation-id>" \
  --max-iterations 15 \
  --completion-promise "DONE" \
  --verify-cmd "pytest -q" \
  --prompt "Fix all failing tests in tests/auth/ without skipping any assertions."
```
*(Omit `--conversation-id` when arming from a separate terminal — the loop is saved to `pending.json` and automatically claimed by the first `Stop` hook within 60 minutes.)*

Monitor, reset, or stop at any time:
```bash
python3 "$LOOP_ROOT/scripts/loop-ctl.py" status --cwd "$(pwd)"
python3 "$LOOP_ROOT/scripts/loop-ctl.py" cancel --cwd "$(pwd)"
python3 "$LOOP_ROOT/scripts/loop-ctl.py" reset-cb --cwd "$(pwd)"
```

### 3. External Fresh-Context CLI Loop (Mode B — Zero Context Rot)
```bash
# Preview assembled prompt & command without side effects
"$LOOP_ROOT/scripts/floating-loop.sh" --mode prd --prd "$LOOP_ROOT/examples/prd.json.example" --dry-run

# Run overnight PRD loop (defaults to gemini-4-neon-high -> gemini-4-neon-xhigh on retry; pass --model default to inherit CLI setting)
"$LOOP_ROOT/scripts/floating-loop.sh" \
  --mode prd \
  --prd prd.json \
  --max-iterations 20 \
  --cb-threshold 3
```

### 4. Autoresearch Keep-or-Revert Loop (Metric Optimization)
```bash
"$LOOP_ROOT/scripts/floating-loop.sh" \
  --mode autoresearch \
  --goal "Minimize JSON parser p95 latency" \
  --metric-cmd "python3 bench/p95.py" \
  --direction minimize \
  --verify-cmd "pytest -q" \
  --max-iterations 15
```
Improvements are kept and logged to `results.tsv`; regressions or broken tests are automatically reverted via `git reset --hard`.

### 5. Mid-Run Takeover from Upstream Ralph Loops
Resume an in-progress `claude-ralph-loop` (`.claude/ralph-loop.local.md`), Gemini Ralph (`.gemini/ralph-loop.local.md`), or `snarktank/ralph` (`prd.json` + `progress.txt`) run directly in Antigravity:
```bash
python3 "$LOOP_ROOT/scripts/loop-ctl.py" takeover \
  --cwd "$(pwd)" \
  --verify-cmd "npm run typecheck && npm test"
```
- Imports exact `iteration`, `max_iterations`, `completion_promise`, and prompt from `.claude/ralph-loop.local.md` or `.gemini/ralph-loop.local.md` (archiving the old file so hooks never collide).
- Preserves existing `progress.txt`, `ralph/<feature>` branch, and `passes: true` stories from `snarktank/ralph`, surfaces interrupted uncommitted edits and `CLAUDE.md` notes, and auto-serializes legacy `dependsOn`-less PRDs inside `floating_swarm.py`.

### 6. Parallel Worktree DAG Swarm (Mode C — `run_workflow`)
Ask Antigravity to activate the `floating-swarm` skill, which validates your `prd.json` waves and invokes `run_workflow` on `scripts/workflows/floating_swarm.py` — fanning out independent stories in `workspace="share"` worktrees and gating merges behind an independent `pro`-tier Adversarial Verifier.

---

## Architecture

```text
floating-loop/                          # Native Antigravity plugin root
├── plugin.json                         # Plugin manifest (Marketplace + `agy plugin install`)
├── assets/
│   └── logo.svg                        # 128×128 transparent Marketplace icon
├── hooks.json                          # Antigravity Stop + PreToolUse lifecycle hooks
├── rules/
│   └── AGENTS.md                       # Loop discipline, promise integrity, backpressure rules
├── skills/
│   ├── floating-loop/SKILL.md          # Core controller (Modes A, B, Autoresearch, status/cancel)
│   ├── floating-swarm/SKILL.md         # Multi-agent orchestration (run_workflow DAG + /swarm)
│   ├── prd/SKILL.md                    # Dependency-aware PRD authoring skill
│   └── prd-to-loop/SKILL.md            # PRD -> validated prd.json DAG converter skill
├── scripts/
│   ├── loop_core.py                    # Shared stdlib-only Python 3 core (zero external deps)
│   ├── stop-hook.py                    # Antigravity Stop hook (Dual-Gate + CB + context ceiling)
│   ├── guard-hook.py                   # Active-loop PreToolUse safety guard
│   ├── loop-ctl.py                     # CLI: start, status, cancel, reset-cb, takeover, validate-prd, next-story, next-wave
│   ├── floating-loop.sh                # External fresh-context agy -p runner (prd/prompt/autoresearch)
│   ├── prompts/                        # Iteration, autoresearch, and role-hat prompt templates
│   └── workflows/
│       └── floating_swarm.py           # Native `run_workflow` parallel worktree DAG + verifier
├── schemas/prd.schema.json             # JSON Schema for enhanced prd.json
├── examples/prd.json.example           # Multi-wave example PRD
├── benchmarks/                         # Reproducible `/goal` vs. `floating-loop` benchmark harness & raw JSON results
├── docs/BENCHMARKS.md                  # Full benchmark methodology, raw per-trial metrics, and reproduction guide
├── site/                               # Static GitHub Pages site (deployed via `.github/workflows/pages.yml`)
├── tests/                              # Automated unit, hook, swarm, benchmark, and CLI integration tests
└── .agents/skills.json                 # Local workspace pointer to root `skills/` (zero duplication)
```

---

## Safety & Security

- **Active-Loop `PreToolUse` Guardrail**: Zero-overhead passthrough outside active loops; during an active loop, blocks catastrophic `rm -rf` on `/`, `~`, `$HOME`, or `${HOME}`, `git push --force`, unauthorized `git reset --hard`, direct edits (including IDE edit tools) on `.floating-loop/sessions/`, and unguarded shell operations on `.floating-loop/`.
- **PRD Anti-Tampering & Swarm Branch Safety**: Mode B snapshots `prd.json` before every iteration and restores it if story IDs are removed, corrupted, or non-target stories are marked complete. Mode C enforces assigned `floating-loop/worker-*` branches, rejects worker edits to `prd.json`, and bounds post-merge verification via `verify_timeout`.
- **Bounded Execution**: Always configure `--max-iterations` and `--cb-threshold`. Run unattended `--dangerously-skip-permissions` loops (Mode B) only on dedicated feature branches or isolated sandboxes.

See [SECURITY.md](SECURITY.md) for full details and vulnerability reporting.

---

## Running Tests

Offline strict plugin validation, syntax checks, Python unit/hook/swarm tests, and mocked CLI integration tests:

```bash
bash tests/run_all.sh
```

Live end-to-end tests against the real `agy` CLI (Stop hook + Dual-Gate, external PRD loop, Autoresearch keep-or-revert, and mid-run upstream Ralph takeover):

```bash
bash tests/test_e2e_live.sh --model gemini-4-neon-low
```

---

## Contributing & Changelog

- Contributions are welcome! Read [CONTRIBUTING.md](CONTRIBUTING.md) for architecture invariants and verification commands.
- See [CHANGELOG.md](CHANGELOG.md) for release history.

## Acknowledgments

Inspired by [Geoff Huntley's Ralph Wiggum technique](https://ghuntley.com/ralph/), `snarktank/ralph`, `claude-ralph-loop`, and Andrej Karpathy's autoresearch keep-or-revert workflow.

## License

Released under the [MIT License](LICENSE).
