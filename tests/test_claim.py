import unittest

from precedent.claim import Claim, InvalidClaim, read

from precedent import checks, claim as claim_mod
from precedent.case import Case


def make(case_id="c1", klass="in-evidence"):
    return Case(
        id=case_id, created="2026-12-27T00:00:00+00:00", klass=klass,
        failure="missed-evidence", input="who signs off?",
        evidence=[{"id": "1", "source": "refunds.md",
                   "text": "Refunds over 500 need finance sign-off before the money moves."}],
        observed="Refunds need sign-off before the money moves. [1]",
        expected={"answer": "Refunds over 500 need finance sign-off before the money moves. [1]",
                  "must_contain": ["finance"], "must_not_contain": [], "gold": "refunds.md",
                  "min_overlap": 0.5, "derived": True},
        source={"shape": "messages", "path": "run.jsonl", "sha256": "x", "line": 2},
        why="answered from a truncated copy",
    )


class EmitTest(unittest.TestCase):
    def test_a_red_case_refutes_the_set_and_says_why(self):
        case = make()
        results = [checks.check(case, "Refunds need sign-off before the money moves. [1]")]
        claims = claim_mod.build(results, [case], "precedent check --agent 'x'", 1)
        first = [c for c in claims if c.id == "cases-pass"][0]
        self.assertEqual(first.verdict, "refuted")
        self.assertIn("exit 1", first.basis)
        failing = first.evidence["failing"][0]
        self.assertEqual(failing["case"], "c1")
        self.assertIn("finance", " ".join(chk["detail"] for chk in failing["checks"]))
        self.assertEqual(failing["expected_facts"], ["finance"])

    def test_a_green_case_supports_the_set(self):
        case = make()
        results = [checks.check(case, "Refunds over 500 need finance sign-off. [1]", ["refunds.md"])]
        claims = claim_mod.build(results, [case], "precedent check --agent 'x'", 0)
        self.assertTrue(read(claims)["holds"])

    def test_no_out_of_evidence_case_means_no_refusal_claim(self):
        case = make()
        results = [checks.check(case, "x [1]")]
        ids = [c.id for c in claim_mod.build(results, [case], "cmd", 1)]
        self.assertNotIn("refusals-hold", ids)
        self.assertIn("case-classes", ids)

    def test_an_out_of_evidence_case_adds_the_refusal_claim(self):
        case = make(case_id="c2", klass="out-of-evidence")
        results = [checks.check(case, "I cannot find that in these notes.")]
        ids = [c.id for c in claim_mod.build(results, [case], "cmd", 0)]
        self.assertIn("refusals-hold", ids)

    def test_the_coverage_gap_is_named_in_the_set(self):
        case = make()
        claims = claim_mod.build([checks.check(case, "x [1]")], [case], "cmd", 1)
        classes = [c for c in claims if c.id == "case-classes"][0]
        self.assertIn("not covered", classes.claim)
        self.assertEqual(classes.coverage, {"n": 1, "of": 3, "unit": "case kinds"})


class RuleTest(unittest.TestCase):
    def base(self, **kw):
        args = dict(id="x", subject="s", claim="c", verdict="supported", kind="measured",
                    basis="ran it; exit 0", emitted_by="test", coverage={"n": 1, "of": 1, "unit": "u"},
                    cannot_see=["something"], falsifier="something else")
        args.update(kw)
        return Claim(**args)

    def test_a_measured_claim_without_an_exit_code_is_refused(self):
        with self.assertRaises(InvalidClaim):
            self.base(basis="it looked fine").validate()

    def test_a_supported_claim_over_nothing_is_refused(self):
        with self.assertRaises(InvalidClaim):
            self.base(coverage={"n": 0, "of": 0, "unit": "u"}).validate()

    def test_a_claim_with_no_blind_spot_is_refused(self):
        with self.assertRaises(InvalidClaim):
            self.base(cannot_see=[]).validate()

    def test_a_claim_with_no_falsifier_is_refused(self):
        with self.assertRaises(InvalidClaim):
            self.base(falsifier="  ").validate()


if __name__ == "__main__":
    unittest.main()
