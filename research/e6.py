"""E6: is a case proposed from a graded run one a person should capture?

`propose` reads a graded run (per-item verdict plus answer) and prints a capture line for each
turn it thinks is worth keeping. This measures those proposals against the run's own grades,
because the run already says which turns went wrong and the tool does not get to choose.

A proposal is judged on three things, in this order, and the order matters because each failure
is worse than the next:

  1. does it name a turn whose verdict disagrees with its class? A proposal for a turn that was
     right is a false positive even when the case would be a good one.
  2. does the capture line carry something a case can be checked against: an anchor
     (--must-contain) or a clean run (--expected-from)? A proposal nobody can capture without
     doing the work themselves is counted, not filtered.
  3. is the failure one a person would keep? That one is a reading, so it is recorded as a label
     with a reason rather than inferred.

Inputs:

    --run        the graded run, one JSON object a line, with `id`, `class`, `flagged`, `answer`
    --proposals  the text `propose` printed for that run
    --labels     optional, one JSON object a line: {"proposal": <n>, "verdict": ..., "why": ...}

The graded shape is the one in `undone/results/*.verdicts.jsonl`: `class` is the truth and
`flagged` is the run's verdict, so a failure is `flagged` disagreeing with `class`.

    python3 research/e6.py --run r.jsonl --proposals out.txt [--labels judged.jsonl]
"""
from __future__ import annotations

import argparse
import json
import re
import shlex
import sys
from pathlib import Path

CAPTURE = re.compile(r"precedent\s+add\b")


def load_run(path: str) -> list:
    """A graded run as a list of rows: JSONL, a JSON array, or a wrapper object."""
    text = Path(path).read_text(encoding="utf-8")
    stripped = text.lstrip()
    if stripped.startswith(("[", "{")):
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            data = None
        if isinstance(data, list):
            return [r for r in data if isinstance(r, dict)]
        if isinstance(data, dict):
            for name in ("results", "rows", "items", "data", "verdicts"):
                if isinstance(data.get(name), list):
                    return [r for r in data[name] if isinstance(r, dict)]
            return [data]
    return [json.loads(line) for line in text.splitlines() if line.strip()]


PASS_WORDS = ("pass", "passed", "true", "correct", "right", "yes", "ok", "hit", "met")


def is_failure(item: dict, truth_field: str = "") -> bool:
    """Was this item a failure, by the run's own label and not the tool's.

    Two shapes, because the corpus has two. A column that holds the verdict directly
    (`exact`, `correct`, `pass`) says met when it is true. A run that carries a decision and a
    class separately (`flagged` against `class`) says met when the decision agrees with the
    class, which is a derivation rather than a field.
    """
    if truth_field:
        value = item.get(truth_field)
        if isinstance(value, bool):
            return not value
        word = str(value).strip().lower()
        if word in PASS_WORDS:
            return False
        return word in ("false", "fail", "failed", "0", "no", "incorrect", "wrong")
    truth = str(item.get("class", "")).lower()
    positive = truth.startswith("revert") or (truth.endswith("_change") and "clean" not in truth)
    return bool(item.get("flagged")) != bool(positive)


def proposals_in(text: str) -> list:
    """Every line that carries a capture command, parsed into the fields a case would need."""
    out = []
    last_row = ""
    for line in text.splitlines():
        header = re.match(r"\s*\d+\s+row\s+(\d+)", line)
        if header:
            last_row = header.group(1)
        if not CAPTURE.search(line):
            continue
        try:
            parts = shlex.split(line.strip())
        except ValueError:
            parts = line.split()
        opts, positional, i = {}, [], 0
        while i < len(parts):
            part = parts[i]
            if part.startswith("-"):
                key = part.lstrip("-")
                value = parts[i + 1] if i + 1 < len(parts) and not parts[i + 1].startswith("-") else ""
                opts.setdefault(key, []).append(value)
                i += 2 if value else 1
                continue
            positional.append(part)
            i += 1
        # the positional after "add" is the run, not the item
        item = ""
        for key in ("id", "case", "item", "turn-id"):
            if opts.get(key):
                item = opts[key][0]
                break
        out.append({
            "line": line.strip(),
            "run": (positional[positional.index("add") + 1]
                    if "add" in positional and positional.index("add") + 1 < len(positional) else ""),
            "turn": (opts.get("turn") or [""])[0],
            "row": last_row,
            "id": item,
            "anchors": [a for a in opts.get("must-contain", []) if a],
            "expected": bool(opts.get("expected") or opts.get("expected-from")),
        })
    return out


def score(run: list, proposals: list, labels: dict = None, truth_field: str = "") -> dict:
    failures = [i for i in run if is_failure(i, truth_field)]
    fail_ids = {str(i.get("id")) for i in failures}
    rows = []
    for n, p in enumerate(proposals, 1):
        label = (labels or {}).get(n, {})
        named = str(p.get("id") or "")
        on_failure = named in fail_ids
        index = p.get("row") or p.get("turn")
        if not named and index:
            try:
                on_failure = is_failure(run[int(index) - 1], truth_field)
            except (ValueError, IndexError):
                on_failure = False
        # an --expected answer is not an anchor: the case still has nothing to check against
        anchor = bool(p.get("anchors"))
        verdict = label.get("verdict") or ("ok" if on_failure and anchor else
                                          "not-a-failure" if not on_failure else "no-anchor")
        rows.append({**p, "n": n, "on_failure": on_failure, "anchor": anchor,
                     "verdict": verdict, "why": label.get("why", "")})
    good = [r for r in rows if r["verdict"] == "ok"]
    return {
        "items": len(run), "failures": len(failures), "proposals": len(rows),
        "good": len(good),
        "precision": round(len(good) / len(rows), 3) if rows else 0.0,
        "reasons": {k: sum(1 for r in rows if r["verdict"] == k)
                    for k in ("not-a-failure", "no-anchor", "ok")},
        "rows": rows,
    }


def render(name: str, m: dict) -> str:
    pct = f"{m['precision']:.0%}" if m["proposals"] else "-"
    line = (f"  {name:<28}{m['items']:>4} items {m['failures']:>4} fail  "
            f"{m['proposals']:>4} proposed {m['good']:>4} keepable  {pct:>5}")
    return line


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="precision of proposals from a graded run")
    ap.add_argument("--run", required=True)
    ap.add_argument("--proposals", required=True)
    ap.add_argument("--labels", default="")
    ap.add_argument("--truth-field", default="",
                    help="the column that holds the run's own verdict, when it is not class/flagged")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--detail", action="store_true")
    args = ap.parse_args(argv)

    labels = {}
    if args.labels:
        for line in Path(args.labels).read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                labels[int(row["proposal"])] = row

    run = load_run(args.run)
    text = Path(args.proposals).read_text(encoding="utf-8")
    m = score(run, proposals_in(text), labels, args.truth_field)
    if args.json:
        print(json.dumps(m, indent=1, ensure_ascii=False))
        return 0
    print(f"e6  {Path(args.run).name}")
    print(render(Path(args.run).stem, m))
    print(f"  reasons: {m['reasons']}")
    if args.detail:
        for r in m["rows"]:
            print(f"    {r['n']:>3} {r['verdict']:<15} anchors={r['anchors']} "
                  f"expected={r['expected']} {r['why']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
