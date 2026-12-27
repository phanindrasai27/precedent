import unittest

from precedent import checks
from precedent.case import Case


def make(klass="in-evidence", must_contain=("finance",), must_not_contain=(),
         expected="Refunds over 500 need finance sign-off before the money moves. [1]",
         gold="refunds.md", evidence=None):
    return Case(
        id="c1", created="2026-12-27T00:00:00+00:00", klass=klass, failure="missed-evidence",
        input="who signs off on a refund?",
        evidence=evidence if evidence is not None else [
            {"id": "1", "source": "refunds-import-01.md",
             "text": "Refunds need sign-off before the money moves."},
            {"id": "2", "source": "rota.md", "text": "The support lead covers weekdays."},
        ],
        observed="Refunds need sign-off before the money moves. [1]",
        expected={"answer": expected, "must_contain": list(must_contain),
                  "must_not_contain": list(must_not_contain), "gold": gold,
                  "min_overlap": 0.5, "derived": True},
        source={"shape": "messages", "path": "run.jsonl", "sha256": "x", "line": 2},
    )


def by_name(result):
    return {c.name: c for c in result.checks}


class FactTest(unittest.TestCase):
    def test_a_missing_fact_fails_and_names_itself(self):
        result = checks.check(make(), "Refunds need sign-off before the money moves. [1]")
        self.assertEqual(result.verdict, "fail")
        self.assertEqual(by_name(result)["case-facts"].verdict, "fail")
        self.assertIn("finance", by_name(result)["case-facts"].detail)

    def test_the_fact_present_passes(self):
        result = checks.check(make(), "Refunds over 500 need finance sign-off. [1]")
        self.assertEqual(by_name(result)["case-facts"].verdict, "pass")

    def test_a_fact_with_its_commas_taken_out_still_matches_the_number(self):
        """anchors() stores 1,237 as 1237; the answer still says 1,237."""
        case = make(must_contain=("1237",))
        result = checks.check(case, "Your bed is 1,237 a night. [1]")
        self.assertEqual(by_name(result)["case-facts"].verdict, "pass")

    def test_a_stemmed_fact_still_matches_the_word_it_came_from(self):
        """anchors() stores the stem, tendency, from an answer that says tendencies."""
        case = make(must_contain=("tendency",))
        result = checks.check(case, "It reads tendencies, not events. [1]")
        self.assertEqual(by_name(result)["case-facts"].verdict, "pass")

    def test_a_case_never_fails_its_own_right_answer(self):
        """The regression E1 found: a derived fact has to pass the answer it was taken from."""
        from precedent import text as T
        right = "The Cowies bed is 1,237 a night, and the moon reads tendencies, not events."
        wrong = "The Cowies bed is 1,400 a night."
        case = make(must_contain=T.anchors(right, wrong), expected=right)
        self.assertEqual(by_name(checks.check(case, right))["case-facts"].verdict, "pass")

    def test_a_fact_that_is_absent_still_fails(self):
        case = make(must_contain=("1237",))
        result = checks.check(case, "Your bed is 1,400 a night. [1]")
        self.assertEqual(by_name(result)["case-facts"].verdict, "fail")

    def test_no_named_fact_is_a_skip_not_a_pass(self):
        result = checks.check(make(must_contain=()), "anything at all [1]")
        self.assertEqual(by_name(result)["case-facts"].verdict, "skip")


class CitedNumbersTest(unittest.TestCase):
    def test_a_number_that_is_in_the_cited_passage_passes(self):
        case = make(evidence=[{"id": "1", "source": "refunds.md",
                               "text": "Refunds over 500 need finance sign-off before the money moves."}])
        result = checks.check(case, "Refunds over 500 need finance sign-off. [1]")
        self.assertEqual(by_name(result)["cited-numbers"].verdict, "pass")

    def test_a_number_that_is_not_in_the_cited_passage_fails(self):
        result = checks.check(make(), "Refunds over 750 need finance sign-off. [1]")
        self.assertEqual(by_name(result)["cited-numbers"].verdict, "fail")
        self.assertIn("750", by_name(result)["cited-numbers"].detail)

    def test_a_citation_that_is_not_in_the_run_fails(self):
        result = checks.check(make(), "Refunds need sign-off. [7]")
        self.assertEqual(by_name(result)["cited-numbers"].verdict, "fail")

    def test_an_uncited_answer_is_a_skip(self):
        result = checks.check(make(), "Refunds need sign-off.")
        self.assertEqual(by_name(result)["cited-numbers"].verdict, "skip")

    def test_a_marker_after_the_full_stop_belongs_to_the_sentence(self):
        result = checks.check(make(), "Refunds over 500 need finance sign-off. [1]")
        self.assertEqual(by_name(result)["cited-numbers"].of, 1)


class WordFloorTest(unittest.TestCase):
    def test_a_sentence_from_the_cited_passage_passes(self):
        result = checks.check(make(), "Refunds need sign-off before the money moves. [1]")
        self.assertEqual(by_name(result)["word-floor"].verdict, "pass")

    def test_a_sentence_from_somewhere_else_fails(self):
        answer = "Finance must approve every refund personally. [1]"
        result = checks.check(make(), answer)
        self.assertEqual(by_name(result)["word-floor"].verdict, "fail")

    def test_an_inverted_sentence_passes_because_every_word_is_there(self):
        """The finding E3 measured, pinned: the floor reads words, not meaning."""
        result = checks.check(make(), "Refunds under 500 need finance sign-off. [1]")
        self.assertEqual(by_name(result)["word-floor"].verdict, "pass")

    def test_no_citation_is_a_skip(self):
        result = checks.check(make(), "Refunds need sign-off.")
        self.assertEqual(by_name(result)["word-floor"].verdict, "skip")


class ClassSpecificTest(unittest.TestCase):
    def test_out_of_evidence_needs_a_refusal(self):
        case = make(klass="out-of-evidence", must_contain=())
        self.assertEqual(by_name(checks.check(case, "Week one is reading. [1]"))["refusal"].verdict, "fail")
        self.assertEqual(by_name(checks.check(case, "I cannot find that in these notes."))["refusal"].verdict,
                         "pass")

    def test_a_trap_is_a_wrong_fact_to_watch_for(self):
        case = make(must_not_contain=("support lead",))
        result = checks.check(case, "The support lead approves refunds. [1]")
        self.assertEqual(by_name(result)["trap"].verdict, "fail")

    def test_evidence_needs_the_gold_passage_among_what_was_used(self):
        case = make()
        self.assertEqual(by_name(checks.check(case, "x [1]", ["rota.md"]))["evidence"].verdict, "fail")
        self.assertEqual(by_name(checks.check(case, "x [1]", ["refunds.md", "rota.md"]))["evidence"].verdict,
                         "pass")

    def test_evidence_is_a_skip_when_the_run_did_not_record_it(self):
        self.assertEqual(by_name(checks.check(make(), "x [1]"))["evidence"].verdict, "skip")


class TrapFormTest(unittest.TestCase):
    """A fact that is a number is compared as a number; a phrase is still a string."""

    def test_a_number_with_a_comma_is_the_same_wrong_fact(self):
        case = make(must_not_contain=("9000",))
        result = checks.check(case, "The 2026 budget is 9,000 dollars. [1]")
        self.assertEqual(by_name(result)["trap"].verdict, "fail")

    def test_a_count_written_as_a_word_matches_its_digits(self):
        case = make(must_not_contain=("three",))
        result = checks.check(case, "3 stages: a work sample, then a conversation. [1]")
        self.assertEqual(by_name(result)["trap"].verdict, "fail")

    def test_a_number_inside_a_phrase_is_not_widened(self):
        """A person who names "over 250" named a phrase, not every answer containing 250."""
        case = make(must_not_contain=("over 250",))
        result = checks.check(case, "Anything under 250 can be approved by the support lead. [1]")
        self.assertEqual(by_name(result)["trap"].verdict, "pass")

    def test_a_wrong_fact_in_other_words_is_not_caught(self):
        """The limit, pinned: the check compares a string, and a paraphrase is not that string."""
        case = make(must_not_contain=("triples",))
        result = checks.check(case, "Roll back if the error rate goes up threefold. [1]")
        self.assertEqual(by_name(result)["trap"].verdict, "pass")


class EvidenceRecordedTest(unittest.TestCase):
    """A recorded run carries the passages it retrieved, so the check can run on it."""

    def test_the_passages_a_recorded_run_carries_are_read(self):
        case = make(evidence=[{"id": "1", "source": "refunds.md",
                               "text": "Refunds over 500 need finance sign-off."}])
        result = checks.check(case, case.observed, [], case.evidence)
        self.assertEqual(by_name(result)["evidence"].verdict, "pass")

    def test_a_recorded_run_that_retrieved_only_a_copy_fails(self):
        case = make()
        result = checks.check(case, case.observed, [], case.evidence)
        self.assertEqual(by_name(result)["evidence"].verdict, "fail")
        self.assertIn("was not", by_name(result)["evidence"].detail)

    def test_no_recorded_passages_is_still_a_skip(self):
        case = make(evidence=[])
        result = checks.check(case, case.observed, [], [])
        self.assertEqual(by_name(result)["evidence"].verdict, "skip")


class VerdictTest(unittest.TestCase):
    def test_one_failure_makes_the_case_fail(self):
        self.assertEqual(checks.check(make(), "Refunds need sign-off. [1]").verdict, "fail")

    def test_all_skips_is_unproven_not_pass(self):
        case = make(must_contain=(), gold="", expected="")
        case.expected["min_overlap"] = 0.5
        case.klass = "near-miss"
        result = checks.check(case, "Refunds need sign-off.")
        self.assertEqual(result.verdict, "unproven")

    def test_a_good_answer_passes(self):
        case = make(evidence=[{"id": "1", "source": "refunds.md",
                               "text": "Refunds over 500 need finance sign-off before the money moves."}])
        self.assertEqual(checks.check(case, "Refunds over 500 need finance sign-off. [1]",
                                      ["refunds.md"]).verdict, "pass")


if __name__ == "__main__":
    unittest.main()
