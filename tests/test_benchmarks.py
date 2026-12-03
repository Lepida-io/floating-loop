#!/usr/bin/env python3
"""Offline unit tests for benchmarks/ harness, telemetry parser, scenarios, and report renderer."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
BENCH_DIR = REPO_ROOT / "benchmarks"
sys.path.insert(0, str(BENCH_DIR))

import agy_telemetry_wrapper  # noqa: E402
import harness  # noqa: E402
import render_report  # noqa: E402


class TestBenchmarksOffline(unittest.TestCase):
    def test_dry_run_validates_all_five_scenarios_and_prds_offline(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(BENCH_DIR / "run_bench.py"), "--dry-run"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        for sid in ("s1", "s2", "s3", "s4", "s5"):
            self.assertIn(f"OK {sid}", proc.stdout)

    def test_stream_json_and_transcript_telemetry_aggregation_with_subagents(self) -> None:
        lines = [
            json.dumps({"event": "init", "conversation_id": "cid-parent", "init": {"model": "gemini-4-neon-high"}}),
            json.dumps(
                {
                    "event": "step_update",
                    "step_update": {
                        "conversation_id": "cid-parent",
                        "step_index": 1,
                        "state": "DONE",
                        "step_type": "agent_response",
                        "text_delta": "Working...",
                        "usage": {"input_tokens": 12000, "cache_read_tokens": 0, "output_tokens": 200},
                    },
                }
            ),
            json.dumps(
                {
                    "event": "step_update",
                    "step_update": {
                        "conversation_id": "cid-parent",
                        "step_index": 2,
                        "state": "DONE",
                        "step_type": "tool",
                        "tool_name": "invoke_subagent",
                        "subagent_info": {"subagents": [{"conversation_id": "cid-child-1"}]},
                    },
                }
            ),
            json.dumps(
                {
                    "event": "step_update",
                    "step_update": {
                        "conversation_id": "cid-parent",
                        "step_index": 3,
                        "state": "DONE",
                        "step_type": "agent_response",
                        "text_delta": "Done.",
                        "usage": {"input_tokens": 2000, "cache_read_tokens": 25000, "output_tokens": 150},
                    },
                }
            ),
            json.dumps(
                {
                    "event": "result",
                    "result": {
                        "conversation_id": "cid-parent",
                        "status": "SUCCESS",
                        "response": "Done.",
                        "duration_seconds": 14.5,
                        "num_turns": 1,
                        "usage": {
                            "input_tokens": 14000,
                            "output_tokens": 350,
                            "thinking_tokens": 100,
                            "cache_read_tokens": 25000,
                            "total_tokens": 14350,
                        },
                    },
                }
            ),
        ]
        parsed = agy_telemetry_wrapper.parse_stream_json_lines(lines)
        self.assertEqual(parsed["conversation_id"], "cid-parent")
        self.assertEqual(parsed["step_contexts"], [12000, 27000])
        self.assertEqual(parsed["subagent_cids"], ["cid-child-1"])
        self.assertEqual(parsed["usage"]["total_tokens"], 14350)

        # Verify inspect_transcript reads transcript.jsonl cleanly
        with tempfile.TemporaryDirectory() as tmp:
            brain = Path(tmp)
            tfile = brain / "cid-child-1" / ".system_generated" / "logs" / "transcript.jsonl"
            tfile.parent.mkdir(parents=True)
            tfile.write_text(
                json.dumps(
                    {
                        "step_index": 1,
                        "source": "MODEL",
                        "type": "PLANNER_RESPONSE",
                        "input_tokens": 5000,
                        "cache_read_tokens": 1000,
                        "output_tokens": 300,
                        "content": "Subagent finished\n<!-- GOAL_COMPLETE -->",
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            tr = agy_telemetry_wrapper.inspect_transcript("cid-child-1", brain_root=brain)
            self.assertTrue(tr["transcript_found"])
            self.assertEqual(tr["peak_context_tokens"], 6000)
            self.assertEqual(tr["output_tokens"], 300)
            self.assertTrue(tr["goal_complete_emitted"])

    def test_render_report_updates_docs_and_readme_markers(self) -> None:
        sample = {
            "meta": {
                "timestamp": "2026-12-03T00:00:00Z",
                "model": "gemini-4-neon-high",
                "agy_version": "1.5.22",
                "git_commit": "abc1234",
                "os": "Linux",
                "python_version": "3.11.0",
            },
            "scenarios": {
                "s1": {
                    "id": "s1",
                    "title": "Multi-Story Build",
                    "short_title": "Multi-Story Build",
                    "fl_mode": "prd",
                    "fl_mode_label": "Mode B: PRD",
                    "description": "Test scenario",
                    "trials": [
                        {
                            "trial": 1,
                            "goal": {
                                "run": {
                                    "wall_seconds": 120.0,
                                    "exit_code": 0,
                                    "telemetry": {
                                        "peak_context_tokens": 90000,
                                        "billable_total_tokens": 45000,
                                        "cache_read_tokens": 120000,
                                        "invocations": 1,
                                        "subagent_count": 0,
                                    },
                                },
                                "grade": {"passed": True, "tests_passed": 6, "tests_total": 6, "pass_rate": 1.0, "notes": "ok"},
                            },
                            "floating_loop": {
                                "run": {
                                    "wall_seconds": 110.0,
                                    "exit_code": 0,
                                    "telemetry": {
                                        "peak_context_tokens": 30000,
                                        "billable_total_tokens": 40000,
                                        "cache_read_tokens": 80000,
                                        "invocations": 6,
                                        "subagent_count": 0,
                                    },
                                },
                                "grade": {"passed": True, "tests_passed": 6, "tests_total": 6, "pass_rate": 1.0, "notes": "ok"},
                            },
                        }
                    ],
                }
            },
        }
        md = render_report.render_full_benchmarks_md(sample)
        self.assertIn("Antigravity Built-in `/goal` vs. `floating-loop`", md)
        self.assertIn("67% smaller", md)

        # Ensure S4 distinguishes /goal non-CB exit from floating-loop CB OPEN
        s4_goal = render_report._outcome_cell(
            "s4",
            {"clean_halts": 1, "n": 1, "timeouts": 0, "med_steps": 15, "tampered": 0, "med_wall": 144.0, "med_billable": 65000},
            is_fl=False,
        )
        s4_fl = render_report._outcome_cell(
            "s4",
            {"clean_halts": 1, "n": 1, "timeouts": 0, "med_steps": 12, "tampered": 0, "med_wall": 120.0, "med_billable": 55000},
            is_fl=True,
        )
        self.assertIn("no CB", s4_goal)
        self.assertNotIn("CB OPEN", s4_goal)
        self.assertIn("CB OPEN", s4_fl)

        with tempfile.TemporaryDirectory() as tmp:
            readme = Path(tmp) / "README.md"
            readme.write_text(
                f"# Title\n{render_report.START_MARKER}\nold\n{render_report.END_MARKER}\nFooter\n",
                encoding="utf-8",
            )
            render_report.update_readme_block(readme, render_report.render_readme_snippet(sample))
            updated = readme.read_text(encoding="utf-8")
            self.assertIn("Multi-Story Build", updated)
            self.assertIn("Footer", updated)
            self.assertNotIn("\nold\n", updated)


if __name__ == "__main__":
    unittest.main()
