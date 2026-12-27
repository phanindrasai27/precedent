import json
import shlex
import tempfile
import unittest
from pathlib import Path

from precedent import cli, scan

PASSAGES = json.dumps([{"id": "1", "source": "refunds-import-01.md",
                        "text": "Refunds need sign-off before the money moves."}])

RIGHT = "Refunds over 500 need finance sign-off before the money moves. [1]"


def write(folder: Path, name: str, rows) -> str:
    path = folder / name
    if isinstance(rows, str):
        path.write_text(rows, encoding="utf-8")
    else:
        path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return str(path)


def session(correction: str, next_answer: str = RIGHT) -> list:
    rows = [
        {"role": "user", "content": "who has to sign off on a refund before the money moves?"},
        {"role": "tool", "name": "search", "content": PASSAGES},
        {"role": "assistant", "content": "Refunds need sign-off before the money moves. [1]"},
        {"role": "user", "content": correction},
    ]
    if next_answer:
        rows.append({"role": "assistant", "content": next_answer})
    return rows


class ScanTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_a_correction_is_proposed_with_the_turn_of_the_question(self):
        path = write(self.dir, "s.jsonl", session("no, over 500 it is finance sign-off"))
        found = scan.scan(path)
        self.assertEqual(found["total"], 1)
        proposal = found["proposals"][0]
        # the failing exchange is turn 1; the correction is turn 2, and capturing turn 2
        # would freeze the answer that is already right
        self.assertEqual(proposal.turn, 1)
        self.assertEqual(proposal.answer, "Refunds need sign-off before the money moves. [1]")
        self.assertEqual(proposal.correction, "no, over 500 it is finance sign-off")

    def test_the_expected_answer_is_the_one_after_the_correction(self):
        path = write(self.dir, "s.jsonl", session("no, it is finance"))
        proposal = scan.scan(path)["proposals"][0]
        self.assertEqual(proposal.expected, RIGHT)
        self.assertIn("the answer after the correction", proposal.expected_source)

    def test_without_a_later_answer_the_correction_is_the_expectation(self):
        path = write(self.dir, "s.jsonl", session("no, it is finance", next_answer=""))
        proposal = scan.scan(path)["proposals"][0]
        self.assertEqual(proposal.expected, "no, it is finance")
        self.assertIn("fragment", proposal.expected_source)

    def test_there_is_no_confidence_field_to_mistake_for_a_signal(self):
        path = write(self.dir, "s.jsonl", session("no, over 500 it is finance sign-off"))
        proposal = scan.scan(path)["proposals"][0]
        self.assertFalse(hasattr(proposal, "confidence"))
        self.assertNotIn("confidence", proposal.as_dict())

    def test_a_question_put_to_the_agent_is_not_a_correction(self):
        path = write(self.dir, "s.jsonl", session("Actually can you book train tickets for me?"))
        found = scan.scan(path)
        self.assertEqual(found["total"], 0)
        self.assertEqual(found["filtered"]["asked_a_new_question"], 1)

    def test_a_short_reply_to_an_offer_is_a_decision_not_a_correction(self):
        rows = session("nah we are not interested in that")
        rows[2]["content"] = "The jazz fest is tonight. Want me to sort out how to get there?"
        path = write(self.dir, "s.jsonl", rows)
        found = scan.scan(path)
        self.assertEqual(found["total"], 0)
        self.assertEqual(found["filtered"]["declined_an_offer"], 1)

    def test_a_capital_at_the_start_of_a_sentence_is_not_a_fact(self):
        path = write(self.dir, "s.jsonl", session("Nah we are not interested in this"))
        self.assertEqual(scan._facts("Nah we are not interested in this"), [])
        self.assertEqual(scan._facts("the number is 500"), ["500"])
        self.assertEqual(scan._facts("ask Ballari about it"), ["Ballari"])

    def test_what_the_rules_dropped_is_counted_not_hidden(self):
        write(self.dir, "a.jsonl", session("Actually can you book train tickets for me?"))
        write(self.dir, "b.jsonl", session("no, over 500 it is finance sign-off"))
        found = scan.scan(str(self.dir))
        self.assertEqual(found["total"], 1)
        self.assertEqual(sum(found["filtered"].values()), 1)

    def test_it_says_what_the_correction_adds(self):
        path = write(self.dir, "s.jsonl", session("no, over 500 it is finance sign-off"))
        added = scan.scan(path)["proposals"][0].added
        self.assertIn("finance", added)
        self.assertIn("500", added)

    def test_the_capture_command_names_the_turn_and_the_facts(self):
        path = write(self.dir, "s.jsonl", session("no, over 500 it is finance sign-off"))
        command = scan.scan(path)["proposals"][0].command()
        self.assertIn("--turn=1", command)
        self.assertIn("--must-contain=500", command)
        self.assertIn(RIGHT, command)
        argv = shlex.split(command)[1:] + ["--state", str(self.dir / "state")]
        self.assertEqual(cli.main(argv), 0)

    def test_scan_capture_keeps_untrusted_values_as_shell_data(self):
        marker = Path("/tmp/propose-pwned")
        self.assertFalse(marker.exists(), "the fixed test marker already exists")
        proposal = scan.Proposal(
            path="trace.jsonl", turn=1, question="question", answer="answer",
            correction="; touch /tmp/propose-pwned", marker="`touch /tmp/propose-pwned`",
            facts=["$(id)", ";id"])
        command = proposal.command()
        args = shlex.split(command)
        self.assertIn("--expected=; touch /tmp/propose-pwned", args)
        self.assertIn("--why=`touch /tmp/propose-pwned`; the person corrected it at line 0", args)
        self.assertIn("--must-contain=$(id)", args)
        self.assertIn("--must-contain=;id", args)
        self.assertIn("'--expected=; touch /tmp/propose-pwned'", command)
        self.assertIn("'--must-contain=$(id)'", command)
        self.assertFalse(marker.exists(), "scan must not execute text from its input")

    def test_scan_capture_handles_leading_dash_and_newline(self):
        proposal = scan.Proposal(
            path="-trace\n--flag", turn=1, question="question", answer="answer",
            correction="--unexpected", marker="-why\nnext", facts=["-anchor"])
        command = proposal.command()
        args = shlex.split(command)
        self.assertIn("--expected=--unexpected", args)
        self.assertIn("--why=-why\nnext; the person corrected it at line 0", args)
        self.assertIn("--must-contain=-anchor", args)
        self.assertEqual(args[-1], "./-trace\n--flag")

    def test_a_transcript_with_no_correction_proposes_nothing(self):
        rows = session("thanks")
        rows[-1] = {"role": "user", "content": "thanks"}
        path = write(self.dir, "s.jsonl", rows)
        self.assertEqual(scan.scan(path)["total"], 0)

    def test_a_long_message_is_not_treated_as_a_correction(self):
        path = write(self.dir, "s.jsonl", session("no, " + "and another thing " * 40))
        self.assertEqual(scan.scan(path)["total"], 0)

    def test_a_file_it_cannot_read_is_reported_not_ignored(self):
        write(self.dir, "broken.jsonl", "not json\n")
        found = scan.scan(str(self.dir))
        self.assertEqual(found["total"], 0)
        self.assertEqual(len(found["skipped"]), 1)
        self.assertIn("not JSON", found["skipped"][0]["reason"])

    def test_scan_writes_nothing(self):
        write(self.dir, "s.jsonl", session("no, over 500 it is finance sign-off"))
        before = sorted(p.name for p in self.dir.iterdir())
        scan.scan(str(self.dir))
        self.assertEqual(before, sorted(p.name for p in self.dir.iterdir()))

    def test_it_reads_a_folder_of_transcripts(self):
        write(self.dir, "a.jsonl", session("no, over 500 it is finance sign-off"))
        write(self.dir, "b.jsonl", session("that is not right, it is the support lead"))
        self.assertEqual(scan.scan(str(self.dir))["total"], 2)


if __name__ == "__main__":
    unittest.main()
