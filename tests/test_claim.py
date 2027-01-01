import unittest

from precedent.claim import Claim, InvalidClaim, read
from precedent._vendor.basis.units import completeness, gate

from precedent import checks, claim as claim_mod
from precedent.case import Case, CLASSES


def make(case_id="c1", klass="in-evidence", observed="Refunds need sign-off before the money moves. [1]"):
    return Case(
        id=case_id, created="2026-12-27T00:00:00+00:00", klass=klass,
        failure="missed-evidence", input="who signs off?",
        evidence=[{"id": "1", "source": "refunds.md",
                   "text": "Refunds over 500 need finance sign-off before the money moves."}],
        observed=observed,
        expected={"answer": "Refunds over 500 need finance sign-off before the money moves. [1]",
                  "must_contain": ["finance"], "must_not_contain": [], "gold": "refunds.md",
                  "min_overlap": 0.5, "derived": True},
        source={"shape": "messages", "path": "run.jsonl", "sha256": "x", "line": 2},
        why="answered from a truncated copy",
    )


def refusal_case(case_id="c2"):
    case = make(case_id=case_id, klass="out-of-evidence",
                observed="I cannot find anything in these notes that answers that.")
    case.expected = {"answer": "I cannot find anything in these notes that answers that.",
                     "must_contain": [], "must_not_contain": [], "gold": "",
                     "min_overlap": 0.5, "derived": False}
    return case


def build(results, cases, exit_code=1):
    return claim_mod.build(results, cases, "precedent check --agent 'x'", exit_code)


class EmitTest(unittest.TestCase):
    def test_a_red_case_refutes_the_gate_and_says_why(self):
        case = make()
        claims, _ = build([checks.check(case, "Refunds need sign-off before the money moves. [1]")], [case])
        first = [c for c in claims if c.id == "cases-pass"][0]
        self.assertEqual(first.verdict, "refuted")
        self.assertEqual(first.mode, "gate")
        self.assertIn("exit 1", first.basis)
        unit = [u for u in first.evidence["units"] if not u["passed"]][0]
        self.assertEqual(unit["id"], "c1")
        self.assertIn("finance", unit["evidence"])
        self.assertEqual(unit["expected_facts"], ["finance"])

    def test_a_red_fact_section_says_what_the_right_answer_was(self):
        # the README promises a red record says what would make it green, in every section
        case = make()
        claims, _ = build([checks.check(case, "Refunds need sign-off before the money moves. [1]")], [case])
        facts = [c for c in claims if c.id == "case-facts"][0]
        unit = [u for u in facts.evidence["units"] if not u["passed"]][0]
        self.assertEqual(unit["expected_answer"], case.expected["answer"])
        self.assertEqual(unit["expected_facts"], ["finance"])
        self.assertEqual(unit["case_file"], ".precedent/cases/c1.json")
        self.assertEqual(unit["why"], "answered from a truncated copy")

    def test_a_green_case_supports_every_gate(self):
        case = make()
        claims, not_attempted = build(
            [checks.check(case, "Refunds over 500 need finance sign-off. [1]", ["refunds.md"])],
            [case], exit_code=0)
        ids = [c.id for c in claims]
        self.assertEqual(ids, ["cases-pass", "cited-numbers-hold", "case-facts", "case-classes"])
        self.assertEqual([c.verdict for c in claims[:3]], ["supported"] * 3)
        # one kind of three is covered, so coverage is unproven, not a pass
        self.assertEqual(claims[3].verdict, "unproven")
        # no out-of-evidence case: the check is declared, not dropped
        self.assertEqual([n["check"] for n in not_attempted], ["refusals-hold"])

    def test_an_out_of_evidence_case_becomes_a_gate(self):
        case = refusal_case()
        claims, not_attempted = build([checks.check(case, case.observed)], [case], exit_code=0)
        self.assertIn("refusals-hold", [c.id for c in claims])
        self.assertNotIn("refusals-hold", [n["check"] for n in not_attempted])

    def test_coverage_is_unproven_at_two_of_three_and_the_denominator_is_the_definition(self):
        cases = [make("c1"), refusal_case()]
        claims, _ = build([checks.check(c, c.observed) for c in cases], cases)
        classes = [c for c in claims if c.id == "case-classes"][0]
        self.assertEqual(classes.verdict, "unproven")
        self.assertEqual(classes.coverage, {"n": 2, "of": 3, "unit": "case kinds"})
        self.assertEqual(classes.evidence["defined"], list(CLASSES))
        self.assertEqual(classes.evidence["defined_by"], "precedent/case.py")
        self.assertIn("near-miss", classes.claim)

    def test_the_set_is_incomplete_rather_than_holding_when_a_kind_is_missing(self):
        cases = [make("c1"), refusal_case()]
        good = checks.check(cases[0], "Refunds over 500 need finance sign-off. [1]", ["refunds.md"])
        claims, not_attempted = build([good, checks.check(cases[1], cases[1].observed)], cases)
        reading = read(claims, not_attempted)
        self.assertEqual(reading["state"], "incomplete")
        self.assertEqual(reading["exit"], 3)
        self.assertFalse(reading["holds"])

    def test_the_reason_the_set_is_incomplete_is_a_sentence_that_joins(self):
        # the record built this list with a conditional element, so a set with something
        # measured carried an empty list where a string belonged and any join raised
        cases = [make("c1"), refusal_case()]
        good = checks.check(cases[0], "Refunds over 500 need finance sign-off. [1]", ["refunds.md"])
        claims, not_attempted = build([good, checks.check(cases[1], cases[1].observed)], cases)
        reasons = read(claims, not_attempted)["why_incomplete"]
        self.assertTrue(reasons)
        self.assertTrue(all(isinstance(r, str) and r for r in reasons))
        self.assertIn("case-classes", "; ".join(reasons))

    def test_a_refutation_outranks_incompleteness(self):
        case = make()
        claims, not_attempted = build([checks.check(case, "Refunds need sign-off. [1]")], [case])
        reading = read(claims, not_attempted)
        self.assertEqual(reading["state"], "refuted")
        self.assertEqual(reading["exit"], 1)

    def test_a_check_that_did_not_run_is_named_not_counted(self):
        case = make(observed="Refunds need sign-off before the money moves.")
        claims, not_attempted = build([checks.check(case, case.observed)], [case])
        support = [c for c in claims if c.id == "cited-numbers-hold"]
        self.assertEqual(support, [])
        self.assertIn("cited-numbers-hold:c1", [n["check"] for n in not_attempted])


class HelperTest(unittest.TestCase):
    def base(self, **kw):
        args = dict(id="x", subject="s", claim="c", verdict="supported", kind="measured",
                    mode="gate", basis="precedent.check; exit 0", command="precedent.check",
                    emitted_by="test",
                    coverage={"n": 1, "of": 1, "unit": "u"},
                    cannot_see=["something"], falsifier="something else")
        args.update(kw)
        return Claim(**args)

    def test_a_gate_over_part_of_its_units_cannot_be_supported(self):
        with self.assertRaises(InvalidClaim):
            self.base(coverage={"n": 2, "of": 3, "unit": "u"}).validate()

    def test_a_finding_may_report_a_partial_rate(self):
        self.base(mode="finding", coverage={"n": 2, "of": 3, "unit": "u"}).validate()

    def test_a_measured_claim_without_an_exit_code_is_refused(self):
        with self.assertRaises(InvalidClaim):
            self.base(basis="it looked fine").validate()

    def test_a_measured_claim_without_a_command_id_is_refused(self):
        with self.assertRaises(InvalidClaim):
            self.base(command="").validate()

    def test_a_claim_with_no_blind_spot_is_refused(self):
        with self.assertRaises(InvalidClaim):
            self.base(cannot_see=[]).validate()

    def test_gate_refuses_a_unit_with_no_evidence(self):
        with self.assertRaises(ValueError):
            gate("x", "s", [{"id": "a", "passed": True, "evidence": "  "}], "cases",
                 basis="b; exit 0", cannot_see=["c"], falsifier="f", emitted_by="t")

    def test_gate_refuses_a_skipped_unit(self):
        with self.assertRaises(ValueError):
            gate("x", "s", [{"id": "a", "passed": None, "evidence": "e"}], "cases",
                 basis="b; exit 0", cannot_see=["c"], falsifier="f", emitted_by="t")

    def test_completeness_refuses_a_label_that_is_not_defined(self):
        with self.assertRaises(ValueError):
            completeness("x", "s", ["nope"], ["a", "b"], "case.py", unit="kinds",
                         basis="b", cannot_see=["c"], falsifier="f", emitted_by="t")

    def test_completeness_refuses_an_empty_definition(self):
        with self.assertRaises(ValueError):
            completeness("x", "s", [], [], "case.py", unit="kinds",
                         basis="b", cannot_see=["c"], falsifier="f", emitted_by="t")

    def test_completeness_takes_its_denominator_from_the_definition(self):
        claim = completeness("x", "s", ["a", "a"], ["a", "b", "c"], "case.py", unit="kinds",
                             basis="b", cannot_see=["c"], falsifier="f", emitted_by="t")
        self.assertEqual(claim.coverage, {"n": 1, "of": 3, "unit": "kinds"})
        self.assertEqual(claim.verdict, "unproven")
        self.assertEqual(claim.evidence["deduped"], ["a"])


if __name__ == "__main__":
    unittest.main()
