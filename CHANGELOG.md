# Changelog

All notable changes to `floating-loop` will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.3] - 2026-12-03

### Added
- **Reproducible `/goal` vs. `floating-loop` benchmark suite (`benchmarks/`, `docs/BENCHMARKS.md`, `README.md`)**: Five apples-to-apples live scenarios (`s1` Multi-Story Build, `s2` Edge-Case Dual-Gate, `s3` Autoresearch Keep-or-Revert, `s4` Stall Circuit Breaker, `s5` Parallel DAG Swarm) with untouched external holdout graders, `stream-json` + `transcript.jsonl` telemetry aggregation (including parallel subagents), offline `--dry-run` self-check, unit tests (`tests/test_benchmarks.py`), and Markdown/JSON report rendering (`benchmarks/render_report.py`).
- **GitHub Pages showcase & interactive benchmarks site (`site/`, `.github/workflows/pages.yml`)**: Static editorial showcase site deployed to `https://lepida-io.github.io/floating-loop/` featuring interactive architecture diagrams, execution-mode command switcher, live benchmark charts rendered from `site/data/benchmarks.json`, and per-trial telemetry explorer.

### Changed
- **Pipelined & fault-isolated worktree swarm (`scripts/workflows/floating_swarm.py`)**: Pipelined `Implement -> Pre-Verify -> Adversarial Verifier` per story inside `parallel()` with per-story `try/except Exception` fault isolation so a transient subagent error only retries the affected story instead of aborting sibling worktrees in the wave. Added regression coverage in `tests/test_floating_swarm.py`.
- **Autoresearch prompt pacing (`scripts/prompts/autoresearch.md`)**: Guided optimization turns toward fast, testable incremental hypotheses so high-thinking models commit verified steps before timeout.
- **Docs, skills & CLI alignment**: Preserved `--model default` retry escalation in `scripts/floating-loop.sh`, fixed `prd-to-loop` `archive-check` ordering before overwriting `prd.json`, resolved hook script paths in `scripts/stop-hook.py`, and aligned `README.md`, `SECURITY.md`, `CONTRIBUTING.md`, and `tests/test_e2e_live.sh`.

## [0.1.2] - 2026-12-02

### Fixed
- **Swarm branch safety & integration (`scripts/workflows/floating_swarm.py`)**: Enforced assigned `floating-loop/worker-*` branch names before deletion so rogue worker outputs can never delete `main` or the feature branch; skipped `.gitignore`d files (such as `progress.txt`) during state commits; handled external `prd_path` values and mismatched LLM `storyId`s without crashing; added configurable `verify_timeout` (default `300s`) around post-merge verification.
- **Workspace fingerprinting (`scripts/loop_core.py`)**: Switched `git status` to `-c core.quotePath=false -uall` so edits inside newly created untracked directories count as progress and do not falsely trip the circuit breaker.
- **External CLI runner (`scripts/floating-loop.sh`)**: Restored the working tree and cleaned untracked artifacts on crashed or reverted autoresearch turns; fixed literal `\n` in verify-failure feedback; reset error streaks across PRD story transitions; sanitized newlines before `IFS=$'\x1f' read`; added clean error handling for missing CLI option values.
- **Active-loop guard (`scripts/guard-hook.py`)**: Blocked `rm -rf ${HOME}` / `"${HOME}"` variants and IDE file-edit tool names (`write_to_file`, `replace_file_content`, `multi_replace_file_content`) targeting `.floating-loop/sessions/`.
- **Schema & docs**: Fixed the 404 `$id` URL in `schemas/prd.schema.json`, replaced the retired `gemini-3.8-flash-low` example in `README.md` and `tests/test_e2e_live.sh` with `gemini-4-neon-low`, parameterized `README.md` Quickstart paths with `$LOOP_ROOT` for installed plugins, documented `takeover` in `CONTRIBUTING.md`, and added `bash -n` shell syntax checks to `tests/run_all.sh`.

## [0.1.1] - 2026-11-26

### Fixed
- CI Python syntax check now compiles `scripts/workflows/floating_swarm.py` with `ast.PyCF_ALLOW_TOP_LEVEL_AWAIT`. The intentional top-level `await` (Antigravity `run_workflow` injects an async runtime) no longer fails `python3 -m py_compile` on `ubuntu-latest` and `macos-latest`. The await itself is unchanged.

### Changed
- Replaced `assets/logo.svg` with a transparent 128×128 woven infinity ribbon (cyan `#38BDF8` to purple `#C084FC`). `plugin.json` `logo` stays `assets/logo.svg`.
- README install instructions now include the partner Marketplace id `floating-loop@antigravity-plugins-partners`, the App deep link, and the Antigravity CLI download docs. License remains MIT.

## [0.1.0] - 2026-11-26

### Added
- Native Google Antigravity (`agy`) plugin layout (`plugin.json`, `hooks.json`, `rules/AGENTS.md`, `skills/`, `scripts/`, `assets/logo.svg`).
- **Four execution topologies**:
  - **Mode A**: In-session `Stop` hook loop (`scripts/stop-hook.py`) with `conversationId` isolation, Antigravity `transcript.jsonl` + `transcript_full.jsonl` parsing, Dual-Gate `verifyCommand` backpressure, 3-state circuit breaker, and context-rot token ceiling.
  - **Mode B**: External fresh-context CLI runner (`scripts/floating-loop.sh`) supporting `prd`, `prompt`, and Karpathy-inspired `autoresearch` keep-or-revert modes with automatic model/effort escalation on retry.
  - **Mode C**: Parallel worktree DAG swarm (`scripts/workflows/floating_swarm.py`) using Antigravity `run_workflow` (`workspace="share"`), Kahn DAG wave scheduling, an independent `pro`-tier Adversarial Verifier, and post-merge backpressure rollback.
  - **Mode D**: Live `/swarm` Coordinator-Worker-Verifier playbook (`skills/floating-swarm/SKILL.md`).
- Active-loop `PreToolUse` safety guardrail (`scripts/guard-hook.py`) blocking catastrophic `rm`, force-pushes, unauthorized `git reset --hard`, and `.floating-loop/sessions/` tampering.
- Four bundled skills: `floating-loop`, `floating-swarm`, `prd`, and `prd-to-loop`.
- Mid-run takeover (`scripts/loop-ctl.py takeover`) from upstream `claude-ralph-loop` (`.claude/ralph-loop.local.md`) and `snarktank/ralph` (`prd.json` + `progress.txt`).
- Zero-dependency stdlib Python 3.8+ core (`scripts/loop_core.py`) and JSON Schema (`schemas/prd.schema.json`).
- Offline unit, hook, swarm workflow, and mocked CLI integration test suite (`tests/run_all.sh`).
