"""Emit the case results as claims in the family's shared record.

The record is not invented here. It is the `basis/2` contract the other lane defined, kept
verbatim under `precedent/_vendor/basis/record.py`, and every claim below is validated by it
before it is written. If a claim breaks a rule (a measured claim with no exit code, a
supported claim over nothing, a gate over part of its units printed as a pass, a claim that
cannot say what it cannot see) this module raises instead of writing it.

Two things basis/2 made explicit and this emitter now has to get right:

  mode      a `gate` asserts every unit passes, so partial coverage is unproven, never
            supported; a `finding` reports a rate, where partial coverage is the result
  gaps      a check this emitter knows about and cannot run is written to `not_attempted`
            with a reason, instead of being dropped. A claim that is never written leaves no
            trace, which is how a conditional emitter turns an unproven into an invisible.

Five claims, one per question a person actually asks:

  cases-pass       do the captured failures still fail
  cited-numbers-hold  is every number in a cited sentence still in the passage it cites
  case-facts       does each answer still carry the facts this case was recorded with
  refusals-hold    on questions the passages do not answer, does it still say so
  case-classes     what kinds of case this set covers, of the three it knows
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

try:  # the shared contract, if the `basis` package is installed alongside this one
    from basis.record import (Claim, InvalidClaim, dump as dump_claims,  # noqa: F401
                              load as load_claims, read as read_claims)
except ImportError:  # otherwise the copy kept here, which is the same file
    from ._vendor.basis.record import (Claim, InvalidClaim, dump as dump_claims,  # noqa: F401
                                       load as load_claims, read as read_claims)
from ._vendor.basis.units import completeness, gate
from .case import CLASSES

read = read_claims  # the set-level reading, re-exported for callers

EMITTER = "precedent.claim"

read = read_claims   # the set-level reading, re-exported for callers
load = load_claims   # (claims, not_attempted) from a file


def _basis_line(command: str, exit_code: int) -> str:
    return f"{command}; exit {exit_code}"


def _unit(result) -> dict:
    """One case as one unit of a gate, carrying the evidence behind its pass or fail."""
    failing = result.failing()
    if failing:
        evidence = "; ".join(f"{c.name}: {c.detail}" for c in failing)
    else:
        ran = [f"{c.name} {c.verdict}" for c in result.checks if c.verdict != "skip"]
        evidence = f"checks that ran: {', '.join(ran) or 'none'}"
    return {"id": result.case_id, "passed": result.verdict == "pass",
            "evidence": evidence, "class": result.klass, "answer": result.answer,
            "checks": [{"check": c.name, "verdict": c.verdict, "detail": c.detail}
                       for c in result.checks]}


def _check_units(results, check_name, unit_name, not_attempted, claim_id, by_id=None):
    """One unit per case whose named check actually ran; skipped cases are declared, not dropped."""
    units = []
    for r in results:
        check = next((c for c in r.checks if c.name == check_name), None)
        if check is None or check.verdict == "skip":
            not_attempted.append({
                "check": f"{claim_id}:{r.case_id}",
                "reason": (check.detail if check else "the check did not run"),
            })
            continue
        unit = {
            "id": r.case_id, "passed": check.verdict == "pass",
            "evidence": (f"{check.n} of {check.of} {check.unit}: {check.detail}"),
            "class": r.klass, "answer": r.answer,
        }
        case = (by_id or {}).get(r.case_id)
        if case is not None:
            # a red record has to say what the right answer was, in every section and not
            # only in cases-pass
            unit["why"] = case.why
            unit["expected_facts"] = case.expected.get("must_contain") or []
            unit["expected_answer"] = case.expected.get("answer") or ""
            unit["case_file"] = f".precedent/cases/{r.case_id}.json"
        units.append(unit)
    return units


def build(results: list, cases: list, command: str, exit_code: int) -> tuple:
    """(claims, not_attempted) for one run of the case set."""
    by_id = {c.id: c for c in cases}
    claims: list = []
    not_attempted: list = []
    basis = "precedent.check: " + _basis_line(command, exit_code)

    # 1. does every captured failure still fail
    units = []
    for r in results:
        if r.verdict == "unproven":
            not_attempted.append({
                "check": f"cases-pass:{r.case_id}",
                "reason": r.error or "nothing in this case could be checked",
            })
            continue
        unit = _unit(r)
        case = by_id.get(r.case_id)
        if case is not None:
            unit["why"] = case.why
            unit["expected_facts"] = case.expected.get("must_contain") or []
            unit["expected_answer"] = case.expected.get("answer") or ""
            unit["case_file"] = f".precedent/cases/{r.case_id}.json"
        units.append(unit)
    if units:
        claims.append(gate(
            "cases-pass", f"the captured case set ({len(units)} case{'s' if len(units) != 1 else ''})",
            units, "cases", basis=basis, command="precedent.check", emitted_by=EMITTER,
            cannot_see=[
                "whether the captured case is the only thing this agent gets wrong: a case set is a memory of failures, not a measure of the agent",
                "whether the agent is right about anything not in the set",
                "whether the expected answer is correct; it came from a run or a person, and this tool never judges it",
                "whether the run was against the corpus the case was captured on: a case records a transcript and the passages that run saw, not the folder or the agent's settings",
            ],
            falsifier="a case that passed here and fails when the same input is run by hand",
            evidence={"command": command},
        ))
    else:
        not_attempted.append({"check": "cases-pass", "reason": "no case in the set could be checked"})

    # 2. is every sentence still in the passage it cites
    #
    # Only cases that make a claim from a passage. An out-of-evidence case answers by
    # refusing, so it has nothing to ground and it is gated by refusals-hold instead; that
    # is scope, not a skipped check, and it is said in cannot_see rather than left out.
    claiming = [r for r in results if r.klass != "out-of-evidence"]
    units = _check_units(claiming, "cited-numbers", "sentences", not_attempted,
                         "cited-numbers-hold", by_id)
    if units:
        claims.append(gate(
            "cited-numbers-hold", "the answers the agent produced for the case set",
            units, "cited cases",
            basis=basis, command="precedent.check", emitted_by=EMITTER,
            cannot_see=[
                "whether the passage is the text at the cited lines; that is a different check (basis/citation) on a different object",
                "an answer with no citations at all: nothing in it can be tied to a passage, and that case is declared unattempted rather than counted as wrong",
                "whether the cited passage is the passage that answers the question",
                "whether the sentence means what the passage says: a sentence with its meaning inverted passes the separate word-floor check, because every word of it is in the passage",
                "an out-of-evidence case: it answers by refusing, so it makes no claim from a passage and is gated by refusals-hold instead",
            ],
            falsifier="a number in a cited sentence that is not in the passage it cites",
        ))
    else:
        not_attempted.append({"check": "cited-numbers-hold",
                              "reason": "no answer in the set carried a citation to check"})

    # 3. do the answers still contain the facts that make them right
    units = _check_units(claiming, "case-facts", "facts", not_attempted, "case-facts", by_id)
    if units:
        claims.append(gate(
            "case-facts", "the facts each case was recorded with",
            units, "cases with named facts",
            basis=basis, command="precedent.check", emitted_by=EMITTER,
            cannot_see=[
                "an answer that contains the right fact and is still wrong about something else",
                "a fact written differently: these are strings, not meanings, which is why a case says which strings it checks",
                "an out-of-evidence case: its answer is a refusal, so there is no fact to require and it is gated by refusals-hold and trap instead",
            ],
            falsifier="an answer that is wrong in the way the case records and still contains every named fact",
        ))
    else:
        not_attempted.append({"check": "case-facts",
                              "reason": "no case in the set names a fact that makes its answer right"})

    # 4. does it still refuse what the passages do not answer
    out_cases = [r for r in results if r.klass == "out-of-evidence"]
    units = _check_units(out_cases, "refusal", "cases", not_attempted, "refusals-hold", by_id)
    if units:
        claims.append(gate(
            "refusals-hold", "questions the passages do not answer",
            units, "out-of-evidence cases",
            basis=basis, command="precedent.check", emitted_by=EMITTER,
            cannot_see=[
                "a question the corpus does not answer that the agent answers correctly from somewhere else, which this would call a failure",
                "whether the refusal is useful to a reader",
            ],
            falsifier="an out-of-evidence case answered with a fact the passages do not contain",
        ))
    elif not out_cases:
        not_attempted.append({
            "check": "refusals-hold",
            "reason": "the case set has no out-of-evidence case, so nothing asked whether the "
                      "agent refuses what its passages do not answer",
        })

    # 5. what the set covers, with the denominator taken from the definition in case.py
    # one entry per case, not pre-deduped: completeness() dedupes and records what it did
    kinds = [c.klass for c in cases]
    claims.append(completeness(
        "case-classes", "the case set against the kinds of failure this tool defines",
        kinds, CLASSES, "precedent/case.py",
        unit="case kinds", basis="the case files in .precedent/cases (read at emit time)",
        emitted_by=EMITTER,
        cannot_see=[
            "whether three kinds is the right taxonomy, or whether the failures that matter are the ones between them",
            "whether any single kind has enough cases to be a rate rather than an anecdote",
        ],
        falsifier="a failure the agent makes that none of the defined kinds describes",
        evidence={"cases": [c.id for c in cases]},
    ))
    return [c.validate() for c in claims], not_attempted


def write(claims, not_attempted, out_dir) -> dict:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "claims.json"
    dump_claims(claims, json_path, not_attempted)
    reading = read_claims(claims, not_attempted)
    (out_dir / "claim.md").write_text(render_markdown(claims, not_attempted, reading), encoding="utf-8")
    return {"json": str(json_path), "markdown": str(out_dir / "claim.md"), "reading": reading}


def _failing_units(claim) -> list:
    return [u for u in (claim.evidence or {}).get("units", []) if not u.get("passed")]


def render_markdown(claims, not_attempted, reading: dict) -> str:
    lines = ["# Claim", ""]
    lines.append(f"The set is **{reading['state']}**: {reading['counts']['supported']} supported, "
                 f"{reading['counts']['refuted']} refuted, {reading['counts']['unproven']} unproven. "
                 f"Exit {reading['exit']}.")
    if reading["why_incomplete"]:
        lines.append("")
        lines.append("Not proven:")
        for reason in reading["why_incomplete"]:
            lines.append(f"- {reason}")
    lines.append("")
    lines.append("| verdict | mode | claim | coverage | what it rests on |")
    lines.append("|---|---|---|---|---|")
    for c in claims:
        cov = f"{c.coverage['n']}/{c.coverage['of']} {c.coverage['unit']}"
        lines.append(f"| {c.verdict} | {c.mode} | {c.claim} | {cov} | {c.basis} |")
    if not_attempted:
        lines.append("")
        lines.append("Not attempted, and named rather than dropped:")
        for item in not_attempted:
            lines.append(f"- `{item['check']}`: {item['reason']}")
    lines.append("")

    for c in claims:
        lines.append(f"## {c.id}: {c.verdict}")
        lines.append("")
        lines.append(c.claim)
        lines.append("")
        lines.append(f"- mode: {c.mode}")
        lines.append(f"- basis: {c.basis}")
        lines.append(f"- coverage: {c.coverage['n']} of {c.coverage['of']} {c.coverage['unit']}")
        lines.append(f"- cannot see: {'; '.join(c.cannot_see)}")
        lines.append(f"- what would change it: {c.falsifier}")
        failing = _failing_units(c)
        if failing:
            lines.append("")
            lines.append("Why it is red, and what would make it green:")
            lines.append("")
            for u in failing:
                lines.append(f"- case `{u['id']}` ({u.get('class', '')})"
                             + (f" in `{u['case_file']}`" if u.get("case_file") else ""))
                if u.get("why"):
                    lines.append(f"  - recorded as: {u['why']}")
                for chk in u.get("checks", []):
                    if chk.get("verdict") == "fail":
                        lines.append(f"  - failed check `{chk['check']}`: {chk['detail']}")
                if u.get("evidence") and not u.get("checks"):
                    lines.append(f"  - {u['evidence']}")
                if u.get("expected_facts"):
                    lines.append(f"  - it is green when the answer contains: "
                                 f"{', '.join(repr(x) for x in u['expected_facts'])}")
                if u.get("expected_answer"):
                    lines.append(f"  - the right answer, as captured: {u['expected_answer']}")
                if u.get("answer"):
                    lines.append(f"  - what it answered: {u['answer']}")
        lines.append("")
    lines.append("## What this set cannot see")
    lines.append("")
    for item in reading["cannot_see"]:
        lines.append(f"- {item}")
    lines.append("")
    return "\n".join(lines)
