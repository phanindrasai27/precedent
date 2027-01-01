"""Two claim shapes that are easy to get wrong, built so they cannot be got wrong quietly.

A coverage claim is vacuous if its denominator comes from what was observed instead of
from what exists: `len(kinds)` over `len(kinds)` is always a pass, and a literal `3` in the
emitter goes green the moment a fourth kind is added. A gate is hollow if a unit counts
towards it without evidence: a case labelled "near-miss" with no trap is a near-miss case
by its label only, and it fills the coverage while testing nothing.

Both are built here from their parts rather than typed by an emitter, so the numbers in the
claim cannot drift from the units behind them.
"""
from __future__ import annotations

from .record import Claim


def completeness(claim_id: str, subject: str, measured, defined, defined_by: str, *,
                 unit: str, basis: str, cannot_see, falsifier: str, emitted_by: str,
                 kind: str = "artifact", evidence=None) -> Claim:
    """A coverage claim whose denominator is the definition of the units, not the sample.

    `defined` is every unit that exists, and `defined_by` names where that list lives - a
    module, a schema file, an enum. The denominator is `len(defined)` and nothing else, so
    the two ways this claim usually goes green by accident are refused instead: an empty
    definition, and a sample that supplies its own denominator.

    `measured` is deduped rather than refused, because the natural caller passes one entry
    per case and two cases of the same kind cover one kind. Deduping cannot inflate
    anything - it can only lower the count - and the duplicates are recorded in `evidence`
    as `deduped` so the reduction is visible rather than silent. A duplicate inside
    `defined` is refused instead: a repeated unit there raises the denominator without
    adding a unit, which is inflation.
    """
    defined = list(defined)
    measured = list(measured)
    if not defined:
        raise ValueError(f"{claim_id}: no definition of what the {unit} are, so any coverage "
                         f"over them is vacuous")
    if not defined_by or not defined_by.strip():
        raise ValueError(f"{claim_id}: say where the full list of {unit} is defined; a "
                         f"denominator that comes from the observation is always a pass")
    dupes = sorted({x for x in defined if defined.count(x) > 1})
    if dupes:
        raise ValueError(f"{claim_id}: {dupes} appear more than once in the definition, which "
                         f"inflates the denominator")
    unknown = sorted(set(measured) - set(defined))
    if unknown:
        raise ValueError(f"{claim_id}: {unknown} are not in the definition ({defined_by}); a "
                         f"label that is not a unit cannot count towards one")
    covered = sorted(set(measured) & set(defined))
    deduped = sorted({x for x in measured if measured.count(x) > 1})
    missing = [u for u in defined if u not in covered]
    n, of = len(covered), len(defined)
    sentence = f"covers {n} of {of} {unit} ({', '.join(covered) or 'none'})"
    if missing:
        sentence += f"; missing: {', '.join(missing)}"
    return Claim(
        id=claim_id, subject=subject, claim=sentence,
        verdict="supported" if n == of else "unproven",
        kind=kind, mode="gate", basis=basis, emitted_by=emitted_by,
        coverage={"n": n, "of": of, "unit": unit},
        cannot_see=list(cannot_see), falsifier=falsifier,
        evidence={"defined_by": defined_by, "defined": defined, "covered": covered,
                  "missing": missing, "measured_raw": len(measured), "deduped": deduped,
                  **(evidence or {})},
    ).validate()


def gate(claim_id: str, subject: str, units, unit_name: str, *, basis: str, cannot_see,
         falsifier: str, emitted_by: str, kind: str = "measured", evidence=None,
         command: str = "") -> Claim:
    """A gate built from its units, each of which has to carry its own evidence.

    A unit with no evidence, or one marked as skipped, is refused rather than counted: a
    check that did not run belongs in the set's `not_attempted`, not in the coverage of a
    gate that reads as if it ran.
    """
    units = list(units)
    if not units:
        raise ValueError(f"{claim_id}: a gate over no {unit_name} is unproven, not a gate; "
                         f"put the check in not_attempted")
    for u in units:
        uid = u.get("id", "?")
        if u.get("passed") is None:
            raise ValueError(f"{claim_id}: {uid} was skipped, so it is not a unit of this "
                             f"gate; move it to not_attempted")
        if not str(u.get("evidence", "")).strip():
            raise ValueError(f"{claim_id}: {uid} is counted without evidence; a label is not "
                             f"a check")
    passed = sum(1 for u in units if u["passed"])
    of = len(units)
    return Claim(
        id=claim_id, subject=subject,
        claim=f"{passed} of {of} {unit_name} pass",
        verdict="supported" if passed == of else "refuted",
        kind=kind, mode="gate", basis=basis, emitted_by=emitted_by, command=command,
        coverage={"n": passed, "of": of, "unit": unit_name},
        cannot_see=list(cannot_see), falsifier=falsifier,
        evidence={"units": units, **(evidence or {})},
    ).validate()
