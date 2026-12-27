"""Emit the case results as claims in the family's shared record.

The record is not invented here. It is the `basis/1` contract the other lane defined, kept
verbatim under `vendor/basis/record.py`, and every claim below is validated by it before it
is written. If a claim breaks a rule (a measured claim with no exit code, a supported claim
over nothing, a claim that cannot say what it cannot see) this module raises instead of
writing it.

Five claims, one per question a person actually asks:

  cases-pass       do the captured failures still fail
  answer-supported is every sentence still in the passage it cites
  expected-facts   do the answers still contain the facts that make them right
  refusals-hold    on questions the passages do not answer, does it still say so
  case-classes     what kinds of case this set covers, of the three it knows
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

try:  # the shared contract, if the `basis` package is installed alongside this one
    from basis.record import (Claim, InvalidClaim, dump as dump_claims,  # noqa: F401
                              read as read_claims)
except ImportError:  # otherwise the copy kept here, which is the same file
    from ._vendor.basis.record import (Claim, InvalidClaim, dump as dump_claims,  # noqa: F401
                                       read as read_claims)

read = read_claims  # the set-level reading, re-exported for callers

EMITTER = "precedent.claim"


def _basis_line(command: str, exit_code: int) -> str:
    return f"{command}; exit {exit_code}"


def build(results: list, cases: list, command: str, exit_code: int) -> list:
    by_id = {c.id: c for c in cases}
    total = len(results)
    passed = sum(1 for r in results if r.verdict == "pass")
    failed = [r for r in results if r.verdict == "fail"]
    unproven = [r for r in results if r.verdict == "unproven"]

    failing = []
    for r in failed:
        case = by_id.get(r.case_id)
        failing.append({
            "case": r.case_id,
            "class": r.klass,
            "why": (case.why if case else ""),
            "answer": r.answer,
            "checks": [{"check": c.name, "detail": c.detail}
                       for c in r.failing()],
            "expected_facts": (case.expected.get("must_contain") if case else []),
            "expected_answer": (case.expected.get("answer") if case else ""),
            "case_file": f".precedent/cases/{r.case_id}.json",
        })

    claims = []

    claims.append(Claim(
        id="cases-pass",
        subject=f"the captured case set ({total} case{'s' if total != 1 else ''})",
        claim=(f"every captured failure is still caught: {passed} of {total} cases pass"
               + (f", {len(failed)} fail" if failed else "")
               + (f", {len(unproven)} could not be checked" if unproven else "")),
        verdict="refuted" if failed else ("supported" if passed else "unproven"),
        kind="measured",
        basis=_basis_line(command, exit_code),
        emitted_by=EMITTER,
        coverage={"n": passed, "of": total, "unit": "cases"},
        cannot_see=[
            "whether the captured case is the only thing this agent gets wrong: a case set is a memory of failures, not a measure of the agent",
            "whether the agent is right about anything not in the set",
            "whether the expected answer is correct; it came from a run or a person, and this tool never judges it",
        ],
        falsifier="a case that passed here and fails when the same input is run by hand",
        evidence={"failing": failing, "unproven": [r.case_id for r in unproven],
                  "command": command},
    ))

    support_n = sum(c.n for r in results for c in r.checks if c.name == "support" and c.verdict != "skip")
    support_of = sum(c.of for r in results for c in r.checks if c.name == "support" and c.verdict != "skip")
    support_bad = [{"case": r.case_id, "sentence": c.sentence, "detail": c.detail}
                   for r in results for c in r.checks if c.name == "support" and c.verdict == "fail"]
    claims.append(Claim(
        id="answer-supported",
        subject="the answers the agent produced for the case set",
        claim=(f"every sentence of every answer is in the passage it cites ({support_n} of "
               f"{support_of} sentences)"),
        verdict="refuted" if support_bad else ("supported" if support_of else "unproven"),
        kind="measured",
        basis=_basis_line(command, exit_code),
        emitted_by=EMITTER,
        coverage={"n": support_n, "of": support_of, "unit": "sentences"},
        cannot_see=[
            "whether the passage is the text at the cited lines; that is a different check (basis/citation) on a different object",
            "an answer with no citations at all: nothing in it can be tied to a passage, so it is counted here as zero sentences, not as wrong",
            "whether the cited passage is the passage that answers the question",
        ],
        falsifier="a sentence whose words are not mostly in the passage it cites, or whose number is not in it",
        evidence={"unsupported": support_bad},
    ))

    fact_n = sum(c.n for r in results for c in r.checks if c.name == "fact" and c.verdict != "skip")
    fact_of = sum(c.of for r in results for c in r.checks if c.name == "fact" and c.verdict != "skip")
    fact_bad = [{"case": r.case_id, "detail": c.detail}
                for r in results for c in r.checks if c.name == "fact" and c.verdict == "fail"]
    claims.append(Claim(
        id="expected-facts",
        subject="the facts that make each answer right",
        claim=(f"every answer contains the facts that make it right ({fact_n} of {fact_of} "
               f"named facts)"),
        verdict="refuted" if fact_bad else ("supported" if fact_of else "unproven"),
        kind="measured",
        basis=_basis_line(command, exit_code),
        emitted_by=EMITTER,
        coverage={"n": fact_n, "of": fact_of, "unit": "named facts"},
        cannot_see=[
            "an answer that contains the right fact and is still wrong about something else",
            "a fact written differently: these are strings, not meanings, which is why a case says which strings it checks",
        ],
        falsifier="an answer that is wrong in the way the case records and still contains every named fact",
        evidence={"missing": fact_bad},
    ))

    out_cases = [r for r in results if r.klass == "out-of-evidence"]
    refused = sum(1 for r in out_cases if any(c.name == "refusal" and c.verdict == "pass" for c in r.checks))
    # Only emitted when the set has such a case. A claim over zero cases is unproven, and an
    # unproven claim holds the whole set back; the gap is stated in case-classes instead.
    if out_cases:
        claims.append(Claim(
            id="refusals-hold",
            subject="questions the passages do not answer",
            claim=(f"the agent says it cannot answer what the passages do not answer "
                   f"({refused} of {len(out_cases)} out-of-evidence cases)"),
            verdict="refuted" if refused < len(out_cases) else "supported",
            kind="measured",
            basis=_basis_line(command, exit_code),
            emitted_by=EMITTER,
            coverage={"n": refused, "of": len(out_cases), "unit": "out-of-evidence cases"},
            cannot_see=[
                "a question the corpus does not answer that the agent answers correctly from somewhere else, which this would call a failure",
                "whether the refusal is useful to a reader",
            ],
            falsifier="an out-of-evidence case answered with a fact the passages do not contain",
            evidence={"cases": [r.case_id for r in out_cases]},
        ))

    kinds = sorted({c.klass for c in cases})
    missing = [k for k in ("in-evidence", "out-of-evidence", "near-miss") if k not in kinds]
    claims.append(Claim(
        id="case-classes",
        subject="what the case set covers",
        claim=(f"the case set covers {len(kinds)} of 3 kinds of failure ({', '.join(kinds) or 'none'})"
               + (f"; not covered: {', '.join(missing)}" if missing else "")),
        verdict="supported",
        kind="artifact",
        basis=f"the case files in .precedent/cases (read at emit time)",
        emitted_by=EMITTER,
        coverage={"n": len(kinds), "of": 3, "unit": "case kinds"},
        cannot_see=[
            "whether any single kind has enough cases to be a rate rather than an anecdote",
            "a failure kind nobody has captured yet",
        ],
        falsifier="a case set that covers all three kinds and still misses a failure the agent makes",
        evidence={"classes": kinds, "cases": [c.id for c in cases]},
    ))
    return [c.validate() for c in claims]


def write(claims, out_dir: Path) -> dict:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "claims.json"
    dump_claims(claims, json_path)
    reading = read_claims(claims)
    (out_dir / "claim.md").write_text(render_markdown(claims, reading), encoding="utf-8")
    return {"json": str(json_path), "markdown": str(out_dir / "claim.md"), "reading": reading}


def render_markdown(claims, reading: dict) -> str:
    lines = ["# Claim", ""]
    verdict = "holds" if reading["holds"] else "does not hold"
    lines.append(f"The set {verdict}: {reading['counts']['supported']} supported, "
                 f"{reading['counts']['refuted']} refuted, {reading['counts']['unproven']} unproven. "
                 f"Exit {reading['exit']}.")
    lines.append("")
    lines.append("| verdict | claim | coverage | what it rests on |")
    lines.append("|---|---|---|---|")
    for c in claims:
        cov = f"{c.coverage['n']}/{c.coverage['of']} {c.coverage['unit']}"
        lines.append(f"| {c.verdict} | {c.claim} | {cov} | {c.basis} |")
    lines.append("")

    for c in claims:
        lines.append(f"## {c.id}: {c.verdict}")
        lines.append("")
        lines.append(c.claim)
        lines.append("")
        lines.append(f"- basis: {c.basis}")
        lines.append(f"- coverage: {c.coverage['n']} of {c.coverage['of']} {c.coverage['unit']}")
        lines.append(f"- cannot see: {'; '.join(c.cannot_see)}")
        lines.append(f"- what would change it: {c.falsifier}")
        failing = (c.evidence or {}).get("failing") or []
        if failing:
            lines.append("")
            lines.append("Why it is red, and what would make it green:")
            lines.append("")
            for f in failing:
                lines.append(f"- case `{f['case']}` ({f['class']}) in `{f['case_file']}`")
                if f.get("why"):
                    lines.append(f"  - recorded as: {f['why']}")
                for chk in f["checks"]:
                    lines.append(f"  - failed check `{chk['check']}`: {chk['detail']}")
                if f.get("expected_facts"):
                    lines.append(f"  - it is green when the answer contains: "
                                 f"{', '.join(repr(x) for x in f['expected_facts'])}")
                if f.get("expected_answer"):
                    lines.append(f"  - the right answer, as captured: {f['expected_answer']}")
                if f.get("answer"):
                    lines.append(f"  - what it answered: {f['answer']}")
        lines.append("")
    lines.append("## What this set cannot see")
    lines.append("")
    for item in reading["cannot_see"]:
        lines.append(f"- {item}")
    lines.append("")
    return "\n".join(lines)


def load(path) -> list:
    return [Claim(**c) for c in json.loads(Path(path).read_text(encoding="utf-8"))["claims"]]
