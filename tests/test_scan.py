import json
import tempfile
import unittest
from pathlib import Path

from precedent import scan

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

    def test_a_correction_that_supplies_a_fact_is_high_confidence(self):
        path = write(self.dir, "s.jsonl", session("no, over 500 it is finance sign-off"))
        self.assertEqual(scan.scan(path)["proposals"][0].confidence, "high")

    def test_a_bare_no_with_no_fact_is_medium(self):
        path = write(self.dir, "s.jsonl", session("no, try that again properly"))
        self.assertEqual(scan.scan(path)["proposals"][0].confidence, "medium")

    def test_it_says_what_the_correction_adds(self):
        path = write(self.dir, "s.jsonl", session("no, over 500 it is finance sign-off"))
        added = scan.scan(path)["proposals"][0].added
        self.assertIn("finance", added)
        self.assertIn("500", added)

    def test_the_capture_command_names_the_turn_and_the_facts(self):
        path = write(self.dir, "s.jsonl", session("no, over 500 it is finance sign-off"))
        command = scan.scan(path)["proposals"][0].command()
        self.assertIn("--turn 1", command)
        self.assertIn("--must-contain 500", command)
        self.assertIn(RIGHT, command)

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
