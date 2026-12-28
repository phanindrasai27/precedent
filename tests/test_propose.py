"""A stranger with a graded run and no known failure must get a case they can capture.

That is the test this module was built to pass, and it is the one the tool failed before it
existed: `scan` starts from a person's correction, so someone who has a graded run and no
correction has nowhere to begin. The second half of the same test is that a run with no
failures says so, because a tool that answers "no proposals" to a good run looks broken, and
`scan` already made that mistake with its own state directory.
"""
import contextlib
import io
import json
import shlex
import tempfile
import unittest
from pathlib import Path

from precedent import cli, propose

QUESTION = "Who is my manager at work?"
WRONG = "Your manager is Delphine Achebe, who runs the studio."
RIGHT = "Rosalind Achterberg (CEO)"

TRANSCRIPT = [
    {"role": "user", "content": QUESTION},
    {"role": "tool", "name": "search", "content": json.dumps([
        {"id": "1", "source": "memory/work/entities.md",
         "text": "Rosalind Achterberg is the CEO and my manager."}])},
    {"role": "assistant", "content": WRONG},
]


def run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(argv)
    return code, out.getvalue(), err.getvalue()


def capture_line(text):
    for line in text.splitlines():
        if line.strip().startswith("capture"):
            return line.split("capture", 1)[1].strip()
    return ""


class ProposeTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.state = str(self.dir / "state")
        self.trace = self.dir / "run.jsonl"
        self.trace.write_text("\n".join(json.dumps(r) for r in TRANSCRIPT) + "\n",
                              encoding="utf-8")
        self.graded = self.dir / "results.jsonl"

    def tearDown(self):
        self.tmp.cleanup()

    def write_run(self, rows):
        self.graded.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        return str(self.graded)

    def test_a_stranger_with_a_graded_run_gets_a_case_they_can_capture(self):
        # The run grades one item wrong and points at the trace that produced it. Nobody has
        # said which turn failed; the run has.
        path = self.write_run([{
            "id": 1, "question": QUESTION, "answer": WRONG, "correct": False,
            "expected": RIGHT, "transcript": str(self.trace),
        }])
        code, out, _ = run_cli(["propose", path])
        self.assertEqual(code, 0)
        self.assertIn("1 not met", out)

        command = capture_line(out)
        self.assertTrue(command.startswith("precedent add"), command)
        self.assertIn("--must-contain=Rosalind", command)

        argv = shlex.split(command)[1:] + ["--state", self.state]
        self.assertEqual(cli.main(argv), 0, "the printed command did not run")

        cases = sorted(Path(self.state, "cases").glob("*.json"))
        self.assertEqual(len(cases), 1)
        # And the case it captured has teeth: the recorded answer is the wrong one.
        self.assertEqual(cli.main(["check", "--recorded", "--state", self.state]), 1)

    def test_a_run_graded_met_and_not_met_is_read(self):
        # The words an eval harness writes when it grades against a criterion. A results file
        # saying "not_met" on the failing row was read as carrying no verdict, and the tool
        # refused a perfectly graded run; that is a vocabulary mismatch between two tools in the
        # same family, and it stops a stranger at the second step of the chain.
        path = self.write_run([
            {"id": "1", "question": QUESTION, "answer": WRONG, "verdict": "not_met", "gold": RIGHT},
            {"id": "2", "question": "Where is the office?", "answer": "On Mill Street.",
             "verdict": "met", "gold": "On Mill Street."},
        ])
        code, out, _ = run_cli(["propose", path])
        self.assertEqual(code, 0, out)
        self.assertIn("2 graded, 1 not met", out)
        self.assertIn("graded     not met", out)
        self.assertIn(QUESTION, out)

    def test_the_other_spellings_of_not_met_are_the_same_word(self):
        for word in ("not met", "not-met", "NOT_MET", "unmet"):
            with self.subTest(word=word):
                path = self.write_run([
                    {"id": "1", "question": QUESTION, "answer": WRONG, "verdict": word,
                     "gold": RIGHT}])
                code, out, _ = run_cli(["propose", path])
                self.assertEqual(code, 0, out)
                self.assertIn("1 not met", out)
                self.assertIn("graded     not met", out)

    def test_a_run_with_no_failures_says_it_has_none(self):
        path = self.write_run([
            {"id": 1, "question": QUESTION, "answer": RIGHT, "correct": True},
            {"id": 2, "question": "who else?", "answer": "Delphine", "correct": True},
        ])
        code, out, _ = run_cli(["propose", path])
        self.assertEqual(code, 0)
        self.assertIn("no failures to propose from", out)
        self.assertIn("not an empty result", out)
        self.assertFalse(Path(self.state).exists(), "propose wrote a state directory")

    def test_a_run_without_verdicts_is_not_a_run_without_failures(self):
        # The mistake `scan` made: nothing readable must not print the same line as nothing
        # wrong.
        path = self.write_run([{"question": QUESTION, "answer": WRONG}])
        code, out, _ = run_cli(["propose", path])
        self.assertEqual(code, 3)
        self.assertIn("no row carries a verdict", out)
        self.assertNotIn("no failures to propose from", out)

    def test_a_partial_score_is_not_read_as_a_pass_or_a_fail(self):
        # 0.6 on a scale nobody stated. Calling it a pass would hide a failure; calling it a
        # failure would put a case in front of someone their harness never called wrong.
        path = self.write_run([{"question": QUESTION, "answer": WRONG, "score": 0.6}])
        code, out, _ = run_cli(["propose", path])
        self.assertEqual(code, 3)
        self.assertIn("no row carries a verdict", out)

    def test_a_failure_with_no_gold_is_proposed_and_says_what_it_needs(self):
        path = self.write_run([{"question": QUESTION, "answer": WRONG, "correct": False}])
        code, out, _ = run_cli(["propose", path])
        self.assertEqual(code, 0)
        self.assertIn("expected   not in this run", out)
        self.assertIn("--must-contain", out)
        command = capture_line(out)
        self.assertNotIn("--expected", command)

    def test_the_question_and_the_gold_can_come_from_a_second_file(self):
        # The shape of the run that started this: results with answers and verdicts, questions
        # with the text that was asked and the answer that was right.
        path = self.write_run([{"id": 7, "answer": WRONG, "correct": False}])
        questions = self.dir / "questions.json"
        questions.write_text(json.dumps([{"id": 7, "q": QUESTION, "answer": RIGHT}]),
                             encoding="utf-8")
        code, out, _ = run_cli(["propose", path, "--questions", str(questions)])
        self.assertEqual(code, 0)
        self.assertIn(QUESTION, out)
        self.assertIn("expected   " + RIGHT, out)
        self.assertIn("--must-contain=Achterberg", capture_line(out))

    def test_a_json_array_and_a_wrapped_list_read_the_same(self):
        rows = [{"question": QUESTION, "answer": WRONG, "correct": False, "expected": RIGHT}]
        plain = self.dir / "array.json"
        plain.write_text(json.dumps(rows), encoding="utf-8")
        wrapped = self.dir / "wrapped.json"
        wrapped.write_text(json.dumps({"results": rows}), encoding="utf-8")
        a = propose.propose(str(plain))
        b = propose.propose(str(wrapped))
        self.assertEqual(a["not_met"], 1)
        self.assertEqual(b["not_met"], 1)
        self.assertEqual(a["proposals"][0].facts, b["proposals"][0].facts)

    def test_a_column_the_reader_does_not_know_is_named_by_a_flag_not_guessed(self):
        """`exact` is a verdict because the person says so, not because it looks like one."""
        path = self.write_run([
            {"id": 1, "exact": False, "gold_phrase": RIGHT, "q_text": QUESTION,
             "a_text": WRONG, "path": str(self.trace), "reasoning": "wrong person"},
            {"id": 2, "exact": True, "gold_phrase": RIGHT, "q_text": "q2",
             "a_text": RIGHT, "path": str(self.trace)},
        ])
        # without the flags: no verdict it can read, and it says so rather than guessing
        code, out, _ = run_cli(["propose", path])
        self.assertEqual(code, 3)
        self.assertIn("no row carries a verdict", out)

        code, out, _ = run_cli(["propose", path, "--verdict-field", "exact",
                                "--gold-field", "gold_phrase", "--question-field", "q_text",
                                "--answer-field", "a_text", "--trace-field", "path"])
        self.assertEqual(code, 0)
        self.assertIn("1 not met", out)
        self.assertIn(QUESTION, out)
        self.assertIn("expected   " + RIGHT, out)
        command = capture_line(out)
        self.assertIn(str(self.trace), command)
        self.assertIn("--must-contain=Rosalind", command)

    def test_a_named_column_that_is_not_there_is_misuse(self):
        path = self.write_run([{"question": QUESTION, "answer": WRONG, "correct": False}])
        code, _, err = run_cli(["propose", path, "--verdict-field", "exact"])
        self.assertEqual(code, 2)
        self.assertIn("no row has a column named 'exact'", err)
        self.assertIn("answer", err)          # it lists the columns the run does have

    def test_a_missing_file_is_misuse(self):
        code, _, err = run_cli(["propose", str(self.dir / "nope.jsonl")])
        self.assertEqual(code, 2)
        self.assertIn("no such file", err)

    def test_capture_command_keeps_untrusted_fields_as_shell_data(self):
        marker = Path("/tmp/propose-pwned")
        self.assertFalse(marker.exists(), "the fixed test marker already exists")
        rows = [
            {"question": QUESTION, "answer": WRONG, "correct": False,
             "expected": "; touch /tmp/propose-pwned",
             "transcript": "$(touch /tmp/propose-pwned)",
             "reason": "`touch /tmp/propose-pwned`"},
            {"question": QUESTION, "answer": WRONG, "correct": False,
             "expected": ";id", "transcript": "$(id)", "reason": "`id`"},
        ]
        path = self.write_run(rows)
        code, out, _ = run_cli(["propose", path, "--json"])
        self.assertEqual(code, 0)
        commands = [p["capture"] for p in json.loads(out)["proposals"]]
        parsed = [shlex.split(command) for command in commands]

        self.assertIn("$(touch /tmp/propose-pwned)", parsed[0])
        self.assertIn("--expected=; touch /tmp/propose-pwned", parsed[0])
        self.assertIn("--why=`touch /tmp/propose-pwned`", parsed[0])
        self.assertIn("'$(touch /tmp/propose-pwned)'", commands[0])
        self.assertIn("'--expected=; touch /tmp/propose-pwned'", commands[0])
        self.assertIn("'--why=`touch /tmp/propose-pwned`'", commands[0])

        self.assertIn("$(id)", parsed[1])
        self.assertIn("--expected=;id", parsed[1])
        self.assertIn("--why=`id`", parsed[1])
        self.assertIn("'$(id)'", commands[1])
        self.assertIn("'--expected=;id'", commands[1])
        self.assertIn("'--why=`id`'", commands[1])
        self.assertFalse(marker.exists(), "propose must not execute text from its input")

    def test_capture_command_handles_leading_dash_and_newline(self):
        path = self.write_run([{
            "question": QUESTION, "answer": WRONG, "correct": False,
            "expected": "--unexpected", "transcript": "-trace\n--flag",
            "reason": "-why\nnext",
        }])
        code, out, _ = run_cli(["propose", path, "--json"])
        self.assertEqual(code, 0)
        command = json.loads(out)["proposals"][0]["capture"]
        args = shlex.split(command)
        self.assertIn("--expected=--unexpected", args)
        self.assertIn("--why=-why next", args)
        self.assertEqual(args[-1], "./-trace\n--flag")

        # An attached option value beginning with '-' must survive argparse as a value.
        path = self.write_run([{
            "question": QUESTION, "answer": WRONG, "correct": False,
            "expected": "--untrusted Rosalind", "transcript": str(self.trace),
        }])
        code, out, _ = run_cli(["propose", path, "--json"])
        self.assertEqual(code, 0)
        command = json.loads(out)["proposals"][0]["capture"]
        argv = shlex.split(command)[1:] + ["--state", self.state]
        self.assertEqual(cli.main(argv), 0)

    def test_propose_writes_nothing(self):
        path = self.write_run([{"question": QUESTION, "answer": WRONG, "correct": False,
                                "expected": RIGHT}])
        before = sorted(p.name for p in self.dir.iterdir())
        propose.propose(path)
        self.assertEqual(before, sorted(p.name for p in self.dir.iterdir()))


if __name__ == "__main__":
    unittest.main()
