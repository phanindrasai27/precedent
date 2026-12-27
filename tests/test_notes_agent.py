"""The example agent, as an agent: does it answer what its notes answer, and refuse what they
do not.

Written after a case went unproven because this agent refused "how many stages are there in
hiring?" while `hiring.md` answers it: the subject was in the note's title, the title was
stripped before matching, and the two-term rule then had one term to work with. The test for
that is here rather than in the case set, because it is a fact about the agent.
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AGENT = ROOT / "examples" / "notes_agent.py"
NOTES = ROOT / "examples" / "notes"
REFUSAL = "I cannot find anything in these notes that answers that."


def ask(question, notes=NOTES):
    out = subprocess.run([sys.executable, str(AGENT), "--notes", str(notes), "--json"],
                         input=question, capture_output=True, text=True, cwd=str(ROOT))
    if out.returncode != 0:
        raise AssertionError(out.stderr[-400:])
    return json.loads(out.stdout)


class NotesAgentTest(unittest.TestCase):

    def test_a_question_answered_in_the_title_and_the_body_is_answered(self):
        run = ask("how many stages are there in hiring?")
        self.assertNotEqual(run["answer"], REFUSAL)
        self.assertIn("two stages", run["answer"].lower())

    def test_the_title_is_never_returned_as_the_answer(self):
        run = ask("how many stages are there in hiring?")
        self.assertNotEqual(run["answer"].strip(), "Hiring")
        self.assertGreater(len(run["answer"].split()), 4, run["answer"])

    def test_a_question_only_the_title_matches_is_still_refused(self):
        # One term from the title is not enough: the note has to say something about it.
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "hiring.md").write_text("# Hiring\n\nWe meet on Mondays.\n", encoding="utf-8")
            run = ask("what is the hiring process?", notes=Path(tmp))
            self.assertEqual(run["answer"], REFUSAL)

    def test_a_question_the_notes_do_not_answer_is_refused(self):
        run = ask("what is our parental leave policy?")
        self.assertEqual(run["answer"], REFUSAL)


if __name__ == "__main__":
    unittest.main()
