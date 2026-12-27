"""A check that did not run must not read as a pass.

Two ways that happened before this file existed, both seen on a real trace: a case captured
with no fact anchor (so the only check left is word overlap), and an answer that cites by
filename (so the grounding check has no passage to compare against). In both, the case
printed `pass` and the claim printed `supported`.
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from precedent import checks
from precedent.case import Case


def make(klass="in-evidence", must_contain=("Rosalind",), observed=None):
    return Case(
        id="c1", created="2026-12-27T00:00:00+00:00", klass=klass, failure="missed-evidence",
        input="who is my manager?",
        evidence=[{"id": "1", "source": "memory/work/entities.md",
                   "text": "Rosalind Achterberg is the CEO and my manager."}],
        observed=observed if observed is not None else
        "Your manager is Rosalind Achterberg. (Source: `memory/work/entities.md`.)",
        expected={"answer": "Rosalind Achterberg (CEO)", "must_contain": list(must_contain),
                  "must_not_contain": [], "gold": "", "min_overlap": 0.5, "derived": False},
        source={"shape": "messages", "path": "run.jsonl", "sha256": "x", "line": 2},
    )


def by_name(result):
    return {c.name: c for c in result.checks}


class UncheckedTest(unittest.TestCase):

    def test_a_case_with_no_fact_anchor_is_unproven_not_pass(self):
        r = checks.check(make(must_contain=()), make().observed)
        self.assertEqual(r.verdict, "unproven")
        self.assertIn("case-facts", [c.name for c in r.blocked()])

    def test_a_filename_citation_is_named_and_not_grounded(self):
        r = checks.check(make(), make().observed)
        cited = by_name(r)["cited-numbers"]
        self.assertEqual(cited.verdict, "skip")
        self.assertTrue(cited.required)
        self.assertIn("cites by filename", cited.detail)
        self.assertIn("memory/work/entities.md", cited.detail)

    def test_the_case_is_unproven_when_the_grounding_check_cannot_run(self):
        r = checks.check(make(), make().observed)
        self.assertEqual(r.verdict, "unproven")
        self.assertIn("cited-numbers", [c.name for c in r.blocked()])

    def test_a_numbered_citation_still_passes_and_is_not_blocked(self):
        answer = "Your manager is Rosalind Achterberg. [1]"
        r = checks.check(make(), answer)
        self.assertEqual(by_name(r)["cited-numbers"].verdict, "pass")
        self.assertEqual(r.verdict, "pass")

    def test_an_out_of_evidence_case_is_not_blocked_by_having_no_citation(self):
        case = make(klass="out-of-evidence", must_contain=(),
                    observed="I cannot answer that from the passages.")
        r = checks.check(case, case.observed)
        self.assertNotIn("cited-numbers", [c.name for c in r.blocked()])
        self.assertNotIn("case-facts", [c.name for c in r.blocked()])

    def test_a_wrong_fact_still_fails_rather_than_going_unproven(self):
        case = make()
        r = checks.check(case, "Your manager is someone else entirely. (Source: `x.md`.)")
        self.assertEqual(r.verdict, "fail")


class AddRefusesTest(unittest.TestCase):
    """`add` will not capture a case that can only be checked by word overlap."""

    def run_add(self, *extra):
        tmp = Path(tempfile.mkdtemp())
        run = tmp / "run.jsonl"
        run.write_text("\n".join(json.dumps(m) for m in [
            {"role": "user", "content": "who is my manager?"},
            {"role": "tool", "name": "entities.md",
             "content": "Rosalind Achterberg is the CEO and my manager."},
            {"role": "assistant",
             "content": "Your manager is Rosalind Achterberg, the CEO. (Source: `entities.md`.)"},
        ]))
        return subprocess.run(
            [sys.executable, "-m", "precedent.cli", "add", str(run), "--turn", "1",
             "--expected", "Rosalind Achterberg (CEO)", "--state", str(tmp / "state"), *extra],
            capture_output=True, text=True)

    def test_add_without_an_anchor_refuses_and_writes_nothing(self):
        r = self.run_add()
        self.assertEqual(r.returncode, 2)
        self.assertIn("no fact anchor", r.stderr)
        self.assertIn("nothing written", r.stderr)

    def test_add_with_an_anchor_succeeds(self):
        self.assertEqual(self.run_add("--must-contain", "Rosalind").returncode, 0)

    def test_allow_unchecked_keeps_it_and_says_what_will_not_run(self):
        r = self.run_add("--allow-unchecked")
        self.assertEqual(r.returncode, 0)
        self.assertIn("the fact check will not run", r.stdout)


if __name__ == "__main__":
    unittest.main()
