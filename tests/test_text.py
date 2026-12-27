import unittest

from precedent import text as T


class TermsTest(unittest.TestCase):
    def test_stop_words_and_stems(self):
        self.assertEqual(T.terms("Refunds over 500 need finance sign-off"),
                         ["refund", "over", "500", "need", "finance", "sign", "off"])

    def test_a_single_letter_is_not_a_term(self):
        self.assertEqual(T.terms("a b c d"), [])

    def test_sentences_split_on_the_full_stop(self):
        self.assertEqual(T.sentences("One thing. Another thing! A third?"),
                         ["One thing.", "Another thing!", "A third?"])


class SupportTest(unittest.TestCase):
    def test_a_sentence_taken_from_the_passage_is_supported(self):
        self.assertTrue(T.supported("Refunds over 500 need finance sign-off.",
                                    "Refunds over 500 need finance sign-off before the money moves."))

    def test_a_number_that_is_not_in_the_passage_is_not_supported(self):
        # most of the words match, so coverage alone would pass it; the number is the tell
        self.assertFalse(T.supported("The budget is 600.", "The budget is 500."))

    def test_mostly_new_words_are_not_supported(self):
        self.assertFalse(T.supported("Finance must approve every single refund personally.",
                                     "Refunds over 500 need finance sign-off."))

    def test_the_citation_marker_is_not_part_of_the_claim(self):
        self.assertTrue(T.supported("Refunds need sign-off. [1]",
                                    "Refunds need sign-off before the money moves."))


class AnchorTest(unittest.TestCase):
    def test_the_fact_the_wrong_answer_lost_is_derived(self):
        right = "Refunds over 500 need finance sign-off before the money moves. [1]"
        wrong = "Refunds need sign-off before the money moves. [1]"
        self.assertEqual(T.anchors(right, wrong), ["500", "finance"])

    def test_a_common_word_is_not_an_anchor(self):
        # "over" differs too, and it is not a fact anybody could check
        self.assertNotIn("over", T.anchors("Refunds over 500 need finance sign-off.",
                                           "Refunds need sign-off."))

    def test_nothing_is_derived_when_the_answers_agree(self):
        same = "Refunds need finance sign-off."
        self.assertEqual(T.anchors(same, same), [])


class OverlapTest(unittest.TestCase):
    def test_a_near_duplicate_answer_still_overlaps(self):
        right = "Refunds over 500 need finance sign-off before the money moves. [1]"
        wrong = "Refunds need sign-off before the money moves. [1]"
        score, missing = T.overlap(right, wrong)
        self.assertGreater(score, 0.5)
        self.assertIn("finance", missing)

    def test_a_different_answer_does_not(self):
        score, _ = T.overlap("Refunds over 500 need finance sign-off.",
                             "Week one is reading. Week two is a small change.")
        self.assertLess(score, 0.3)


if __name__ == "__main__":
    unittest.main()
