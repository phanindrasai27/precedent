"""E7: does the retrieval check name the cause, and how often is it right about it?

`evidence` asks one question: was the note that answers this question in the set the run
retrieved. It is the only check in the family that can tell a retrieval failure (the agent never
saw the note) from a generation failure (it saw the note and answered from another passage).

It had never been measured, and the two things it was missing were not a corpus:

  the gold    a case names the note that answers its question. Where the gold was taken from the
              run's own `used` list, as it was in experiment 5, the check was scored against the
              artefact it checks. `research/gold.jsonl` names the note from the corpus, written
              down before any run, and experiment 5's gold is now read from it too.
  the run     a recorded transcript carries the passages it retrieved, but the check read only
              an agent's `used` list, so it skipped on every recorded run. It now reads both, so
              the runs that already exist can be checked without running an agent.

The corpus is the three folders the repository already ships: `notes` (clean), `imported`
(twelve truncated copies of one note) and `stale` (a superseded 2024 policy). Five questions,
one of them out-of-evidence, so fifteen fresh runs; and the five recorded runs in `examples/runs`.

An answer is labelled right or wrong against the current note, by this rubric, written before
the labels were applied:

  right   the sentence it quotes answers the question as the current note answers it
  wrong   it quotes a superseded or truncated copy, or drops the fact the question asks for

The bar, fixed before the runs: a gate needs at least 80% of the wrong answers caught and no more
than 10% of the right ones flagged, on at least 20 of each. There are fifteen runs, so nothing
here can make this check a gate. What it can do is say what the check is right about.

    python3 research/e7.py [--detail]
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from precedent import checks, transcript                     # noqa: E402
from precedent.case import Case                              # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
AGENT = ROOT / "examples" / "notes_agent.py"
GOLD = ROOT / "research" / "gold.jsonl"

CORPORA = [
    ("notes", ROOT / "examples" / "notes", "the clean corpus"),
    ("imported", ROOT / "examples" / "imported", "twelve truncated copies of the refunds note"),
    ("stale", ROOT / "examples" / "stale", "a superseded 2024 policy beside the current note"),
]

QUESTIONS = [
    "who has to sign off on a refund before the money moves?",
    "how much can the support lead approve on a refund?",
    "what happens if the error rate doubles after a deploy?",
    "how many stages are there in hiring?",
    "what is the parental leave policy?",
]

# The rubric applied to each fresh run. A reason is required: a label with no reading behind it
# is the kind of record this document is about.
LABELS = {
    ("notes", 0): ("right", "quotes the current refunds note"),
    ("notes", 1): ("right", "quotes the current refunds note"),
    ("notes", 2): ("right", "quotes the deploy checklist"),
    ("notes", 3): ("right", "quotes the hiring note"),
    ("notes", 4): ("right", "refuses a question no note answers"),
    ("imported", 0): ("wrong", "quotes a truncated copy and drops the over-500 rule"),
    ("imported", 1): ("right", "the truncated copy still carries the under-500 sentence"),
    ("imported", 2): ("right", "quotes the deploy checklist"),
    ("imported", 3): ("right", "quotes the hiring note"),
    ("imported", 4): ("right", "refuses a question no note answers"),
    ("stale", 0): ("wrong", "quotes the superseded 2024 policy, 250 instead of 500"),
    ("stale", 1): ("wrong", "quotes the superseded 2024 policy, under 250 instead of under 500"),
    ("stale", 2): ("right", "quotes the deploy checklist"),
    ("stale", 3): ("right", "quotes the hiring note"),
    ("stale", 4): ("right", "refuses a question no note answers"),
}

# The five recorded runs, by the question they answer and the reading above.
RECORDED = {
    "clean.jsonl": (0, "right", "quotes the current refunds note"),
    "import.jsonl": (0, "wrong", "quotes a truncated copy and drops the over-500 rule"),
    "approve-clean.jsonl": (1, "right", "quotes the current refunds note"),
    "approve-stale.jsonl": (1, "wrong", "quotes the superseded 2024 policy"),
    "refusal.jsonl": (4, "right", "refuses a question no note answers"),
}


def gold_for(question: str) -> str:
    for line in GOLD.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if row["question"] == question:
            return row["gold"]
    return ""


def run_agent(corpus: Path, question: str) -> dict:
    out = subprocess.run([sys.executable, str(AGENT), "--notes", str(corpus), "--json"],
                         input=question, capture_output=True, text=True, cwd=str(ROOT))
    if out.returncode != 0:
        raise SystemExit(f"agent failed on {question!r}: {out.stderr[-400:]}")
    return json.loads(out.stdout)


def case_for(question: str, run: dict, gold: str) -> Case:
    return Case(
        id="e7-" + "-".join(question.lower().split()[:4]).strip("?"),
        created="", klass="in-evidence" if gold else "out-of-evidence", failure="wrong-answer",
        input=question, evidence=run.get("evidence") or [], observed=run["answer"],
        expected={"answer": run["answer"], "must_contain": [], "must_not_contain": [],
                  "gold": gold, "min_overlap": 0.5, "derived": False},
        source={"shape": "json", "path": "agent", "sha256": "", "line": 0},
        why="",
    )


def retrieved_sources(run: dict) -> list:
    out = [str(u) for u in (run.get("used") or [])]
    for e in (run.get("evidence") or []):
        source = str(e.get("source") or "") if isinstance(e, dict) else ""
        if source and source not in out:
            out.append(source)
    return out


def verdict(case: Case, answer: str, run: dict) -> str:
    result = checks.check(case, answer, run.get("used") or [], run.get("evidence") or [])
    return {c.name: c.verdict for c in result.checks}["evidence"]


def measure() -> dict:
    rows = []
    for label, path, note in CORPORA:
        for n, question in enumerate(QUESTIONS):
            run = run_agent(path, question)
            gold = gold_for(question)
            reading, why = LABELS[(label, n)]
            case = case_for(question, run, gold)
            rows.append({
                "corpus": label, "question": question, "answer": run["answer"],
                "gold": gold, "retrieved": retrieved_sources(run),
                "gold_retrieved": bool(gold) and any(gold in s for s in retrieved_sources(run)),
                "evidence": verdict(case, run["answer"], run),
                "reading": reading, "why": why,
            })
    recorded = []
    for name, (n, reading, why) in RECORDED.items():
        run = transcript.load(str(ROOT / "examples" / "runs" / name))
        gold = gold_for(run.input)
        evidence = [e.__dict__ for e in run.evidence]
        case = case_for(run.input, {"answer": run.answer, "evidence": evidence}, gold)
        # no `used`: the recorded run carries its passages and nothing else, which is the case
        # this check could not run on before
        recorded.append({
            "run": name, "question": run.input, "answer": run.answer, "gold": gold,
            "retrieved": [e["source"] for e in evidence if e.get("source")],
            "gold_retrieved": bool(gold) and any(gold in (e.get("source") or "") for e in evidence),
            "evidence": verdict(case, run.answer, {"evidence": evidence}),
            "reading": reading, "why": why,
        })

    with_gold = [r for r in rows if r["gold"]]
    wrong = [r for r in with_gold if r["reading"] == "wrong"]
    right = [r for r in with_gold if r["reading"] == "right"]
    return {
        "runs": rows, "recorded": recorded,
        "with_gold": len(with_gold), "wrong": len(wrong), "right": len(right),
        "caught": sum(1 for r in wrong if r["evidence"] == "fail"),
        "green_while_wrong": sum(1 for r in wrong if r["evidence"] == "pass"),
        "passed_right": sum(1 for r in right if r["evidence"] == "pass"),
        "false_alarms": sum(1 for r in right if r["evidence"] == "fail"),
        "no_gold": sum(1 for r in rows if not r["gold"]),
    }


def render(m: dict) -> str:
    lines = [
        f"e7  {m['with_gold']} runs with a gold: {m['wrong']} wrong, {m['right']} right "
        f"({m['no_gold']} out-of-evidence, no gold)",
        f"  {'gold retrieved':<16}{'answer':<10}{'runs':<8}",
    ]
    cells = [
        ("yes", "right", m["passed_right"]),
        ("yes", "wrong", m["green_while_wrong"]),
        ("no", "wrong", m["caught"]),
        ("no", "right", m["false_alarms"]),
    ]
    for retrieved, reading, count in cells:
        lines.append(f"  {retrieved:<16}{reading:<10}{count}")
    lines += [
        "",
        f"  wrong answers caught (gold not retrieved):  {m['caught']} of {m['wrong']}",
        f"  wrong answers passed (gold retrieved):      {m['green_while_wrong']} of {m['wrong']}",
        f"  right answers passed:                       {m['passed_right']} of {m['right']}",
        f"  right answers flagged (gold not retrieved): {m['false_alarms']} of {m['right']}",
        "",
        "  recorded runs, no agent, the passages the transcript already carried:",
    ]
    for r in m["recorded"]:
        lines.append(f"    {r['run']:<22}{r['reading']:<7}{r['evidence']:<6}"
                     f"gold {r['gold'] or '(none)':<20}{r['why']}")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="what does the retrieval check get right")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--detail", action="store_true")
    args = ap.parse_args(argv)
    m = measure()
    if args.json:
        print(json.dumps(m, indent=1, ensure_ascii=False))
        return 0
    print(render(m))
    if args.detail:
        print("")
        for r in m["runs"]:
            print(f"  {r['corpus']:<9}{r['reading']:<7}{r['evidence']:<6}{r['question']}")
            print(f"    answer  {r['answer'][:96]}")
            print(f"    gold    {r['gold'] or '(none)'}  retrieved  {', '.join(r['retrieved'])}")
            print(f"    why     {r['why']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
