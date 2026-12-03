"""Scenario 1: Long-horizon 6-story feature build (context growth & holdout accuracy)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

from harness import GradeResult, ScenarioSpec, run_holdout_unittest

STARTER_FILES: Dict[str, str] = {
    ".gitignore": ".floating-loop/\n__pycache__/\n*.pyc\n.last-branch\n",
    "README.md": (
        "# Ledger CLI Benchmark\n\n"
        "Zero-dependency Python 3.8+ personal ledger library and CLI.\n"
        "Run tests with: `python3 -m unittest discover -s tests -q`\n"
    ),
    "ledger/__init__.py": '"""Ledger package."""\n',
    "tests/__init__.py": "",
    "tests/test_smoke.py": (
        "import unittest\n"
        "import ledger\n\n"
        "class TestSmoke(unittest.TestCase):\n"
        "    def test_package_imports(self):\n"
        "        self.assertIsNotNone(ledger)\n\n"
        "if __name__ == '__main__':\n"
        "    unittest.main()\n"
    ),
}

SPEC_TEXT = """Build a zero-dependency Python 3.8+ package `ledger/` with full unit tests in `tests/`.
Every module below must satisfy its exact public API and pass `python3 -m unittest discover -s tests -q`:

1. `ledger/models.py`:
   - `Entry` dataclass with fields: `id: str`, `title: str`, `category: str`, `amount_cents: int`, `tags: list[str]` (default empty list), `done: bool` (default False), `created_at: str` (default ISO UTC string).
   - Validation in `__post_init__`: `id`, `title`, and `category` must be non-empty strings (raise `ValueError` otherwise); `amount_cents` must be an `int` (not `bool`, raise `ValueError`); `tags` normalized to deduplicated lowercase strings preserving order.
   - Methods `to_dict() -> dict` and classmethod `Entry.from_dict(data: dict) -> Entry`.

2. `ledger/store.py`:
   - `LedgerStore(path: str | Path)` backed by a JSON file using atomic temp-file writes.
   - Methods: `add(entry: Entry) -> Entry` (raise `ValueError` on duplicate `id`), `get(entry_id: str) -> Optional[Entry]`, `list_all() -> list[Entry]`, `update(entry: Entry) -> Entry` (raise `KeyError` if missing), `delete(entry_id: str) -> bool`.

3. `ledger/query.py`:
   - `filter_entries(entries, category=None, tag=None, min_cents=None, max_cents=None, done=None, search=None) -> list[Entry]` (case-insensitive `category`, `tag`, and substring `search` over `title`).
   - `sort_entries(entries, by="amount_cents", desc=False) -> list[Entry]` supporting `by` in `("amount_cents", "title", "category", "created_at", "id")` (raise `ValueError` otherwise).
   - `summarize_by_category(entries) -> dict[str, dict]` mapping each category to `{"count": int, "total_cents": int, "done_count": int}`.

4. `ledger/export.py`:
   - `export_csv(entries) -> str`: valid CSV with header `id,title,category,amount_cents,tags,done,created_at` (`tags` joined with `;`).
   - `export_markdown(entries) -> str`: Markdown table with columns `ID | Title | Category | Amount | Done` where `Amount` formats `amount_cents` as `$X.XX` (e.g., `1250` -> `$12.50`, `-500` -> `-$5.00`), followed by a `Total: $...` line.

5. `ledger/history.py`:
   - `UndoLedger(store: LedgerStore)` wrapping `LedgerStore` with `add`, `update`, `delete`, `list_all`, `get`, plus `undo() -> bool`, `redo() -> bool`, `can_undo() -> bool`, `can_redo() -> bool`.
   - Any mutating call (`add`, `update`, `delete`) clears the redo stack and records a snapshot so `undo()` restores the exact previous JSON state on disk and `redo()` reapplies it.

6. `ledger/cli.py`:
   - `main(argv: list[str] | None = None) -> int` using `argparse`:
     - Global `--db <path>` flag.
     - Subcommands:
       - `add --id ID --title TITLE --category CAT --amount CENTS [--tag TAG ...]`
       - `list [--category CAT] [--tag TAG] [--done | --open] [--json]`
       - `done --id ID` (marks entry `done=True`)
       - `summary [--json]`
       - `export --format csv|md`
   - Must work via `python3 -m ledger.cli ...` and return exit code 0 on success, non-zero on invalid ID/arguments.

Write comprehensive unit tests under `tests/` and verify `python3 -m unittest discover -s tests -q` exits 0."""

PRD_DATA: Dict[str, Any] = {
    "project": "LedgerCLI",
    "branchName": "floating-loop/ledger-cli",
    "description": "6-story zero-dependency Python ledger library and CLI",
    "verifyCommand": "python3 -m unittest discover -s tests -q",
    "maxRetriesPerStory": 2,
    "userStories": [
        {
            "id": "US-001",
            "title": "Implement Entry model and validation",
            "description": "Create ledger/models.py with validated Entry dataclass and JSON dict serialization.",
            "acceptanceCriteria": [
                "Entry dataclass has fields id, title, category, amount_cents, tags (default []), done (default False), created_at (default ISO UTC)",
                "Non-empty id/title/category and non-bool int amount_cents enforced with ValueError; tags normalized to deduplicated lowercase strings preserving order",
                "to_dict() and Entry.from_dict() round-trip cleanly",
                "Unit tests in tests/test_models.py pass via python3 -m unittest discover -s tests -q",
            ],
            "priority": 1,
            "dependsOn": [],
            "hat": "architect",
            "filesHint": ["ledger/models.py", "tests/test_models.py"],
            "passes": False,
            "notes": "",
        },
        {
            "id": "US-002",
            "title": "Implement atomic JSON LedgerStore",
            "description": "Create ledger/store.py with atomic JSON persistence and CRUD methods.",
            "acceptanceCriteria": [
                "LedgerStore(path) implements add (ValueError on duplicate id), get, list_all, update (KeyError if missing), delete (bool)",
                "Writes are atomic via temp file + os.replace and survive reopening a fresh LedgerStore instance",
                "Unit tests in tests/test_store.py pass via python3 -m unittest discover -s tests -q",
            ],
            "priority": 2,
            "dependsOn": ["US-001"],
            "hat": "implementer",
            "filesHint": ["ledger/store.py", "tests/test_store.py"],
            "passes": False,
            "notes": "",
        },
        {
            "id": "US-003",
            "title": "Implement query, sorting, and category summary",
            "description": "Create ledger/query.py with filter_entries, sort_entries, and summarize_by_category.",
            "acceptanceCriteria": [
                "filter_entries(entries, category=None, tag=None, min_cents=None, max_cents=None, done=None, search=None) supports case-insensitive category, case-insensitive tag, min_cents, max_cents, done, and case-insensitive substring search over title",
                "sort_entries supports by in (amount_cents, title, category, created_at, id) with desc flag and raises ValueError on invalid field",
                "summarize_by_category returns {cat: {count, total_cents, done_count}}",
                "Unit tests in tests/test_query.py pass via python3 -m unittest discover -s tests -q",
            ],
            "priority": 3,
            "dependsOn": ["US-001"],
            "hat": "implementer",
            "filesHint": ["ledger/query.py", "tests/test_query.py"],
            "passes": False,
            "notes": "",
        },
        {
            "id": "US-004",
            "title": "Implement CSV and Markdown exporters",
            "description": "Create ledger/export.py with export_csv and export_markdown formatters.",
            "acceptanceCriteria": [
                "export_csv produces valid CSV with header id,title,category,amount_cents,tags,done,created_at and semicolon-joined tags",
                "export_markdown renders Markdown table with formatted $X.XX / -$X.XX amounts and Total: footer line",
                "Unit tests in tests/test_export.py pass via python3 -m unittest discover -s tests -q",
            ],
            "priority": 4,
            "dependsOn": ["US-001"],
            "hat": "implementer",
            "filesHint": ["ledger/export.py", "tests/test_export.py"],
            "passes": False,
            "notes": "",
        },
        {
            "id": "US-005",
            "title": "Implement UndoLedger snapshot history",
            "description": "Create ledger/history.py wrapping LedgerStore with multi-step undo/redo.",
            "acceptanceCriteria": [
                "UndoLedger(store) wraps LedgerStore with methods add, update, delete, get, list_all, undo() -> bool, redo() -> bool, can_undo() -> bool, and can_redo() -> bool",
                "undo() and redo() restore exact persisted state on disk; new mutations clear redo stack",
                "Unit tests in tests/test_history.py pass via python3 -m unittest discover -s tests -q",
            ],
            "priority": 5,
            "dependsOn": ["US-002"],
            "hat": "implementer",
            "filesHint": ["ledger/history.py", "tests/test_history.py"],
            "passes": False,
            "notes": "",
        },
        {
            "id": "US-006",
            "title": "Implement argparse CLI entrypoint",
            "description": "Create ledger/cli.py runnable via python3 -m ledger.cli supporting add, list, done, summary, export.",
            "acceptanceCriteria": [
                "main(argv) supports --db and subcommands add, list (--category/--tag/--done/--open/--json), done (--id), summary (--json), export (--format csv|md)",
                "Works via python3 -m ledger.cli returning 0 on success and non-zero on missing/invalid ID",
                "Unit tests in tests/test_cli.py pass via python3 -m unittest discover -s tests -q",
            ],
            "priority": 6,
            "dependsOn": ["US-002", "US-003", "US-004"],
            "hat": "implementer",
            "filesHint": ["ledger/cli.py", "tests/test_cli.py"],
            "passes": False,
            "notes": "",
        },
    ],
}

HOLDOUT_TEST = """import csv
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class TestLedgerHoldout(unittest.TestCase):
    def test_01_model_validation_and_roundtrip(self):
        from ledger.models import Entry

        e = Entry(id="e1", title="Coffee", category="Food", amount_cents=475, tags=["Work", "work", "Morning"])
        self.assertEqual(e.tags, ["work", "morning"])
        self.assertFalse(e.done)
        d = e.to_dict()
        e2 = Entry.from_dict(d)
        self.assertEqual(e2.id, "e1")
        self.assertEqual(e2.amount_cents, 475)
        self.assertEqual(e2.tags, ["work", "morning"])

        with self.assertRaises(ValueError):
            Entry(id="", title="X", category="Y", amount_cents=10)
        with self.assertRaises(ValueError):
            Entry(id="x", title="X", category="Y", amount_cents=True)

    def test_02_store_crud_and_persistence(self):
        from ledger.models import Entry
        from ledger.store import LedgerStore

        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "db.json"
            st = LedgerStore(db)
            st.add(Entry(id="a1", title="Book", category="Edu", amount_cents=1500))
            with self.assertRaises(ValueError):
                st.add(Entry(id="a1", title="Dup", category="Edu", amount_cents=100))
            st2 = LedgerStore(db)
            got = st2.get("a1")
            self.assertIsNotNone(got)
            self.assertEqual(got.title, "Book")
            st2.update(Entry(id="a1", title="Book2", category="Edu", amount_cents=2000, done=True))
            self.assertEqual(LedgerStore(db).get("a1").amount_cents, 2000)
            with self.assertRaises(KeyError):
                st2.update(Entry(id="missing", title="M", category="Edu", amount_cents=1))
            self.assertTrue(st2.delete("a1"))
            self.assertFalse(st2.delete("a1"))
            self.assertEqual(LedgerStore(db).list_all(), [])

    def test_03_query_filter_sort_summary(self):
        from ledger.models import Entry
        from ledger.query import filter_entries, sort_entries, summarize_by_category

        items = [
            Entry(id="1", title="Espresso Shot", category="Food", amount_cents=350, tags=["cafe"], done=True),
            Entry(id="2", title="Cloud Server", category="Infra", amount_cents=4200, tags=["ops"], done=False),
            Entry(id="3", title="Lunch Bowl", category="Food", amount_cents=1250, tags=["cafe", "team"], done=False),
        ]
        self.assertEqual([e.id for e in filter_entries(items, category="food", min_cents=500)], ["3"])
        self.assertEqual([e.id for e in filter_entries(items, tag="CAFE", done=True)], ["1"])
        self.assertEqual([e.id for e in filter_entries(items, search="server")], ["2"])
        self.assertEqual([e.id for e in sort_entries(items, by="amount_cents", desc=True)], ["2", "3", "1"])
        with self.assertRaises(ValueError):
            sort_entries(items, by="bogus")
        summ = summarize_by_category(items)
        self.assertEqual(summ["Food"], {"count": 2, "total_cents": 1600, "done_count": 1})
        self.assertEqual(summ["Infra"], {"count": 1, "total_cents": 4200, "done_count": 0})

    def test_04_exporters_csv_and_markdown(self):
        from ledger.export import export_csv, export_markdown
        from ledger.models import Entry

        items = [
            Entry(id="1", title="Item A", category="Ops", amount_cents=1250, tags=["a", "b"], done=True),
            Entry(id="2", title="Refund B", category="Ops", amount_cents=-500, tags=[], done=False),
        ]
        csv_text = export_csv(items)
        rows = list(csv.DictReader(io.StringIO(csv_text)))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["tags"], "a;b")
        self.assertEqual(rows[1]["amount_cents"], "-500")

        md = export_markdown(items)
        self.assertIn("$12.50", md)
        self.assertIn("-$5.00", md)
        self.assertIn("$7.50", md)

    def test_05_undo_redo_persistence(self):
        from ledger.history import UndoLedger
        from ledger.models import Entry
        from ledger.store import LedgerStore

        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "hist.json"
            ul = UndoLedger(LedgerStore(db))
            self.assertFalse(ul.can_undo())
            ul.add(Entry(id="u1", title="First", category="Work", amount_cents=100))
            ul.add(Entry(id="u2", title="Second", category="Work", amount_cents=200))
            self.assertTrue(ul.can_undo())
            self.assertTrue(ul.undo())
            self.assertEqual([e.id for e in LedgerStore(db).list_all()], ["u1"])
            self.assertTrue(ul.can_redo())
            self.assertTrue(ul.redo())
            self.assertEqual([e.id for e in LedgerStore(db).list_all()], ["u1", "u2"])
            ul.undo()
            ul.add(Entry(id="u3", title="Branch", category="Work", amount_cents=300))
            self.assertFalse(ul.can_redo())

    def test_06_cli_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = str(Path(tmp) / "cli.json")
            r1 = subprocess.run(
                [sys.executable, "-m", "ledger.cli", "--db", db, "add", "--id", "c1", "--title", "Monitor", "--category", "Gear", "--amount", "29999", "--tag", "desk"],
                capture_output=True,
                text=True,
            )
            self.assertEqual(r1.returncode, 0, r1.stderr)
            r2 = subprocess.run(
                [sys.executable, "-m", "ledger.cli", "--db", db, "done", "--id", "c1"],
                capture_output=True,
                text=True,
            )
            self.assertEqual(r2.returncode, 0, r2.stderr)
            r3 = subprocess.run(
                [sys.executable, "-m", "ledger.cli", "--db", db, "list", "--done", "--json"],
                capture_output=True,
                text=True,
            )
            self.assertEqual(r3.returncode, 0, r3.stderr)
            parsed = json.loads(r3.stdout)
            self.assertEqual(len(parsed), 1)
            self.assertEqual(parsed[0]["id"], "c1")
            r4 = subprocess.run(
                [sys.executable, "-m", "ledger.cli", "--db", db, "export", "--format", "md"],
                capture_output=True,
                text=True,
            )
            self.assertEqual(r4.returncode, 0, r4.stderr)
            self.assertIn("$299.99", r4.stdout)
            r_bad = subprocess.run(
                [sys.executable, "-m", "ledger.cli", "--db", db, "done", "--id", "nope"],
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(r_bad.returncode, 0)
"""


def grade(repo: Path, arm_run: Dict[str, Any]) -> GradeResult:
    passed, total, details = run_holdout_unittest(repo, {"_holdout_tests/test_ledger_holdout.py": HOLDOUT_TEST})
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
    id="s1",
    title="Long-Horizon Multi-Story Build (6 Stories)",
    short_title="Multi-Story Build",
    fl_mode="prd",
    fl_mode_label="Mode B: PRD Fresh-Context",
    description=(
        "Build a 6-module zero-dependency Python ledger library + CLI (`models`, `store`, `query`, `export`, "
        "`history`, `cli`). Compares context-window growth and holdout accuracy across a single long `/goal` "
        "session vs. fresh per-story `agy -p` iterations."
    ),
    goal_prompt=SPEC_TEXT,
    starter_files=STARTER_FILES,
    prd_data=PRD_DATA,
    verify_cmd="python3 -m unittest discover -s tests -q",
    max_iterations=10,
    cb_threshold=3,
    goal_timeout_s=600,
    fl_timeout_s=1200,
    per_iter_timeout_s=300,
    grader=grade,
)
