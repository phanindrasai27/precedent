#!/usr/bin/env python3
"""A small notes agent, the kind of thing a person already has.

It reads a folder of Markdown notes, retrieves the three notes closest to the question with
BM25, answers with the one sentence that matches best, and cites the passage it used as
[n]. No model, no key, no network: the answer is extractive, so every sentence it prints is
a sentence from a note.

It writes the run as a transcript, which is the only thing `precedent` needs:

    python3 examples/notes_agent.py --notes examples/notes --question "..." --trace run.jsonl

`--dedupe` collapses notes that are near-identical copies of each other, keeping the fuller
copy. That is the fix for the failure this demo captures, and it is one flag so the case can
be seen going red and then green.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from precedent import text as T  # noqa: E402

K1, B = 1.5, 0.75
TOP_K = 3


def read_notes(folder: str) -> list:
    notes = []
    for path in sorted(Path(folder).glob("*.md")):
        raw = path.read_text(encoding="utf-8")
        lines = raw.splitlines()
        title = ""
        while lines and (not lines[0].strip() or lines[0].startswith("#")):
            if lines[0].startswith("#"):
                title = lines[0].lstrip("#").strip()
            lines.pop(0)
        notes.append({"path": path.name, "title": title, "body": "\n".join(lines).strip()})
    return notes


def dedupe(notes: list, threshold: float = 0.8) -> list:
    """Keep the fuller copy of a set of near-identical notes.

    An import that writes a truncated copy of a note next to the real one leaves both, and
    the short copy wins on length normalisation while missing the detail that mattered.
    """
    kept: list = []
    for note in sorted(notes, key=lambda n: (-len(T.terms(n["body"])), n["path"])):
        mine = T.term_set(note["title"] + " " + note["body"])
        if any(
            (lambda inter, union: union and inter / union >= threshold)(
                len(mine & T.term_set(k["title"] + " " + k["body"])),
                len(mine | T.term_set(k["title"] + " " + k["body"])),
            )
            for k in kept
        ):
            continue
        kept.append(note)
    return sorted(kept, key=lambda n: n["path"])


def bm25(question: str, notes: list) -> list:
    q = T.terms(question)
    docs = [T.terms(n["title"] + " " + n["body"]) for n in notes]
    if not docs:
        return []
    n_docs = len(docs)
    avg = sum(len(d) for d in docs) / n_docs
    df: dict = {}
    for doc in docs:
        for term in set(doc):
            df[term] = df.get(term, 0) + 1
    scored = []
    for note, doc in zip(notes, docs):
        score = 0.0
        for term in q:
            freq = doc.count(term)
            if not freq:
                continue
            idf = math.log(1 + (n_docs - df[term] + 0.5) / (df[term] + 0.5))
            score += idf * (freq * (K1 + 1)) / (freq + K1 * (1 - B + B * len(doc) / avg))
        scored.append((score, note))
    scored.sort(key=lambda pair: -pair[0])
    return scored


def best_sentence(title: str, body: str, question: str) -> tuple:
    """The sentence that matches the question best, and how many question terms it matched.

    The title counts as part of the note: it is where the subject is usually named, and a body
    of "Two stages: a work sample, then a conversation with the team." matches only one term of
    "how many stages are there in hiring?" on its own, so the note that answers the question was
    refused. The title is counted and never returned, because a title is not a sentence.
    """
    q = set(T.terms(question))
    from_title = set(T.terms(title)) & q
    best = None
    for sentence in T.sentences(body):
        hits = len((set(T.terms(sentence)) | from_title) & q)
        if best is None or hits > best[0]:
            best = (hits, sentence)
    return best if best else (0, "")


def answer(question: str, notes: list, dedupe_first: bool) -> dict:
    corpus = dedupe(notes) if dedupe_first else notes
    ranked = bm25(question, corpus)[:TOP_K]
    passages = []
    for rank, (score, note) in enumerate(ranked, 1):
        passages.append({"id": str(rank), "source": note["path"],
                         "score": round(score, 3), "text": note["body"]})
    if not passages:
        return {"answer": "I cannot find anything in these notes.", "used": [], "passages": []}
    hits, sentence = best_sentence(ranked[0][1]["title"], passages[0]["text"], question)
    if hits < 2:
        # nothing in the notes actually addresses the question: say so rather than quote
        # the closest sentence and let it look like an answer
        return {"answer": "I cannot find anything in these notes that answers that.",
                "used": [p["source"] for p in passages], "passages": passages}
    return {"answer": f"{sentence} [1]", "used": [p["source"] for p in passages], "passages": passages}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="answer a question from a folder of notes")
    parser.add_argument("--notes", required=True)
    parser.add_argument("--question", default="")
    parser.add_argument("--dedupe", action="store_true")
    parser.add_argument("--trace", default="")
    parser.add_argument("--json", action="store_true", help="print {answer, used} for `precedent check --agent`")
    args = parser.parse_args(argv)

    question = args.question or sys.stdin.read().strip()
    if not question:
        print("no question", file=sys.stderr)
        return 2

    result = answer(question, read_notes(args.notes), args.dedupe)

    if args.trace:
        rows = [
            {"role": "system", "content": "Answer from the notes you retrieve. Cite the passage you used as [n]."},
            {"role": "user", "content": question},
            {"role": "tool", "name": "search", "content": json.dumps(
                [{k: p[k] for k in ("id", "source", "text")} for p in result["passages"]], ensure_ascii=False)},
            {"role": "assistant", "content": result["answer"]},
        ]
        Path(args.trace).write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
                                    encoding="utf-8")

    if args.json:
        print(json.dumps({"answer": result["answer"], "used": result["used"],
                          "evidence": result["passages"]}, ensure_ascii=False))
    else:
        print(result["answer"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
