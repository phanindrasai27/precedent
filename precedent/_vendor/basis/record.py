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
from datetime import datetime, timezone

KINDS = ("measured", "artifact", "protocol", "hypothesis", "validated", "unchecked")
VERDICTS = ("supported", "refuted", "unproven")

# The exit-code contract, borrowed from trueline's cli.py (0 passed, 1 regressed,
# 2 misuse) with the one code it does not have: a claim nobody could check is not a pass.
EXIT_SUPPORTED, EXIT_REFUTED, EXIT_MISUSE, EXIT_UNPROVEN = 0, 1, 2, 3
EXIT_OF = {"supported": EXIT_SUPPORTED, "refuted": EXIT_REFUTED, "unproven": EXIT_UNPROVEN}

_BASIS_EVIDENCE = re.compile(r"exit[ _]?(?:code\s*)?[:=]?\s*\d+", re.I)


class InvalidClaim(ValueError):
    """A claim that cannot be read, refused with the rule it broke."""


@dataclass
class Claim:
    id: str
    subject: str
    claim: str
    verdict: str
    kind: str
    basis: str
    emitted_by: str
    coverage: dict          # {"n": int, "of": int, "unit": str}
    cannot_see: list        # what this check does not look at
    falsifier: str          # the observation that would change the verdict
    evidence: dict = field(default_factory=dict)
    emitted_at: str = ""

    # -- the rules ---------------------------------------------------------
    def validate(self) -> "Claim":
        if not self.id or not re.fullmatch(r"[a-z0-9][a-z0-9._-]*", self.id):
            raise InvalidClaim(f"{self.id!r}: id must be lowercase, dots and dashes")
        if self.verdict not in VERDICTS:
            raise InvalidClaim(f"{self.id}: verdict {self.verdict!r} is not one of {VERDICTS}")
        if self.kind not in KINDS:
            raise InvalidClaim(f"{self.id}: kind {self.kind!r} is not one of {KINDS}")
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
        if self.kind == "measured" and not _BASIS_EVIDENCE.search(self.basis):
            raise InvalidClaim(f"{self.id}: a measured claim has to name the command and its "
                               f"exit code, got {self.basis!r}")
        if not self.cannot_see or not all(isinstance(s, str) and s.strip() for s in self.cannot_see):
            # Every instrument in this family states its blind spot. A claim that claims
            # none is the one thing the record refuses to carry.
            raise InvalidClaim(f"{self.id}: a claim has to say what it cannot see")
        if not self.falsifier.strip():
            raise InvalidClaim(f"{self.id}: a claim has to say what would prove it false")
        if not self.emitted_at:
            self.emitted_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        return self

    def to_dict(self) -> dict:
        return asdict(self)

    def line(self) -> str:
        c = self.coverage
        return (f"{self.verdict:<9} {self.id:<34} {c['n']:>4}/{c['of']:<4} {c['unit']:<9} "
                f"{self.claim}")


def load(path) -> list:
    raw = json.loads(open(path, encoding="utf-8").read())
    items = raw["claims"] if isinstance(raw, dict) else raw
    return [Claim(**c).validate() for c in items]


def dump(claims, path) -> None:
    payload = {"format": "basis/1", "claims": [c.to_dict() for c in claims]}
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=1)
        fh.write("\n")


def read(claims) -> dict:
    """Read a set of claims as one answer to "is this work proven?".

    The set holds only if every claim in it is supported and at least one was measured
    here rather than quoted from an artifact. Anything else is not a weaker yes: it is a
    no, with the claims that refute it named.
    """
    for c in claims:
        c.validate()
    counts = {v: sum(1 for c in claims if c.verdict == v) for v in VERDICTS}
    measured = [c for c in claims if c.kind == "measured"]
    holds = counts["refuted"] == 0 and counts["unproven"] == 0 and bool(measured)
    return {
        "claims": len(claims),
        "counts": counts,
        "measured": len(measured),
        "holds": holds,
        "exit": EXIT_SUPPORTED if holds else (EXIT_REFUTED if counts["refuted"] else EXIT_UNPROVEN),
        "refuted": [c.id for c in claims if c.verdict == "refuted"],
        "unproven": [c.id for c in claims if c.verdict == "unproven"],
        "cannot_see": sorted({s for c in claims for s in c.cannot_see}),
    }
