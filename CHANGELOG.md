# Changelog

All notable changes to `floating-loop` will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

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
