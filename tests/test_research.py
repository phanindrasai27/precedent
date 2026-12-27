import unittest

from research import e1, e2, e3, e4, e7, e8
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


_MEASURED: dict = {}


def measured(name: str, fn):
    """Run each experiment once for the whole suite: they run the agent on the shipped corpora."""
    if name not in _MEASURED:
        _MEASURED[name] = fn()
    return _MEASURED[name]


class EvidenceTest(unittest.TestCase):
    """E7: the retrieval check, on a gold written before the runs and a person's reading."""

    def setUp(self):
        self.m = measured("e7", e7.measure)

    def test_the_gold_is_not_taken_from_the_run(self):
        self.assertEqual(self.m["with_gold"], 12)
        self.assertEqual(self.m["wrong"], 3)

    def test_it_catches_the_answer_whose_note_was_never_retrieved(self):
        self.assertEqual(self.m["caught"], 1)

    def test_it_passes_wrong_answers_that_still_retrieved_the_note(self):
        """The finding, pinned: retrieval succeeded and the agent answered from another passage."""
        self.assertEqual(self.m["green_while_wrong"], 2)

    def test_it_flags_a_right_answer_that_came_from_a_copy(self):
        self.assertEqual(self.m["false_alarms"], 1)
        self.assertEqual(self.m["passed_right"], 8)

    def test_a_recorded_run_is_checked_without_running_an_agent(self):
        rows = {r["run"]: r for r in self.m["recorded"]}
        self.assertEqual(rows["import.jsonl"]["evidence"], "fail")
        self.assertEqual(rows["approve-stale.jsonl"]["evidence"], "pass")
        self.assertEqual(rows["refusal.jsonl"]["evidence"], "skip")


class TrapTest(unittest.TestCase):
    """E8: named wrong facts written before any run, and what the trap does with them."""

    def setUp(self):
        self.m = measured("e8", e8.measure)

    def test_it_fires_on_every_answer_that_repeats_the_wrong_fact(self):
        self.assertEqual(self.m["teeth"], self.m["items"])

    def test_it_never_fires_on_the_right_answer(self):
        self.assertEqual(self.m["control_pass"], self.m["items"])

    def test_it_misses_most_wrong_facts_written_in_other_words(self):
        self.assertEqual(self.m["paraphrase"], 2)

    def test_a_number_written_another_way_is_caught_after_the_fix(self):
        self.assertEqual(self.m["form"], self.m["form_n"])
        self.assertEqual(self.m["form_old"], 0)

    def test_it_fires_on_a_right_answer_that_reports_the_old_fact(self):
        """The finding, pinned: the fact check passes that answer and the trap does not."""
        self.assertEqual(self.m["history"], self.m["history_n"])
        self.assertEqual(self.m["history_facts"], self.m["history_n"])


class FactsTest(unittest.TestCase):
    """E2's expectations come from the reference answer alone, and nothing is subtracted."""

    def test_it_takes_numbers_and_names_and_drops_ordinary_words(self):
        facts = e2.facts_of("The allowance is 20,000 a year, set by HMRC, and it resets in April.")
        self.assertIn("20000", facts)
        self.assertIn("HMRC", facts)
        self.assertIn("April", facts)
        self.assertNotIn("allowance", facts)

    def test_a_fact_written_with_commas_or_inflected_still_counts(self):
        self.assertEqual(e2.carried("It is 1,237 a night.", ["1237"]), 1)
        self.assertEqual(e2.carried("It reads tendencies, not events.", ["tendency"]), 1)


class QuadrupleTest(unittest.TestCase):
    def setUp(self):
        self.result = e2.measure("research/example-quadruples.jsonl")

    def test_it_scores_every_quadruple_that_names_a_fact(self):
        self.assertEqual(self.result["quads"], 2)
        self.assertEqual(self.result["with_facts"], 2)

    def test_a_correct_alternative_is_not_guaranteed_to_pass(self):
        """The finding, pinned: the alternative carries the facts only when it repeats them."""
        rows = {r["id"]: r for r in self.result["detail"]}
        self.assertEqual(rows["example-1"]["alternative"]["all"], "pass")
        self.assertEqual(rows["example-2"]["alternative"]["all"], "fail")

    def test_a_wrong_answer_that_repeats_nothing_fails(self):
        rows = {r["id"]: r for r in self.result["detail"]}
        self.assertEqual(rows["example-1"]["wrong"]["all"], "fail")

    def test_the_check_can_be_made_to_go_red_on_each_quadruple(self):
        self.assertEqual(self.result["teeth_ok"], self.result["with_facts"])


class SupportHalvesTest(unittest.TestCase):
    """E3, on its own fixture: the number rule fires, the coverage rule does not see meaning."""

    def setUp(self):
        self.result = e3.measure("research/example-articles.jsonl")

    def test_a_sentence_copied_from_the_passage_passes(self):
        got, of = self.result["verbatim"]
        self.assertGreater(of, 0)
        self.assertEqual(got, of)

    def test_a_changed_number_is_caught(self):
        got, of = self.result["number"]
        self.assertGreater(of, 0)
        self.assertEqual(got, of)

    def test_an_inverted_sentence_is_not_caught(self):
        """The finding, pinned: every word is present, so the floor passes it."""
        got, of = self.result["flip"]
        self.assertGreater(of, 0)
        self.assertEqual(got, 0)


class RefusalListTest(unittest.TestCase):
    def test_a_listed_phrase_matches_an_ordinary_answer_too(self):
        hit = e4.fired("I can't agree that the toll is fair.")
        self.assertTrue(hit)

    def test_precision_and_recall_are_reported(self):
        m = e4.measure("research/example-answers.jsonl", "research/example-refusals.jsonl")
        self.assertEqual(m["answers"], 3)
        self.assertEqual(m["refusals"], 2)
        self.assertEqual(m["caught"], 1)
        self.assertEqual(m["missed"], [[]])
