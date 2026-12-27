import unittest
from research import e5


class RegressionTest(unittest.TestCase):
    """E5, run for real: the agent is fast and extractive, so this is cheap and deterministic."""

    @classmethod
    def setUpClass(cls):
        cls.result = e5.measure()

    def test_every_case_is_green_before_anything_is_changed(self):
        verdicts = [v["verdict"] for v in self.result["baseline"].values()]
        self.assertEqual(verdicts, ["pass"] * len(verdicts))

    def test_a_deleted_passage_is_caught_on_the_cases_that_depend_on_it(self):
        row = next(r for r in self.result["rows"] if r["kind"] == "passage-removed")
        self.assertEqual(row["caught"], row["affected"])
        self.assertGreater(row["affected"], 0)

    def test_an_inverted_rule_is_not_caught(self):
        """The finding, pinned: every string survives, so nothing fires."""
        row = next(r for r in self.result["rows"] if r["kind"] == "meaning-flipped")
        self.assertEqual(row["caught"], 0)
        self.assertGreater(row["answers_changed"], 0)

    def test_a_cosmetic_change_raises_no_false_alarm(self):
        row = next(r for r in self.result["rows"] if r["kind"] == "cosmetic")
        self.assertEqual(row["false_alarms"], 0)
