#!/usr/bin/env python3
"""A second notes agent, built differently on purpose.

This is not the agent the cases were captured on. It exists to answer one question: do the
captured cases say anything about an agent they were not built from?

Where `notes_agent.py` indexes whole notes with BM25 and then picks the best sentence out of
the winning note, this one indexes sentences, scores each by how much of the question it
covers weighted by how rare those words are, and answers with the single best sentence in the
corpus. No shared scoring code: the only thing it borrows is the tokenizer.

    python3 examples/other_agent.py --notes examples/imported --question "..."
    python3 examples/other_agent.py --notes examples/imported --json   # question on stdin
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from precedent import text as T  # noqa: E402


def sentences_of(folder: str) -> list:
    out = []
    for path in sorted(Path(folder).glob("*.md")):
        body = path.read_text(encoding="utf-8")
        title = ""
        lines = body.splitlines()
        while lines and (not lines[0].strip() or lines[0].startswith("#")):
            if lines[0].startswith("#"):
                title = lines[0].lstrip("#").strip()
            lines.pop(0)
        for sentence in T.sentences("\n".join(lines).strip()):
            out.append({"sentence": sentence, "source": path.name, "title": title})
    return out


def score(question: str, sentences: list) -> list:
    """Query-term coverage weighted by rarity, with a length penalty.

    Not BM25: no term frequency saturation, no document-length normalisation against an
    average, and it scores a sentence rather than a note.
    """
    q = list(dict.fromkeys(T.terms(question)))
    if not q:
        return []
    df = {term: sum(1 for s in sentences if term in T.term_set(s["sentence"])) for term in q}
    total = len(sentences)
    scored = []
    for s in sentences:
        terms = T.term_set(s["sentence"])
        hits = [t for t in q if t in terms]
        if not hits:
            continue
        weight = sum(math.log(1 + total / (1 + df[t])) for t in hits)
        length_penalty = 1.0 / (1.0 + 0.02 * max(0, len(terms) - 12))
        scored.append((weight * length_penalty, len(hits), s))
    scored.sort(key=lambda row: (-row[0], -row[1]))
    return scored


def answer(question: str, folder: str) -> dict:
    sentences = sentences_of(folder)
    ranked = score(question, sentences)
    if not ranked or ranked[0][1] < 2:
        return {"answer": "I cannot find anything in these notes that answers that.",
                "used": [s["source"] for _, _, s in ranked[:3]],
                "evidence": [{"id": str(i + 1), "source": s["source"], "text": s["sentence"]}
                             for i, (_, _, s) in enumerate(ranked[:3])]}
    best_score, hits, best = ranked[0]
    evidence = [{"id": str(i + 1), "source": s["source"], "text": s["sentence"]}
                for i, (_, _, s) in enumerate(ranked[:3])]
    return {"answer": f"{best['sentence']} [1]", "used": [e["source"] for e in evidence],
            "evidence": evidence}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="answer a question from a folder of notes")
    parser.add_argument("--notes", required=True)
    parser.add_argument("--question", default="")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    question = args.question or sys.stdin.read().strip()
    if not question:
        print("no question", file=sys.stderr)
        return 2
    result = answer(question, args.notes)
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        print(result["answer"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
