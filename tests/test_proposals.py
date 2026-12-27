import unittest

from research import e6


class GradedRunTest(unittest.TestCase):
    def test_a_failure_is_a_verdict_that_disagrees_with_the_class(self):
        run = e6.load_run("research/example-graded.jsonl")
        self.assertEqual([e6.is_failure(i) for i in run], [True, False, True])

    def test_a_proposal_that_names_a_right_turn_is_a_false_positive(self):
        run = e6.load_run("research/example-graded.jsonl")
        text = open("research/example-proposals.txt", encoding="utf-8").read()
        m = e6.score(run, e6.proposals_in(text))
        self.assertEqual(m["proposals"], 3)
        self.assertEqual(m["reasons"]["not-a-failure"], 1)

    def test_a_failure_with_no_anchor_is_counted_not_filtered(self):
        run = e6.load_run("research/example-graded.jsonl")
        text = open("research/example-proposals.txt", encoding="utf-8").read()
        m = e6.score(run, e6.proposals_in(text))
        self.assertEqual(m["reasons"]["no-anchor"], 1)

    def test_only_a_failure_with_an_anchor_is_keepable(self):
        run = e6.load_run("research/example-graded.jsonl")
        text = open("research/example-proposals.txt", encoding="utf-8").read()
        m = e6.score(run, e6.proposals_in(text))
        self.assertEqual(m["good"], 1)
        self.assertEqual(m["rows"][0]["verdict"], "ok")
        self.assertEqual(m["rows"][0]["anchors"], ["one"])

    def test_the_parser_reads_the_run_the_turn_and_the_anchors(self):
        text = open("research/example-proposals.txt", encoding="utf-8").read()
        p = e6.proposals_in(text)[0]
        self.assertEqual(p["run"], "run.jsonl")
        self.assertEqual(p["turn"], "1")
        self.assertEqual(p["anchors"], ["one"])
        self.assertTrue(p["expected"])
