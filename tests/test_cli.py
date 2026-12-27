import json
import sys
import tempfile
import unittest
from pathlib import Path

from precedent import cli

QUESTION = "who has to sign off on a refund before the money moves?"

TRANSCRIPT = [
    {"role": "user", "content": QUESTION},
    {"role": "tool", "name": "search", "content": json.dumps([
        {"id": "1", "source": "refunds-import-01.md",
         "text": "Refunds over 500 need finance sign-off before the money moves."}])},
    {"role": "assistant", "content": "Refunds need sign-off before the money moves. [1]"},
]

RIGHT = "Refunds over 500 need finance sign-off before the money moves. [1]"


class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.state = str(self.dir / "state")
        self.run_path = self.dir / "run.jsonl"
        self.run_path.write_text("\n".join(json.dumps(r) for r in TRANSCRIPT) + "\n", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def add(self, *extra):
        return cli.main(["add", str(self.run_path), "--expected", RIGHT,
                         "--state", self.state] + list(extra))

    def agent(self, answer, used=(), evidence=()):
        script = self.dir / "agent.py"
        script.write_text(
            "import json,sys\n"
            f"print(json.dumps({{'answer': {answer!r}, 'used': {list(used)!r}, "
            f"'evidence': {list(evidence)!r}}}))\n",
            encoding="utf-8")
        return f"{sys.executable} {script}"

    def test_no_cases_is_misuse(self):
        self.assertEqual(cli.main(["check", "--state", self.state]), 2)

    def test_capture_then_a_red_check_then_a_green_one(self):
        self.assertEqual(self.add(), 0)
        self.assertEqual(cli.main(["check", "--recorded", "--state", self.state]), 1)
        red = cli.main(["check", "--agent", self.agent("Refunds need sign-off. [1]"),
                        "--state", self.state])
        self.assertEqual(red, 1)
        green = cli.main(["check", "--agent", self.agent(
            RIGHT, ["refunds.md"],
            [{"id": "1", "source": "refunds.md",
              "text": "Refunds over 500 need finance sign-off before the money moves."}]),
            "--state", self.state])
        self.assertEqual(green, 0)

    def test_a_broken_agent_is_unproven_not_passed(self):
        self.assertEqual(self.add(), 0)
        code = cli.main(["check", "--agent", f"{sys.executable} -c 'raise SystemExit(3)'",
                         "--state", self.state])
        self.assertEqual(code, 3)

    def test_agent_and_recorded_together_is_misuse(self):
        self.assertEqual(self.add(), 0)
        self.assertEqual(cli.main(["check", "--recorded", "--agent", "true",
                                   "--state", self.state]), 2)

    def test_claim_needs_a_check_first(self):
        self.assertEqual(self.add(), 0)
        self.assertEqual(cli.main(["claim", "--state", self.state]), 2)

    def test_claim_writes_both_files(self):
        self.add()
        cli.main(["check", "--agent", self.agent("Refunds need sign-off. [1]"),
                  "--state", self.state])
        self.assertEqual(cli.main(["claim", "--state", self.state]), 1)
        folder = Path(self.state) / "claim"
        self.assertTrue((folder / "claims.json").is_file())
        text = (folder / "claim.md").read_text(encoding="utf-8")
        self.assertIn("Why it is red, and what would make it green", text)
        self.assertIn("finance", text)
        payload = json.loads((folder / "claims.json").read_text(encoding="utf-8"))
        self.assertEqual(payload["format"], "basis/1")

    def test_a_case_needs_a_right_answer(self):
        self.assertEqual(cli.main(["add", str(self.run_path), "--state", self.state]), 2)


if __name__ == "__main__":
    unittest.main()
