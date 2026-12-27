import io
import json
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path

from precedent import case as case_mod, cli
from precedent.case import Case

ROOT = Path(__file__).resolve().parent.parent
AGENT = f"python3 {ROOT / 'examples' / 'notes_agent.py'} --notes {{notes}} --dedupe --json"


def make_case(gold="refunds.md", text="Refunds over 500 need finance sign-off before the money moves."):
    return Case(
        id="c1", created="", klass="in-evidence", failure="wrong-answer",
        input="who has to sign off on a refund before the money moves?",
        evidence=[{"id": "1", "source": gold, "text": text}],
        observed="Refunds need sign-off before the money moves.",
        expected={"answer": "Refunds over 500 need finance sign-off before the money moves. [1]",
                  "must_contain": ["500", "finance"], "must_not_contain": [], "gold": gold,
                  "min_overlap": 0.5, "derived": True},
        source={"shape": "messages", "path": "run.jsonl", "sha256": "x", "line": 1},
    )


class MovedTest(unittest.TestCase):
    def test_an_unchanged_passage_is_not_a_move(self):
        case = make_case()
        self.assertEqual(case_mod.moved(case, [{"id": "1", "source": "refunds.md",
                                                "text": case.evidence[0]["text"]}]), {})

    def test_a_changed_passage_is_a_move(self):
        note = case_mod.moved(make_case(), [{"id": "1", "source": "refunds.md", "text": "500 is now 700"}])
        self.assertEqual(note["source"], "refunds.md")
        self.assertIn("changed", note["reason"])

    def test_a_missing_passage_is_a_move(self):
        note = case_mod.moved(make_case(), [{"id": "1", "source": "other.md", "text": "x"}])
        self.assertIn("not in this run", note["reason"])

    def test_a_case_with_no_gold_has_nothing_to_compare(self):
        case = make_case()
        case.expected["gold"] = ""
        self.assertEqual(case_mod.moved(case, []), {})


class RecaptureTest(unittest.TestCase):
    def test_the_failure_stays_and_the_expectation_moves(self):
        case = make_case()
        fresh = case_mod.recapture(case, "Refunds over 700 need finance sign-off. [1]")
        self.assertEqual(fresh.observed, case.observed)
        self.assertIn("700", fresh.expected["answer"])
        self.assertEqual(len(fresh.history), 1)
        self.assertEqual(fresh.history[0]["expected"]["answer"], case.expected["answer"])

    def test_the_passages_are_refreshed_so_the_maintenance_list_can_clear(self):
        case = make_case()
        now = [{"id": "1", "source": "refunds.md", "text": "Refunds over 700 need finance sign-off."}]
        fresh = case_mod.recapture(case, "Refunds over 700 need finance sign-off. [1]", now)
        self.assertEqual(fresh.evidence, now)
        self.assertEqual(case_mod.moved(fresh, now), {})

    def test_an_empty_answer_is_refused(self):
        with self.assertRaises(ValueError):
            case_mod.recapture(make_case(), "   ")


class CommandTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.state = Path(self.dir) / "state"
        case_mod.save(make_case(), self.state)
        self.notes = Path(self.dir) / "notes"
        shutil.copytree(ROOT / "examples" / "imported", self.notes)
        (self.notes / "refunds.md").write_text(
            (self.notes / "refunds.md").read_text().replace("500", "700"))

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def run_cli(self, argv):
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            code = cli.main(argv)
        return code, out.getvalue()

    def test_check_reports_a_move_without_touching_the_exit_code(self):
        """A moved source is a maintenance signal, so it must not change the exit code.

        The case keeps one fact anchor, because a case without one cannot pass: the fact check is
        required, and a skip on a required check makes the case unproven. The anchorless case is
        the test below, and it says what that costs.
        """
        moved_case = make_case()
        moved_case.id = "c2"
        moved_case.expected["must_contain"] = ["sign-off"]
        moved_case.expected["answer"] = "Refunds need sign-off before the money moves. [1]"
        case_mod.save(moved_case, self.state)
        (self.state / "cases" / "c1.json").unlink()   # only this case, so a move cannot fail it
        code, out = self.run_cli(["check", "--state", str(self.state),
                                  "--agent", AGENT.format(notes=self.notes), "--json"])
        payload = json.loads(out)
        quiet = next(r for r in payload["results"] if r["case_id"] == "c2")
        self.assertEqual(quiet["verdict"], "pass")
        self.assertIn("refunds.md", [m["source"] for m in payload["moved"]])
        self.assertEqual(code, 0)

    def test_a_case_with_no_fact_anchor_is_unproven_and_reaches_the_exit_code(self):
        """The same run with the anchor taken out: unproven, not pass, and exit 3.

        This is the rule that found this test. A case whose only check would be word overlap
        cannot report green, and a move in the maintenance list does not change that.
        """
        quiet = make_case()
        quiet.id = "c2"
        quiet.expected["must_contain"] = []
        quiet.expected["answer"] = "Refunds need sign-off before the money moves. [1]"
        case_mod.save(quiet, self.state)
        (self.state / "cases" / "c1.json").unlink()
        code, out = self.run_cli(["check", "--state", str(self.state),
                                  "--agent", AGENT.format(notes=self.notes), "--json"])
        payload = json.loads(out)
        quiet = next(r for r in payload["results"] if r["case_id"] == "c2")
        self.assertEqual(quiet["verdict"], "unproven")
        self.assertIn("refunds.md", [m["source"] for m in payload["moved"]])
        self.assertEqual(code, 3)

    def test_recapture_writes_nothing_without_apply(self):
        case = make_case()
        case.expected["must_contain"] = []
        case_mod.save(case, self.state)
        before = (self.state / "cases" / "c1.json").read_text()
        code, out = self.run_cli(["recapture", "--state", str(self.state),
                                  "--agent", AGENT.format(notes=self.notes)])
        self.assertEqual(code, 0)
        self.assertIn("nothing written", out)
        self.assertEqual((self.state / "cases" / "c1.json").read_text(), before)

    def test_recapture_refuses_when_the_new_answer_drops_a_required_fact(self):
        case = make_case()
        case.expected["must_contain"] = ["500", "finance"]
        case_mod.save(case, self.state)
        (self.notes / "refunds.md").write_text(
            "Refunds need sign-off before the money moves.\n")
        before = (self.state / "cases" / "c1.json").read_text()
        code, out = self.run_cli(["recapture", "--state", str(self.state), "--apply",
                                  "--agent", AGENT.format(notes=self.notes)])
        self.assertIn("refused", out)
        self.assertIn("500", out)
        self.assertEqual(code, 1)
        self.assertEqual((self.state / "cases" / "c1.json").read_text(), before)

    def test_the_override_accepts_it_and_says_what_was_given_up(self):
        case = make_case()
        case.expected["must_contain"] = ["500", "finance"]
        case_mod.save(case, self.state)
        (self.notes / "refunds.md").write_text(
            "Refunds need sign-off before the money moves.\n")
        code, out = self.run_cli(["recapture", "--state", str(self.state), "--apply",
                                  "--accept-dropped-facts",
                                  "--agent", AGENT.format(notes=self.notes)])
        self.assertEqual(code, 0)
        self.assertIn("accepted with --accept-dropped-facts", out)
        saved = json.loads((self.state / "cases" / "c1.json").read_text())
        self.assertEqual(len(saved["history"]), 1)

    def test_recapture_apply_writes_the_new_expectation(self):
        case = make_case()
        case.expected["must_contain"] = []
        case_mod.save(case, self.state)
        code, out = self.run_cli(["recapture", "--state", str(self.state),
                                  "--agent", AGENT.format(notes=self.notes), "--apply"])
        saved = json.loads((self.state / "cases" / "c1.json").read_text())
        self.assertEqual(code, 0)
        self.assertEqual(len(saved["history"]), 1)
        self.assertNotEqual(saved["expected"]["answer"], "Refunds over 500 need finance sign-off before the money moves. [1]")
