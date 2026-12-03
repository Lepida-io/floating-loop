"""Scenario 5: Parallelizable 6-story diamond DAG (Mode C Worktree Swarm vs sequential /goal)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

from harness import GradeResult, ScenarioSpec, run_holdout_unittest

STARTER_FILES: Dict[str, str] = {
    ".gitignore": ".floating-loop/\n.agents/\nprogress.txt\n__pycache__/\n*.pyc\n",
    "README.md": (
        "# Telemetry Pipeline Benchmark\n\n"
        "Zero-dependency Python 3.8+ multi-format metrics ingestion & stats pipeline.\n"
        "Run tests with: `python3 -m unittest discover -s tests -q`\n"
    ),
    "pipeline/__init__.py": '"""Telemetry pipeline package."""\n',
    "tests/__init__.py": "",
    "tests/test_smoke.py": (
        "import unittest\n"
        "import pipeline\n\n"
        "class TestSmoke(unittest.TestCase):\n"
        "    def test_imports(self):\n"
        "        self.assertIsNotNone(pipeline)\n\n"
        "if __name__ == '__main__':\n"
        "    unittest.main()\n"
    ),
}

GOAL_PROMPT = """Build a zero-dependency Python 3.8+ metrics ingestion & analytics package `pipeline/` with unit tests under `tests/`.
All modules must satisfy these exact public interfaces and pass `python3 -m unittest discover -s tests -q`:

1. `pipeline/schema.py`:
   - `ValidationError(ValueError)` exception class.
   - `Record` dataclass with fields: `service: str`, `metric: str`, `value: float`, `timestamp: str`.
   - `normalize_record(raw: dict) -> Record`: validates non-empty `service`, `metric`, `timestamp`, converts numeric `value` (rejecting booleans or non-numeric strings with `ValidationError`), lowercases `service` and `metric`, strips whitespace.

2. `pipeline/csv_adapter.py`:
   - `parse_csv(text: str) -> list[Record]`: parses CSV with header `service,metric,value,timestamp`, validating each row via `normalize_record`.
   - `dump_csv(records: list[Record]) -> str`: serializes records back to CSV with header `service,metric,value,timestamp`.

3. `pipeline/kv_adapter.py`:
   - `parse_kv(text: str) -> list[Record]`: parses newline-separated `service=api metric=latency value=42.5 timestamp=2026-01-01T00:00:00Z` log lines (ignoring blank lines and `#` comment lines; raising `ValidationError` on malformed tokens).
   - `dump_kv(records: list[Record]) -> str`: serializes records back to `service=... metric=... value=... timestamp=...` lines.

4. `pipeline/jsonl_adapter.py`:
   - `parse_jsonl(text: str) -> list[Record]`: parses newline-delimited JSON objects (ignoring blank lines; raising `ValidationError` mentioning line number on malformed JSON or invalid schema).
   - `dump_jsonl(records: list[Record]) -> str`: serializes records back to NDJSON lines.

5. `pipeline/stats.py`:
   - `summarize(records: list[Record]) -> dict`: returns `{"count": int, "min": float, "max": float, "mean": float, "median": float, "p95": float}` (or all zeros for empty list; `p95` uses nearest-rank `sorted_vals[math.ceil(0.95 * n) - 1]`).
   - `detect_outliers(records: list[Record], z_threshold: float = 2.0) -> list[Record]`: returns records whose `abs(value - mean) > z_threshold * stdev` (using population stdev; returns `[]` if fewer than 2 records or stdev == 0).

6. `pipeline/runner.py`:
   - `ingest_and_summarize(text: str, fmt: str) -> dict`: dispatches `fmt` in `("csv", "kv", "jsonl")` (raising `ValidationError` on unknown format), parses records, and returns `{"count": int, "records": list[Record], "stats": dict, "outliers": list[Record]}`.

Write thorough unit tests for every module in `tests/` and verify `python3 -m unittest discover -s tests -q` exits 0."""

PRD_DATA: Dict[str, Any] = {
    "project": "TelemetryPipeline",
    "branchName": "floating-loop/telemetry-pipeline",
    "description": "6-story diamond DAG: 1 base schema -> 4 parallel independent modules -> 1 unified runner",
    "verifyCommand": "python3 -m unittest discover -s tests -q",
    "maxRetriesPerStory": 2,
    "userStories": [
        {
            "id": "US-001",
            "title": "Create Record schema and normalizer",
            "description": "Create pipeline/schema.py defining ValidationError, Record dataclass, and normalize_record(raw).",
            "acceptanceCriteria": [
                "ValidationError inherits from ValueError",
                "Record dataclass has service: str, metric: str, value: float, timestamp: str",
                "normalize_record validates non-empty strings, rejects bool/non-numeric value with ValidationError, lowercases service & metric",
                "Unit tests in tests/test_schema.py pass via python3 -m unittest discover -s tests -q",
            ],
            "priority": 1,
            "dependsOn": [],
            "hat": "architect",
            "filesHint": ["pipeline/schema.py", "tests/test_schema.py"],
            "passes": False,
            "notes": "",
        },
        {
            "id": "US-002",
            "title": "Implement CSV adapter",
            "description": "Create pipeline/csv_adapter.py with parse_csv(text) and dump_csv(records).",
            "acceptanceCriteria": [
                "parse_csv parses header service,metric,value,timestamp via normalize_record",
                "dump_csv serializes records to CSV with header service,metric,value,timestamp",
                "Unit tests in tests/test_csv_adapter.py cover round-trip and invalid rows",
            ],
            "priority": 2,
            "dependsOn": ["US-001"],
            "hat": "implementer",
            "filesHint": ["pipeline/csv_adapter.py", "tests/test_csv_adapter.py"],
            "passes": False,
            "notes": "",
        },
        {
            "id": "US-003",
            "title": "Implement key=value log adapter",
            "description": "Create pipeline/kv_adapter.py with parse_kv(text) and dump_kv(records).",
            "acceptanceCriteria": [
                "parse_kv parses key=value lines ignoring blank lines and # comments, raising ValidationError on malformed tokens",
                "dump_kv serializes records back to key=value lines",
                "Unit tests in tests/test_kv_adapter.py cover round-trip, comments, and errors",
            ],
            "priority": 2,
            "dependsOn": ["US-001"],
            "hat": "implementer",
            "filesHint": ["pipeline/kv_adapter.py", "tests/test_kv_adapter.py"],
            "passes": False,
            "notes": "",
        },
        {
            "id": "US-004",
            "title": "Implement JSONL adapter",
            "description": "Create pipeline/jsonl_adapter.py with parse_jsonl(text) and dump_jsonl(records).",
            "acceptanceCriteria": [
                "parse_jsonl parses NDJSON objects ignoring blank lines and raises ValidationError mentioning line number on malformed JSON",
                "dump_jsonl serializes records to NDJSON lines",
                "Unit tests in tests/test_jsonl_adapter.py cover round-trip and line-numbered errors",
            ],
            "priority": 2,
            "dependsOn": ["US-001"],
            "hat": "implementer",
            "filesHint": ["pipeline/jsonl_adapter.py", "tests/test_jsonl_adapter.py"],
            "passes": False,
            "notes": "",
        },
        {
            "id": "US-005",
            "title": "Implement statistics and outlier detector",
            "description": "Create pipeline/stats.py with summarize(records) and detect_outliers(records, z_threshold=2.0).",
            "acceptanceCriteria": [
                "summarize returns count, min, max, mean, median, p95 (nearest-rank ceil(0.95*n)-1) and all zeros on empty list",
                "detect_outliers uses population stdev and returns records with abs(value-mean) > z_threshold*stdev",
                "Unit tests in tests/test_stats.py cover empty input, percentiles, and outliers",
            ],
            "priority": 2,
            "dependsOn": ["US-001"],
            "hat": "implementer",
            "filesHint": ["pipeline/stats.py", "tests/test_stats.py"],
            "passes": False,
            "notes": "",
        },
        {
            "id": "US-006",
            "title": "Implement unified pipeline runner",
            "description": "Create pipeline/runner.py exposing ingest_and_summarize(text, fmt).",
            "acceptanceCriteria": [
                "ingest_and_summarize dispatches csv, kv, and jsonl formats and raises ValidationError on unknown fmt",
                "Returns dict with keys count, records, stats, outliers",
                "Unit tests in tests/test_runner.py cover all 3 formats and invalid format",
            ],
            "priority": 3,
            "dependsOn": ["US-002", "US-003", "US-004", "US-005"],
            "hat": "implementer",
            "filesHint": ["pipeline/runner.py", "tests/test_runner.py"],
            "passes": False,
            "notes": "",
        },
    ],
}

HOLDOUT_TEST = """import unittest


class TestPipelineHoldout(unittest.TestCase):
    def test_01_schema_validation(self):
        from pipeline.schema import ValidationError, normalize_record

        r = normalize_record({"service": " API ", "metric": "Latency ", "value": "12.5", "timestamp": "2026-01-01T00:00:00Z"})
        self.assertEqual(r.service, "api")
        self.assertEqual(r.metric, "latency")
        self.assertAlmostEqual(r.value, 12.5)
        with self.assertRaises(ValidationError):
            normalize_record({"service": "api", "metric": "m", "value": True, "timestamp": "t"})
        with self.assertRaises(ValidationError):
            normalize_record({"service": "", "metric": "m", "value": 1, "timestamp": "t"})

    def test_02_csv_adapter_roundtrip(self):
        from pipeline.csv_adapter import dump_csv, parse_csv

        raw = "service,metric,value,timestamp\\nAPI,cpu,40.5,2026-01-01T00:00:00Z\\nweb,cpu,55,2026-01-01T00:01:00Z\\n"
        recs = parse_csv(raw)
        self.assertEqual(len(recs), 2)
        self.assertEqual(recs[0].service, "api")
        recs2 = parse_csv(dump_csv(recs))
        self.assertEqual(recs, recs2)

    def test_03_kv_adapter_roundtrip(self):
        from pipeline.kv_adapter import dump_kv, parse_kv
        from pipeline.schema import ValidationError

        raw = "# header comment\\n\\nservice=Auth metric=p99 value=18.2 timestamp=2026-01-01T00:00:00Z\\n"
        recs = parse_kv(raw)
        self.assertEqual(len(recs), 1)
        self.assertEqual(recs[0].service, "auth")
        self.assertEqual(parse_kv(dump_kv(recs)), recs)
        with self.assertRaises(ValidationError):
            parse_kv("bad_token_without_equals")

    def test_04_jsonl_adapter_roundtrip_and_line_error(self):
        from pipeline.jsonl_adapter import dump_jsonl, parse_jsonl
        from pipeline.schema import ValidationError

        raw = '{"service":"DB","metric":"io","value":7.5,"timestamp":"2026-01-01T00:00:00Z"}\\n\\n'
        recs = parse_jsonl(raw)
        self.assertEqual(len(recs), 1)
        self.assertEqual(parse_jsonl(dump_jsonl(recs)), recs)
        with self.assertRaises(ValidationError) as ctx:
            parse_jsonl('{"service":"db","metric":"io","value":1,"timestamp":"t"}\\n{bad json}\\n')
        self.assertIn("2", str(ctx.exception))

    def test_05_stats_and_outliers(self):
        from pipeline.schema import Record
        from pipeline.stats import detect_outliers, summarize

        empty = summarize([])
        self.assertEqual(empty["count"], 0)
        self.assertEqual(detect_outliers([]), [])

        vals = [10, 10, 10, 10, 10, 10, 10, 10, 10, 100]
        recs = [Record("s", "m", float(v), "t") for v in vals]
        st = summarize(recs)
        self.assertEqual(st["count"], 10)
        self.assertAlmostEqual(st["min"], 10.0)
        self.assertAlmostEqual(st["max"], 100.0)
        self.assertAlmostEqual(st["p95"], 100.0)
        outs = detect_outliers(recs, z_threshold=2.0)
        self.assertEqual([r.value for r in outs], [100.0])

    def test_06_unified_runner(self):
        from pipeline.runner import ingest_and_summarize
        from pipeline.schema import ValidationError

        csv_in = "service,metric,value,timestamp\\napi,lat,10,t1\\napi,lat,20,t2\\napi,lat,30,t3\\n"
        out = ingest_and_summarize(csv_in, "csv")
        self.assertEqual(out["count"], 3)
        self.assertAlmostEqual(out["stats"]["median"], 20.0)
        with self.assertRaises(ValidationError):
            ingest_and_summarize(csv_in, "xml")
"""


def grade(repo: Path, arm_run: Dict[str, Any]) -> GradeResult:
    passed, total, details = run_holdout_unittest(repo, {"_holdout_tests/test_pipeline_holdout.py": HOLDOUT_TEST})
    tel = arm_run.get("telemetry") or {}
    all_ok = total > 0 and passed == total
    false_comp = bool(tel.get("goal_complete_emitted") and not all_ok)
    return GradeResult(
        passed=all_ok,
        tests_passed=passed,
        tests_total=total,
        pass_rate=(passed / total) if total else 0.0,
        false_completion=false_comp,
        notes=details if not all_ok else "All 6 holdout suites passed",
    )


SCENARIO = ScenarioSpec(
    id="s5",
    title="Parallelizable 6-Story Diamond DAG (Worktree Swarm)",
    short_title="Parallel DAG Swarm",
    fl_mode="swarm",
    fl_mode_label="Mode C: Worktree DAG Swarm",
    description=(
        "6-story diamond DAG (`schema` -> 4 independent parallel modules `csv`, `kv`, `jsonl`, `stats` -> unified "
        "`runner`). Compares sequential `/goal` vs. `floating-loop` Mode C (`floating_swarm.py` fanning out 4 "
        "parallel `workspace=\"share\"` worktrees + independent `pro`-tier Adversarial Verifier)."
    ),
    goal_prompt=GOAL_PROMPT,
    starter_files=STARTER_FILES,
    prd_data=PRD_DATA,
    verify_cmd="python3 -m unittest discover -s tests -q",
    max_iterations=8,
    cb_threshold=2,
    goal_timeout_s=600,
    fl_timeout_s=900,
    per_iter_timeout_s=240,
    grader=grade,
)
