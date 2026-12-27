import unittest

from research import e1
from precedent import text as T


class MeasureTest(unittest.TestCase):
    """E1 on the repository's own scan fixtures: it runs, and it reports every check."""

    def setUp(self):
        self.result = e1.measure("examples/scan")

    def test_it_finds_the_pairs_the_scan_fixtures_hold(self):
        self.assertGreaterEqual(self.result["pairs"], 1)
        self.assertEqual(self.result["pairs"], len(self.result["detail"]))

    def test_every_pair_carries_a_verdict_for_every_check(self):
        for pair in self.result["detail"]:
            self.assertEqual(sorted(pair["wrong"]), sorted(e1.CHECKS))
            self.assertEqual(sorted(pair["right"]), sorted(e1.CHECKS))

    def test_the_output_says_the_question_clears_the_floor_or_not(self):
        self.assertIn("question_clears_the_floor", self.result)
        self.assertLessEqual(self.result["question_clears_the_floor"], self.result["pairs"])


class DerivationTest(unittest.TestCase):
    def test_a_derived_anchor_is_absent_from_the_wrong_answer_by_construction(self):
        """The circularity E1 reports, pinned as a property: every anchor is taken from the
        right answer and chosen because the wrong answer lacks it."""
        right = "Refunds over 500 need finance sign-off before the money moves."
        wrong = "Refunds need sign-off before the money moves."
        anchors = T.anchors(right, wrong)
        self.assertIn("500", anchors)
        for anchor in anchors:
            self.assertNotIn(anchor.lower(), wrong.lower())


class TeethTest(unittest.TestCase):
    def test_an_anchor_the_answer_does_not_contain_is_reported_as_untestable(self):
        case, _ = e1.case_for(_proposal())
        reasons = e1.teeth(case, ["NotInThisAnswer"])
        self.assertEqual(len(reasons), 1)
        self.assertIn("not in the right answer", reasons[0][1])

    def test_a_real_anchor_goes_red_when_it_is_deleted(self):
        case, anchors = e1.case_for(_proposal())
        self.assertEqual(e1.teeth(case, anchors), [])


def _proposal():
    from precedent.scan import Proposal
    return Proposal(
        path="examples/scan/session-01.jsonl", turn=1,
        question="who has to sign off on a refund before the money moves?",
        answer="Refunds need sign-off before the money moves. [1]",
        correction="no, over 500 it is finance sign-off",
        marker="opens with a no",
        next_answer="Refunds over 500 need finance sign-off before the money moves. [1]",
        answer_line=4, correction_line=5,
    )


if __name__ == "__main__":
    unittest.main()
