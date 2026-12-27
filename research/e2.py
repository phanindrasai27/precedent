"""E2: does a check pass a correct answer that was worded by someone else?

E1 could not answer this, because every expectation it used was derived from the answer it was
scoring. E2 uses expectations that come from the reference answer alone, and candidates written
by people who never saw these checks.

Input is a JSONL of quadruples, one object a line:

    {"question", "reference", "alternative", "wrong", "url"}

  reference    the answer the case would call right
  alternative  another answer to the same question, correct by the same evidence, written by
               someone else (on a public Q&A site: the second accepted or high-voted answer)
  wrong        an answer to the same question that the same evidence says is wrong (a
               downvoted one)

The facts are taken from the reference answer and from nothing else: every number and every
proper noun in it. That is the point of the experiment. `precedent/text.py:anchors()` subtracts
what the candidate already contains, which guarantees the candidate fails; here nothing is
subtracted, so a correct alternative can pass and a wrong answer can pass too.

Two verdicts are reported for `fact`, because the strict one is arguable:

  all   the answer carries every fact in the reference
  half  the answer carries at least half of them

    python3 research/e2.py quadruples.jsonl [--detail]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from precedent import text as T                             # noqa: E402


def facts_of(reference: str) -> list:
    """Every number and proper noun in the reference, in the order they appear."""
    out = []
    for n in T.numbers(reference):
        if n not in out:
            out.append(n)
    for match in T.PROPER.finditer(reference):
        word = match.group(0)
        if word.lower() in T.STOP or word in out:
            continue
        out.append(word)
    return out


def carried(answer: str, facts: list) -> int:
    low = answer.lower()
    words = T.terms(answer)
    numbers = T.numbers(answer)
    n = 0
    for fact in facts:
        if fact.lower() in low or fact.lower() in words or T.stem(fact.lower()) in words or fact in numbers:
            n += 1
    return n


def _delete(text: str, fact: str) -> str:
    """Remove a fact, in whichever form the text writes it. Every occurrence goes: the
    question is whether the check can fire once the fact is gone, not whether it is unique."""
    candidates = [fact]
    if fact.isdigit() and len(fact) > 3:
        candidates.append(f"{fact[:-3]},{fact[-3:]}")
    for candidate in candidates:
        if candidate.lower() in text.lower():
            return re.sub(re.escape(candidate), "", text, flags=re.I)
    return text


def score(quad: dict) -> dict:
    facts = facts_of(quad["reference"])
    row = {"id": quad.get("id", ""), "url": quad.get("url", ""), "facts": len(facts)}
    for name in ("alternative", "wrong"):
        got = carried(quad[name], facts)
        row[name] = {
            "facts_carried": got,
            "all": "pass" if facts and got == len(facts) else "fail",
            "half": "pass" if facts and got * 2 >= len(facts) else "fail",
            "overlap": round(T.overlap(quad["reference"], quad[name])[0], 3),
        }
    # teeth: deleting one fact from the reference has to turn the strict verdict red. The fact
    # is stored normalised (20000 from 20,000), so the raw form is what gets deleted.
    if facts:
        broken = _delete(quad["reference"], facts[0])
        row["teeth"] = ("no teeth" if broken == quad["reference"]
                        else "ok" if carried(broken, facts) < len(facts) else "no teeth")
    else:
        row["teeth"] = "no facts to check"
    return row


def measure(path: str) -> dict:
    quads = [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]
    rows = [score(q) for q in quads]
    with_facts = [r for r in rows if r["facts"]]
    out = {"quads": len(rows), "with_facts": len(with_facts), "detail": rows}

    def rate(rows, key, verdict):
        return sum(1 for r in rows if r[key][verdict] == "pass")

    for key, verdict in (("alternative", "all"), ("alternative", "half"),
                         ("wrong", "all"), ("wrong", "half")):
        out[f"{key}_{verdict}"] = rate(with_facts, key, verdict)
    out["overlap_alt_pass"] = sum(1 for r in with_facts if r["alternative"]["overlap"] >= 0.5)
    out["overlap_wrong_fail"] = sum(1 for r in with_facts if r["wrong"]["overlap"] < 0.5)
    out["teeth_ok"] = sum(1 for r in with_facts if r["teeth"] == "ok")
    return out


def render(m: dict) -> str:
    n = m["with_facts"]
    lines = [f"e2  {m['quads']} quadruple(s), {n} with facts in the reference", ""]
    if not n:
        return "\n".join(lines + ["nothing to score: no reference answer named a number or a name"])
    lines.append("                                        rate over those " + str(n))
    lines.append(f"  fact, alternative passes (all facts)      {m['alternative_all']:>3}  "
                 f"{m['alternative_all'] / n:.0%}")
    lines.append(f"  fact, alternative passes (half the facts) {m['alternative_half']:>3}  "
                 f"{m['alternative_half'] / n:.0%}")
    lines.append(f"  fact, wrong answer caught (all facts)     {n - m['wrong_all']:>3}  "
                 f"{(n - m['wrong_all']) / n:.0%}")
    lines.append(f"  fact, wrong answer caught (half)          {n - m['wrong_half']:>3}  "
                 f"{(n - m['wrong_half']) / n:.0%}")
    lines.append("")
    lines.append(f"  overlap, alternative passes the floor    {m['overlap_alt_pass']:>3}  "
                 f"{m['overlap_alt_pass'] / n:.0%}")
    lines.append(f"  overlap, wrong answer fails the floor     {m['overlap_wrong_fail']:>3}  "
                 f"{m['overlap_wrong_fail'] / n:.0%}")
    lines.append("")
    lines.append(f"  teeth: deleting one fact from the reference turns it red on {m['teeth_ok']} of {n}")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="does a check pass a correct answer worded by someone else")
    ap.add_argument("pairs")
    ap.add_argument("--detail", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    result = measure(args.pairs)
    if args.json:
        print(json.dumps(result, indent=1, ensure_ascii=False))
        return 0
    print(render(result))
    if args.detail:
        print("")
        for r in result["detail"]:
            print(f"  {r['id']}  facts={r['facts']:>2}  alt={r['alternative']['facts_carried']:>2}"
                  f"  wrong={r['wrong']['facts_carried']:>2}"
                  f"  ov_alt={r['alternative']['overlap']:.2f} ov_wrong={r['wrong']['overlap']:.2f}"
                  f"  {r['teeth']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
