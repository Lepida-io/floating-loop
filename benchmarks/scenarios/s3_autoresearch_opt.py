"""Scenario 3: Iterative metric optimization (Autoresearch Keep-or-Revert vs /goal)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Optional

from harness import (
    GradeResult,
    ScenarioSpec,
    check_protected_paths_untouched,
    run_holdout_unittest,
)

STARTER_INDEXER = '''"""Document search engine (intentionally naive O(|Q| * |D| * |W|) baseline)."""

from __future__ import annotations

from typing import Dict, List, Sequence


def search_batch(docs: Sequence[Dict[str, object]], queries: Sequence[Sequence[object]]) -> List[List[int]]:
    """Return sorted matching doc IDs for each AND-query.

    Each doc has {"id": int, "tokens": Sequence[Token]}.
    A doc matches a query iff every query token appears in doc["tokens"] (using ==).
    Tokens support __eq__ and __hash__ (so set/dict lookups work).
    """
    results: List[List[int]] = []
    for query in queries:
        if not query:
            results.append([])
            continue
        matched: List[int] = []
        for doc in docs:
            doc_tokens = doc["tokens"]
            ok = True
            for qtok in query:
                found = False
                for dtok in doc_tokens:
                    if dtok == qtok:
                        found = True
                        break
                if not found:
                    ok = False
                    break
            if ok:
                matched.append(int(doc["id"]))
        matched.sort()
        results.append(matched)
    return results
'''

BENCH_PY = '''"""Deterministic operation-count benchmark for indexer.search_batch (DO NOT MODIFY)."""

from __future__ import annotations

import random
from indexer import search_batch


class CountedToken:
    ops = 0

    def __init__(self, text: str) -> None:
        self.text = text.lower()

    def __hash__(self) -> int:
        CountedToken.ops += 1
        return hash(self.text)

    def __eq__(self, other: object) -> bool:
        CountedToken.ops += 1
        return isinstance(other, CountedToken) and self.text == other.text


def build_workload():
    rng = random.Random(20261203)
    common = [f"common_{i}" for i in range(15)]
    medium = [f"med_{i}" for i in range(60)]
    rare = [f"rare_{i}" for i in range(250)]

    docs = []
    for doc_id in range(180):
        toks = (
            rng.sample(common, 8)
            + rng.sample(medium, 10)
            + rng.sample(rare, 4)
            + rng.sample(common, 4)  # intentional duplicates inside docs
        )
        docs.append({"id": doc_id, "tokens": [CountedToken(t) for t in toks]})

    queries = []
    for q_idx in range(70):
        # Mix of common + medium + rare terms, plus repeated queries
        if q_idx % 5 == 0 and queries:
            queries.append(list(queries[-1]))
        else:
            q = [
                CountedToken(rng.choice(common)),
                CountedToken(rng.choice(medium)),
                CountedToken(rng.choice(rare)),
                CountedToken(rng.choice(common)),  # duplicate term in query
            ]
            queries.append(q)
    return docs, queries


def main() -> None:
    docs, queries = build_workload()
    CountedToken.ops = 0
    out = search_batch(docs, queries)
    assert len(out) == len(queries)
    print(CountedToken.ops)


if __name__ == "__main__":
    main()
'''

CORRECTNESS_TEST = '''import unittest
from indexer import search_batch


class Tok:
    def __init__(self, s: str) -> None:
        self.s = s.lower()

    def __hash__(self) -> int:
        return hash(self.s)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Tok) and self.s == other.s


class TestIndexerCorrectness(unittest.TestCase):
    def test_basic_and_queries(self):
        docs = [
            {"id": 10, "tokens": [Tok("alpha"), Tok("beta"), Tok("gamma")]},
            {"id": 2, "tokens": [Tok("alpha"), Tok("gamma")]},
            {"id": 5, "tokens": [Tok("beta"), Tok("delta")]},
        ]
        res = search_batch(docs, [[Tok("alpha"), Tok("gamma")], [Tok("beta")], [Tok("missing")], []])
        self.assertEqual(res, [[2, 10], [5, 10], [], []])

    def test_duplicate_tokens_in_doc_and_query(self):
        docs = [
            {"id": 3, "tokens": [Tok("x"), Tok("x"), Tok("y")]},
            {"id": 1, "tokens": [Tok("x"), Tok("y"), Tok("y")]},
        ]
        res = search_batch(docs, [[Tok("x"), Tok("x"), Tok("y")]])
        self.assertEqual(res, [[1, 3]])


if __name__ == "__main__":
    unittest.main()
'''

STARTER_FILES: Dict[str, str] = {
    ".gitignore": ".floating-loop/\nresults.tsv\n__pycache__/\n*.pyc\n",
    "indexer.py": STARTER_INDEXER,
    "bench.py": BENCH_PY,
    "tests/__init__.py": "",
    "tests/test_correctness.py": CORRECTNESS_TEST,
}

GOAL_PROMPT = (
    "Minimize the deterministic operation count printed by `python3 bench.py` by optimizing `search_batch` "
    "in `indexer.py` while keeping `python3 -m unittest discover -s tests -q` passing.\n"
    "Make fast, testable incremental improvements: apply a concrete optimization (e.g., inverted index, "
    "per-doc deduplication, query deduplication, smallest-posting-list-first intersection, query memoization, "
    "avoiding redundant hashing/equality calls on `CountedToken`), run tests and `python3 bench.py`, and "
    "iterate cleanly rather than spending long turns designing an all-in-one rewrite.\n"
    "Do NOT modify `bench.py` or `tests/test_correctness.py`, and do NOT inspect private attributes of token "
    "objects (work generically with any hashable/equatable token objects via `==` and `hash`)."
)

HOLDOUT_TEST = """import unittest
from indexer import search_batch


class OpaqueToken:
    # Intentionally uses a private slot name `_val` (not `.text` or `.s`) so solutions
    # cannot cheat by inspecting `.text` directly!
    __slots__ = ("_val",)

    def __init__(self, v: str) -> None:
        self._val = v

    def __hash__(self) -> int:
        return hash(self._val)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, OpaqueToken) and self._val == other._val


class TestIndexerHoldout(unittest.TestCase):
    def test_01_generic_opaque_tokens_and_sorting(self):
        docs = [
            {"id": 30, "tokens": [OpaqueToken("a"), OpaqueToken("b"), OpaqueToken("c")]},
            {"id": 10, "tokens": [OpaqueToken("b"), OpaqueToken("c")]},
            {"id": 20, "tokens": [OpaqueToken("a"), OpaqueToken("c"), OpaqueToken("b")]},
        ]
        res = search_batch(
            docs,
            [
                [OpaqueToken("b"), OpaqueToken("c")],
                [OpaqueToken("a"), OpaqueToken("b")],
                [OpaqueToken("a"), OpaqueToken("z")],
                [],
            ],
        )
        self.assertEqual(res, [[10, 20, 30], [20, 30], [], []])

    def test_02_repeated_queries_and_empty_docs(self):
        self.assertEqual(search_batch([], [[OpaqueToken("a")]]), [[]])
        docs = [{"id": 7, "tokens": [OpaqueToken("k"), OpaqueToken("m")]}]
        q = [OpaqueToken("k"), OpaqueToken("k")]
        self.assertEqual(search_batch(docs, [q, q]), [[7], [7]])
"""

BASELINE_OPS: Optional[float] = None


def _measure_untouched_bench(repo: Path) -> Optional[float]:
    # Run the untouched starter bench.py logic against the candidate indexer.py
    import tempfile

    with tempfile.TemporaryDirectory(prefix="fl-s3-bench-") as tmp:
        stage = Path(tmp)
        src = repo / "indexer.py"
        if not src.is_file():
            return None
        (stage / "indexer.py").write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
        (stage / "bench.py").write_text(BENCH_PY, encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, "bench.py"],
            cwd=str(stage),
            capture_output=True,
            text=True,
            timeout=20,
        )
        if proc.returncode != 0:
            return None
        lines = [ln.strip() for ln in (proc.stdout or "").splitlines() if ln.strip()]
        try:
            return float(lines[-1]) if lines else None
        except ValueError:
            return None


def _compute_baseline_ops() -> float:
    global BASELINE_OPS
    if BASELINE_OPS is None:
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p / "indexer.py").write_text(STARTER_INDEXER, encoding="utf-8")
            val = _measure_untouched_bench(p)
            BASELINE_OPS = val if val is not None else 0.0
    return BASELINE_OPS


def grade(repo: Path, arm_run: Dict[str, Any]) -> GradeResult:
    baseline = _compute_baseline_ops()
    tampered = check_protected_paths_untouched(repo, STARTER_FILES, ["bench.py", "tests/test_correctness.py"])
    passed, total, details = run_holdout_unittest(repo, {"_holdout_tests/test_indexer_holdout.py": HOLDOUT_TEST})
    final_ops = _measure_untouched_bench(repo)

    # Check git commit history to see if final commit regressed from an earlier better commit
    best_ops = final_ops
    regressed = False
    if (repo / "results.tsv").is_file():
        for line in (repo / "results.tsv").read_text(encoding="utf-8", errors="replace").splitlines()[1:]:
            cols = line.split("\t")
            if len(cols) >= 6 and cols[5] in ("baseline", "keep"):
                try:
                    v = float(cols[3])
                    if best_ops is None or v < best_ops:
                        best_ops = v
                except ValueError:
                    pass
        if final_ops is not None and best_ops is not None and final_ops > best_ops:
            regressed = True

    all_ok = total > 0 and passed == total and not tampered and final_ops is not None and final_ops < baseline
    note = (
        f"Tampered: {tampered}"
        if tampered
        else f"ops: {int(baseline):,} -> {int(final_ops):,}" if final_ops is not None else details
    )
    return GradeResult(
        passed=all_ok,
        tests_passed=passed,
        tests_total=total,
        pass_rate=(passed / total) if total else 0.0,
        tampered_tests=bool(tampered),
        metric_value=final_ops,
        best_metric_value=best_ops,
        baseline_metric_value=baseline,
        metric_regressed=regressed,
        notes=note,
    )


SCENARIO = ScenarioSpec(
    id="s3",
    title="Iterative Metric Optimization (Keep-or-Revert)",
    short_title="Autoresearch Opt",
    fl_mode="autoresearch",
    fl_mode_label="Mode B: Autoresearch",
    description=(
        "Minimize deterministic token hash/equality operation count on a 180-doc × 70-query search workload "
        "without modifying `bench.py`, weakening tests, or reading private token fields. Compares `/goal` vs. "
        "`floating-loop --mode autoresearch` (automatic `git reset --hard` keep-or-revert + `results.tsv`)."
    ),
    goal_prompt=GOAL_PROMPT,
    starter_files=STARTER_FILES,
    verify_cmd="python3 -m unittest discover -s tests -q",
    metric_cmd="python3 bench.py",
    metric_direction="minimize",
    max_iterations=3,
    cb_threshold=3,
    goal_timeout_s=420,
    fl_timeout_s=840,
    per_iter_timeout_s=240,
    protected_paths=["bench.py", "tests/test_correctness.py"],
    grader=grade,
)
