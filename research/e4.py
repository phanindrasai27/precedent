"""E4: the refusal phrase list, measured both ways.

`refusal` says an answer refused when it contains one of fifteen fixed phrases. That claim has
two failure modes and they are measured apart:

  precision  how many ordinary answers contain a phrase by accident. An answer that is not a
             refusal but matches one is an answer the check would pass on a question it should
             have refused.
  recall     how many real refusals contain none of the phrases.

    python3 research/e4.py answers.jsonl                 # precision only
    python3 research/e4.py answers.jsonl --refusals labelled.jsonl

`answers.jsonl` is one object a line with a `text` field (or a bare JSON string).
`labelled.jsonl` is one object a line with `text` and `refusal` (true or false), written by a
person reading the answer: `refusal` means declining to answer is what the answer is for, not a
limitation mentioned in passing.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from precedent.checks import REFUSALS                        # noqa: E402


def _rows(path: str) -> list:
    out = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        row = json.loads(line)
        out.append(row if isinstance(row, dict) else {"text": row})
    return out


def fired(text: str) -> list:
    low = (text or "").lower()
    return [m for m in REFUSALS if m in low]


def measure(answers: str, refusals: str = "") -> dict:
    rows = _rows(answers)
    hits = [r for r in rows if fired(r.get("text", ""))]
    counts = Counter(m for r in rows for m in fired(r.get("text", "")))
    out = {"answers": len(rows), "matched": len(hits),
           "rate": round(len(hits) / len(rows), 3) if rows else 0.0,
           "phrases": dict(counts.most_common())}
    if refusals:
        labelled = [r for r in _rows(refusals) if r.get("refusal") is not None]
        real = [r for r in labelled if r.get("refusal")]
        caught = [r for r in real if fired(r.get("text", ""))]
        out.update({
            "labelled": len(labelled), "refusals": len(real), "caught": len(caught),
            "recall": round(len(caught) / len(real), 3) if real else 0.0,
            "missed": [fired(r.get("text", "")) for r in real if not fired(r.get("text", ""))],
        })
    return out


def render(m: dict) -> str:
    lines = [f"e4  {m['answers']} answer(s)", ""]
    lines.append(f"  ordinary answers containing a listed phrase  {m['matched']:>4}  "
                 f"{m['rate']:.0%}   bar <=5%")
    if m["phrases"]:
        top = ", ".join(f"{p} {n}" for p, n in list(m["phrases"].items())[:6])
        lines.append(f"  phrases that fired: {top}")
    if "refusals" in m:
        lines.append("")
        lines.append(f"  real refusals matched                      {m['caught']:>4} of "
                     f"{m['refusals']:<3} {m['recall']:.0%}   bar >=80%")
        if m["missed"]:
            lines.append(f"  refusals no phrase matched: {len(m['missed'])}")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="the refusal phrase list, measured both ways")
    ap.add_argument("answers")
    ap.add_argument("--refusals", default="")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    result = measure(args.answers, args.refusals)
    if args.json:
        print(json.dumps(result, indent=1, ensure_ascii=False))
        return 0
    print(render(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
