"""One record for one claim, and the rules that keep it honest.

Every repository in this family already answers the same question in its own words: did
this change make the thing worse? Four of them invented the same vocabulary for it
independently, without sharing code:

  trueline   every rule prints whether it is `measured`, `hypothesis` or `protocol`
             (trueline_gate/rules.py, and docs/positioning.md)
  cadence    every protocol carries an evidence tier, and every number a dose basis that
             has to resolve to a source (protocols/validate.py)
  undone     fixtures are tier A-D and carry `catchable_by`; no rate is printed without
             the coverage behind it (README.md, results/blind-run.md)
  swarmtest  a ticket is kept or quarantined, and the mutation count travels with it
             (swarmtest/verify.py, evidence/offline-demo.json)

The same four also do the harder thing: each one says out loud what a green run cannot
see. trueline's positioning page has a "What it will never catch" section; cadence's
validator ends with "it proves the library is well formed, and nothing more"; swarmtest's
README has a Limits section; undone's blind-run report puts the denominator under every
rate. That is the shared idea, and it is not statistical. It is: a green result is a
claim, and a claim has to say what it rests on, how much of the thing it covered, and
what it would look like if it were wrong.

This module is that idea as data, with the rules enforced instead of remembered.
"""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field

FORMAT = "basis/2"

KINDS = ("measured", "artifact", "protocol", "hypothesis", "validated", "unchecked")
VERDICTS = ("supported", "refuted", "unproven")
# What the verdict is about. A `finding` reports a measured rate, so n < of is the result:
# "21 of 64 reverted changes were caught" is the finding, and it is supported when that is
# what the run produced. A `gate` asserts that every unit passes, so n < of means the gate
# is incomplete and the claim is unproven, never supported. Without this field the two
# shapes are indistinguishable, and a gate over two thirds of its units reads as a pass.
MODES = ("finding", "gate")

# The exit-code contract, borrowed from trueline's cli.py (0 passed, 1 regressed,
# 2 misuse) with the one code it does not have: a claim nobody could check is not a pass.
EXIT_SUPPORTED, EXIT_REFUTED, EXIT_MISUSE, EXIT_UNPROVEN = 0, 1, 2, 3
EXIT_OF = {"supported": EXIT_SUPPORTED, "refuted": EXIT_REFUTED, "unproven": EXIT_UNPROVEN}

_BASIS_EVIDENCE = re.compile(r"exit(?:ed|s|ing)?[ _]?(?:code\s*)?[:=]?\s*\d+", re.I)


class InvalidClaim(ValueError):
    """A claim that cannot be read, refused with the rule it broke."""


@dataclass
class Claim:
    id: str
    subject: str
    claim: str
    verdict: str
    kind: str
    mode: str               # finding | gate
    basis: str
    emitted_by: str
    coverage: dict          # {"n": int, "of": int, "unit": str}
    cannot_see: list        # what this check does not look at
    falsifier: str          # the observation that would change the verdict
    command: str = ""       # a command id, `tool.name`, that basis.commands resolves and runs
    evidence: dict = field(default_factory=dict)

    # -- the rules ---------------------------------------------------------
    def validate(self) -> "Claim":
        if not self.id or not re.fullmatch(r"[a-z0-9][a-z0-9._-]*", self.id):
            raise InvalidClaim(f"{self.id!r}: id must be lowercase, dots and dashes")
        if self.verdict not in VERDICTS:
            raise InvalidClaim(f"{self.id}: verdict {self.verdict!r} is not one of {VERDICTS}")
        if self.kind not in KINDS:
            raise InvalidClaim(f"{self.id}: kind {self.kind!r} is not one of {KINDS}")
        if self.mode not in MODES:
            raise InvalidClaim(f"{self.id}: mode {self.mode!r} is not one of {MODES}")
        n, of = self.coverage.get("n"), self.coverage.get("of")
        if not isinstance(n, int) or not isinstance(of, int):
            raise InvalidClaim(f"{self.id}: coverage needs integer n and of")
        if of < 0 or n < 0:
            raise InvalidClaim(f"{self.id}: coverage cannot be negative")
        if n > of:
            raise InvalidClaim(f"{self.id}: {n} of {of} is not a coverage")
        if self.verdict == "supported" and of == 0:
            # The rule undone's blind-run report exists to enforce: a rate over nothing
            # is not a result. A check that read no input has not passed, it has not run.
            raise InvalidClaim(f"{self.id}: nothing was measured (0 of 0), so it cannot be "
                               f"supported; say unproven instead")
        if self.mode == "gate" and self.verdict == "supported" and n < of:
            # The defect this field exists to stop: two thirds of a gate printed as a pass.
            raise InvalidClaim(
                f"{self.id}: a gate over {n} of {of} {self.coverage.get('unit')} is not "
                f"supported. Either narrow the claim to what was measured and make the "
                f"coverage match it, or mark it unproven; if n < of is the result itself, "
                f"it is a finding, not a gate")
        if self.kind == "measured":
            # The hole this field closes: `basis` was a free sentence and the only check on it was
            # a regex for the word "exit" and a digit. A sentence that mentions an exit code is not
            # evidence. A measured claim now names a command id, and the id resolves in its tool's
            # registry, where the argv and the expected exit code live. Nothing else counts.
            if not self.command:
                raise InvalidClaim(
                    f"{self.id}: a measured claim names a command id (`tool.name`) that a registry "
                    f"resolves and a runner executes; a sentence naming a command is not one")
            if not _BASIS_EVIDENCE.search(self.basis):
                raise InvalidClaim(f"{self.id}: a measured claim has to name the exit code it "
                                   f"expects in `basis`, got {self.basis!r}")
            if self.command not in self.basis:
                raise InvalidClaim(
                    f"{self.id}: `basis` does not name the command id {self.command!r}, so the "
                    f"sentence and the evidence can drift apart")
        if not self.cannot_see or not all(isinstance(s, str) and s.strip() for s in self.cannot_see):
            # Every instrument in this family states its blind spot. A claim that claims
            # none is the one thing the record refuses to carry.
            raise InvalidClaim(f"{self.id}: a claim has to say what it cannot see")
        if not self.falsifier.strip():
            raise InvalidClaim(f"{self.id}: a claim has to say what would prove it false")
        return self

    def to_dict(self) -> dict:
        return asdict(self)

    def line(self) -> str:
        c = self.coverage
        return (f"{self.verdict:<9} {self.id:<34} {c['n']:>4}/{c['of']:<4} {c['unit']:<9} "
                f"{self.claim}")


MIGRATION = """basis/1 had no `mode`, so a gate over part of its units printed as a pass.
Add `mode` to every claim: `finding` when n < of is the result, `gate` when it means the
check is incomplete. A gate that reports partial coverage becomes two claims: one narrowed
to what was measured (and supported), and one completeness claim that is unproven. A check
an emitter chose not to run goes in the set-level `not_attempted` list, not in a claim it
never wrote. See MIGRATION.md."""


def resolve(claims, registry) -> list:
    """Every claim whose command id does not resolve, or whose command does not do what its
    registry entry says. This is the family's build gate: it refuses, it does not warn."""
    problems = []
    for claim in claims:
        if not claim.command:
            continue
        problems.extend(f"{claim.id}: {why}" for why in registry.check(claim.command))
    return problems


def load(path, registry=None):
    """Read a claims file, refusing a shape this version cannot read honestly.

    With a registry, every command id is resolved and run, and a claim whose id does not resolve
    is refused here rather than at review. That is the difference between a document and a gate.
    """
    raw = json.loads(open(path, encoding="utf-8").read())
    fmt = raw.get("format") if isinstance(raw, dict) else None
    if fmt != FORMAT:
        raise InvalidClaim(f"{path} is {fmt or 'a bare list'}, not {FORMAT}. {MIGRATION}")
    claims = [Claim(**c).validate() for c in raw["claims"]]
    if registry is not None:
        problems = resolve(claims, registry)
        if problems:
            raise InvalidClaim(f"{path}: " + "; ".join(problems))
    return (claims, raw.get("not_attempted") or [])


def merge(paths, registry=None):
    """Read several claim sets as one answer, refusing a duplicate id.

    A set is one document with unique claim ids. Two emitters run over one corpus produce two
    documents, and reading them one at a time is what made the chain concatenate by hand before
    it could answer. A duplicate id is refused rather than resolved: two claims under one id are
    one claim with two verdicts, and there is no honest way to pick between them.
    """
    claims, not_attempted, seen = [], [], {}
    for path in paths:
        loaded, skipped = load(path, registry)
        for c in loaded:
            if c.id in seen:
                raise InvalidClaim(
                    f"{path} and {seen[c.id]} both carry the claim id {c.id!r}. One id is one "
                    f"claim, and two verdicts under it cannot be merged; give one of them a "
                    f"different id.")
            seen[c.id] = str(path)
            claims.append(c)
        not_attempted.extend(skipped)
    return claims, not_attempted


def dump(claims, path, not_attempted=None) -> None:
    payload = {"format": FORMAT, "claims": [c.to_dict() for c in claims]}
    if not_attempted:
        payload["not_attempted"] = list(not_attempted)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=1)
        fh.write("\n")


def read(claims, not_attempted=None) -> dict:
    """Read a set of claims as one answer to "is this work proven?".

    Three answers, not two. `refuted` is the only one that says something is false.
    `incomplete` says something in the set is not proven: an unproven claim, or a check
    the emitter says it did not attempt. `holds` says every claim is supported, at least
    one of them was measured here, and nothing was declared unattempted.
    """
    for c in claims:
        c.validate()
    counts = {v: sum(1 for c in claims if c.verdict == v) for v in VERDICTS}
    measured = [c for c in claims if c.kind == "measured"]
    incomplete = [c.id for c in claims if c.verdict == "unproven"]
    refuted = [c.id for c in claims if c.verdict == "refuted"]
    skipped = [n.get("check", "?") if isinstance(n, dict) else str(n) for n in (not_attempted or [])]
    if refuted:
        state = "refuted"
    elif incomplete or skipped or not measured:
        state = "incomplete"
    else:
        state = "holds"
    return {
        "format": FORMAT,
        "claims": len(claims),
        "counts": counts,
        "measured": len(measured),
        "state": state,
        "holds": state == "holds",
        "exit": {"holds": EXIT_SUPPORTED, "refuted": EXIT_REFUTED,
                 "incomplete": EXIT_UNPROVEN}[state],
        "refuted": refuted,
        "unproven": incomplete,
        "not_attempted": skipped,
        "why_incomplete": ([] if state != "incomplete" else
                           ([f"no claim was measured here"] if not measured else [])
                           + [f"{i} is unproven" for i in incomplete]
                           + [f"{s} was not attempted" for s in skipped]),
        "cannot_see": sorted({s for c in claims for s in c.cannot_see}),
    }
