import unittest

from research import e5


def corpus(result, label):
    return next(c for c in result["corpora"] if c["label"] == label)


def row(result, label, kind):
    return next(r for r in corpus(result, label)["rows"] if r["kind"] == kind)


class RegressionTest(unittest.TestCase):
    """E5, run for real: the agent is extractive and fast, so this is cheap and deterministic."""

    @classmethod
    def setUpClass(cls):
        cls.result = e5.measure()

    def test_every_case_is_green_before_anything_is_changed(self):
        for c in self.result["corpora"]:
            self.assertEqual([v["verdict"] for v in c["baseline"].values()],
                             ["pass"] * len(c["baseline"]))

    def test_a_deleted_passage_is_caught_on_the_cases_that_depend_on_it(self):
        for label in ("imported", "notes"):
            r = row(self.result, label, "passage-removed")
            self.assertGreater(r["affected"], 0)
            self.assertEqual(r["caught"], r["affected"])

    def test_an_inverted_rule_is_not_caught_on_either_folder(self):
        """The blindness, pinned: every string survives, so nothing fires."""
        for label in ("imported", "notes"):
            self.assertEqual(row(self.result, label, "meaning-flipped")["caught"], 0)

    def test_a_refused_question_is_dropped_rather_than_counted_as_a_case(self):
        """A refusal recorded as the expectation passes by construction, so it is not a case.

        Run against a folder with no notes, where the agent refuses every question. The rule is
        about the agent's answer and not about which corpus it was asked against: the hiring
        question, which used to be the one this test caught, is answered now that the agent reads
        the note's title, so the rule keeps it and a case about a count has an anchor.
        """
        # the rule itself, on a set of two: one refused, one answered
        kept, dropped = e5.split_answered({
            "answered?": {"answer": "Two stages: a work sample, then a conversation. [1]"},
            "refused?": {"answer": "I cannot find anything in these notes that answers that."},
        })
        self.assertEqual(list(kept), ["answered?"])
        self.assertEqual(len(dropped), 1)
        self.assertEqual(dropped[0]["question"], "refused?")
        self.assertIn("refused it", dropped[0]["why"])

        self.assertTrue(e5.is_refusal("I cannot find anything in these notes that answers that."))
        self.assertFalse(e5.is_refusal("Two stages: a work sample, then a conversation with the team. [1]"))
        # and nothing is dropped now: the one question that was is answered
        for c in self.result["corpora"]:
            self.assertEqual(c["dropped"], [])
            self.assertEqual(c["questions"], len(e5.QUESTIONS))

    def test_a_cosmetic_change_raises_no_false_alarm(self):
        for label in ("imported", "notes"):
            self.assertEqual(row(self.result, label, "cosmetic")["false_alarms"], 0)

    def test_a_correct_answer_about_the_new_source_still_goes_red(self):
        """The finding the faithful reader produced: the agent is right and the case is stale."""
        r = row(self.result, "notes", "number-changed")
        self.assertEqual(r["caught"], r["affected"])
        answers = [d["answer"] for d in r["detail"] if d["verdict"] == "fail"]
        self.assertTrue(answers)
        self.assertTrue(all("700" in a for a in answers), answers)

    def test_the_source_moving_is_recoverable_from_the_record_without_new_data(self):
        """The diagnostic sees the move that the harness cannot act on."""
        r = row(self.result, "notes", "meaning-flipped")
        self.assertEqual(r["moved"], r["affected"])
        self.assertEqual(r["caught"], 0)
