"""E3: the two halves of `support`, measured separately.

`support` says a sentence is in the passage it cites when two things hold: at least half of its
words are in the passage, and every number in it is there too. Those two rules fail in
different ways and are worth different amounts, so this script reports them apart.

The corpus is two texts that state the same facts and were written by different people: a
Wikipedia article and its Simple English counterpart, which is a separate article written
independently. A sentence from the simple article tested against the standard article's text is
a faithful paraphrase that nobody wrote for this check.

The passage is the whole standard article, which is generous: coverage is measured against
everything, not against one paragraph, so a low rate here is not an artefact of a narrow
passage.

    {"topic", "passage", "simple"} per line.

Three controls are generated from the passage itself, mechanically, so the check is given every
chance to fail where it should:

    verbatim        a sentence copied out of the passage        must pass
    number changed  the same sentence with one number altered   must fail
    flipped         the same sentence with over/under, more/less, before/after and their
                    kind swapped                                must fail if this reads meaning

    python3 research/e3.py articles.jsonl [--detail]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from precedent import text as T                             # noqa: E402

PAIRS = (("over", "under"), ("more", "less"), ("before", "after"), ("increase", "decrease"),
         ("higher", "lower"), ("above", "below"), ("maximum", "minimum"), ("rise", "fall"),
         ("allowed", "forbidden"), ("always", "never"), ("include", "exclude"),
         ("grows", "shrinks"), ("most", "least"))

MIN_WORDS = 8
PER_ARTICLE = 40
CONTROL_SCAN = 200


def _long_sentences(text: str) -> list:
    return [s for s in T.sentences(text) if len(T.terms(T.CITATION.sub(" ", s))) >= MIN_WORDS]


def _change_number(sentence: str, passage: str):
    """A number the passage does not already contain somewhere else.

    Without that check the control is broken rather than the check: changing 1960 to 1961 in
    an article that also says 1961 somewhere leaves the number rule satisfied, and counting
    that as a miss measures the article, not the check.
    """
    for match in T.NUMBER.finditer(sentence):
        raw = match.group(0)
        digits = re.sub(r"\D", "", raw)
        if not digits:
            continue
        new = str(int(digits) + 1)
        if new in passage:
            continue
        return sentence[:match.start()] + new + sentence[match.end():], raw, new
    return None, "", ""


def _flip(sentence: str):
    low = sentence.lower()
    for a, b in PAIRS:
        for one, other in ((a, b), (b, a)):
            if re.search(rf"\b{one}\b", low):
                return re.sub(rf"\b{one}\b", other, sentence, count=1, flags=re.I), one, other
    return None, "", ""


def measure(path: str) -> dict:
    rows = [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]
    out = {"articles": len(rows), "verbatim": [0, 0], "paraphrase": [0, 0],
           "number": [0, 0], "flip": [0, 0], "detail": []}

    for row in rows:
        passage = row["passage"]
        verbatim = _long_sentences(passage)[:PER_ARTICLE]
        paraphrase = _long_sentences(row["simple"])[:PER_ARTICLE]
        got = {"topic": row["topic"], "verbatim": 0, "paraphrase": 0, "number": 0, "flip": 0,
               "verbatim_n": len(verbatim), "paraphrase_n": len(paraphrase), "number_n": 0,
               "flip_n": 0, "coverage": 0.0}

        for sentence in verbatim:
            got["verbatim"] += 1 if T.supported(sentence, passage) else 0
        cov = [T.coverage(s, passage) for s in paraphrase]
        got["coverage"] = round(sum(cov) / len(cov), 3) if cov else 0.0
        for sentence in paraphrase:
            got["paraphrase"] += 1 if T.supported(sentence, passage) else 0

        for sentence in _long_sentences(passage)[:CONTROL_SCAN]:
            broken, old, new = _change_number(sentence, passage)
            if not broken:
                continue
            got["number_n"] += 1
            got["number"] += 1 if not T.supported(broken, passage) else 0
            flipped, a, b = _flip(sentence)
            if not flipped:
                continue
            got["flip_n"] += 1
            got["flip"] += 1 if not T.supported(flipped, passage) else 0

        for key in ("verbatim", "paraphrase", "number", "flip"):
            out[key][0] += got[key]
        out["verbatim"][1] += got["verbatim_n"]
        out["paraphrase"][1] += got["paraphrase_n"]
        out["number"][1] += got["number_n"]
        out["flip"][1] += got["flip_n"]
        out["detail"].append(got)
    return out


def render(m: dict) -> str:
    def line(label, pair, bar):
        got, of = pair
        rate = f"{got / of:.0%}" if of else "-"
        return f"  {label:<44}{got:>4} of {of:<4} {rate:>5}   bar {bar}"

    lines = [f"e3  {m['articles']} article pair(s)", ""]
    lines.append(line("verbatim sentence passes (must)", m["verbatim"], "100%"))
    lines.append(line("paraphrase passes (should)", m["paraphrase"], ">=90%"))
    lines.append(line("changed number caught", m["number"], "100%"))
    lines.append(line("flipped meaning caught", m["flip"], ">=80%"))
    if m["detail"]:
        lines.append("")
        lines.append("  mean word coverage of the paraphrase sentences against the whole article:")
        for row in m["detail"]:
            lines.append(f"    {row['topic']:<16} {row['coverage']:.0%}  "
                         f"(pass {row['paraphrase']} of {row['paraphrase_n']})")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="the two halves of the support check")
    ap.add_argument("articles")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--detail", action="store_true")
    args = ap.parse_args(argv)
    result = measure(args.articles)
    if args.json:
        print(json.dumps(result, indent=1, ensure_ascii=False))
        return 0
    print(render(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
