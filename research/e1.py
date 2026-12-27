"""E1: what can the keyless checks actually see on a real correction?

Point it at a folder of transcripts. It finds the turns where the person corrected the agent
(the same proposals `precedent scan` makes), builds the matched pair each one implies

    the answer before the correction   (wrong, by the person's own account)
    the answer after it                (right, because the person stopped correcting)

and asks, per check: could it run, did it catch the wrong one, did it pass the right one, and
did it have teeth on this pair at all.

The last question is the one that matters most and is usually skipped. A check that stays
green on a wrong answer has told you nothing unless you have first shown it can go red on
that same pair. So every pair gets a deliberate break: the fact check's own anchors are
deleted from the right answer, and if it still passes, its silence on the wrong answer was
never evidence.

Nothing here is a benchmark. The corpus is whatever folder you point it at, and the numbers
are about that folder.

    python3 research/e1.py /path/to/transcripts
    python3 research/e1.py /path/to/transcripts --labels my-labels.jsonl --json

A labels file is optional: one JSON object per line, `{"file": ..., "turn": ..., "label": ...}`,
where the label is your own reading of what went wrong. It is used only to group the output.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, OrderedDict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from precedent import checks, text as T                     # noqa: E402
from precedent.case import Case                             # noqa: E402
from precedent.scan import proposals_in                     # noqa: E402

CHECKS = ("case-facts", "answer-overlap", "cited-numbers", "word-floor", "refusal",
          "trap", "evidence")


def case_for(proposal) -> tuple:
    """The case a proposal implies, with its expected facts derived the way `add` derives them."""
    right = proposal.expected
    anchors = T.anchors(right, proposal.answer)
    case = Case(
        id=f"e1-{Path(proposal.path).name}-{proposal.turn}",
        created="",
        klass="in-evidence",
        failure="wrong-answer",
        input=proposal.question,
        evidence=[],
        observed=proposal.answer,
        expected={"answer": right, "must_contain": anchors, "must_not_contain": [],
                  "gold": "", "min_overlap": 0.5, "derived": True},
        source={"shape": "", "path": proposal.path, "sha256": "", "line": proposal.answer_line},
        why=proposal.marker,
    )
    return case, anchors


def verdicts(case: Case, answer: str) -> dict:
    return {c.name: c.verdict for c in checks.check(case, answer).checks}


def teeth(case: Case, anchors: list) -> list:
    """Pairs where deleting an anchor from the right answer does NOT turn `fact` red."""
    out = []
    right = case.expected["answer"]
    for anchor in anchors:
        broken = re.sub(re.escape(anchor), "", right, flags=re.I)
        if broken.strip() == right.strip():
            out.append((anchor, "not in the right answer"))
            continue
        if verdicts(case, broken)["case-facts"] != "fail":
            out.append((anchor, "still passes without it"))
    return out


def pair(proposal) -> dict:
    case, anchors = case_for(proposal)
    wrong = verdicts(case, proposal.answer)
    right = verdicts(case, case.expected["answer"])
    score, _ = T.overlap(case.expected["answer"], proposal.question)
    return {
        "file": Path(proposal.path).name,
        "turn": proposal.turn,
        "marker": proposal.marker,
        "anchors": anchors,
        "expected_is": proposal.expected_source,
        "wrong": wrong,
        "right": right,
        "no_teeth": [f"{a}: {why}" for a, why in teeth(case, anchors)],
        "question_overlap": round(score, 3),
    }


def measure(folder: str, labels: dict = None) -> dict:
    root = Path(folder)
    files = sorted(p for pattern in ("*.jsonl", "*.json")
                   for p in root.rglob(pattern)) if root.is_dir() else [root]
    pairs, skipped = [], []
    for path in files:
        found, reason, _ = proposals_in(str(path))
        if reason:
            skipped.append({"path": str(path), "reason": reason})
        pairs.extend(pair(p) for p in found)

    ran = OrderedDict()
    for name in CHECKS:
        could = [p for p in pairs if p["wrong"][name] != "skip"]
        ran[name] = {
            "could_run": len(could),
            "of": len(pairs),
            "caught_wrong": sum(1 for p in could if p["wrong"][name] == "fail"),
            "passed_right": sum(1 for p in could if p["right"][name] == "pass"),
        }

    no_teeth = [p for p in pairs if p["no_teeth"] and p["anchors"]]
    still_passes = sum(1 for p in no_teeth
                       if any("still passes" in r for r in p["no_teeth"]))
    by_label = Counter()
    for p in pairs:
        label = (labels or {}).get(f"{p['file']}#{p['turn']}", "")
        by_label[label or "(unlabelled)"] += 1

    return {
        "folder": str(folder),
        "files": len(files),
        "pairs": len(pairs),
        "skipped": skipped,
        "checks": ran,
        "teeth": {"pairs_with_anchors": sum(1 for p in pairs if p["anchors"]),
                  "pairs_without_teeth": len(no_teeth),
                  "still_passes_without_it": still_passes},
        "question_clears_the_floor": sum(1 for p in pairs if p["question_overlap"] >= 0.5),
        "labels": dict(by_label),
        "detail": pairs,
    }


def render(m: dict) -> str:
    lines = [f"e1  {m['folder']}  {m['files']} transcript(s), {m['pairs']} pair(s)", ""]

    lines.append("could the check run at all")
    for name, row in m["checks"].items():
        lines.append(f"  {name:<9} {row['could_run']:>3} of {row['of']:<3} pairs")
    lines.append("")

    lines.append("on the pairs where it could run      caught wrong   passed right")
    for name, row in m["checks"].items():
        if not row["could_run"]:
            continue
        lines.append(f"  {name:<9} {row['caught_wrong']:>14}   {row['passed_right']:>12}")
    lines.append("")

    t = m["teeth"]
    lines.append(f"teeth: {t['pairs_with_anchors']} pair(s) had a fact to check; "
                 f"{t['pairs_without_teeth']} could not be made to go red by deleting it, "
                 f"{t['still_passes_without_it']} of those because it still passed without it")
    lines.append("       (the rest: the anchor is stored in a normalised form the raw text "
                 "does not contain, so deleting the raw string removes nothing)")
    lines.append(f"overlap: the question alone cleared the 0.5 floor on "
                 f"{m['question_clears_the_floor']} of {m['pairs']} pairs")
    if m["labels"]:
        lines.append("")
        lines.append("by label")
        for label, count in sorted(m["labels"].items(), key=lambda kv: -kv[1]):
            lines.append(f"  {count:>3}  {label}")
    return "\n".join(lines)


def load_labels(path: str) -> dict:
    out = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        row = json.loads(line)
        out[f"{row['file']}#{row['turn']}"] = row["label"]
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="what the keyless checks can see on real corrections")
    ap.add_argument("folder")
    ap.add_argument("--labels", default="")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--detail", action="store_true", help="one line per pair")
    args = ap.parse_args(argv)

    labels = load_labels(args.labels) if args.labels else {}
    result = measure(args.folder, labels)
    if args.json:
        print(json.dumps(result, indent=1, ensure_ascii=False))
        return 0
    print(render(result))
    if args.detail:
        print("")
        for p in result["detail"]:
            got = " ".join(f"{k}={v}" for k, v in p["wrong"].items())
            print(f"  {p['file']}#{p['turn']}  {got}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
