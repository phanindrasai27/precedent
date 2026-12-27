"""E5: when something real changes underneath a passing case, does the harness notice?

The harness's job is not to judge a new answer. It is to notice that an answer which used to
rest on the source no longer does. This measures that job, one kind of regression at a time,
because one number would hide the point: which regressions it is blind to.

Method. Cases are captured from a clean run of the notes agent and must be green on it, or they
are not cases. Then the corpus is edited, the agent is run again on the same questions, and each
case is checked against the new run. The agent is extractive, so every change in its answer comes
from the corpus edit and nothing else.

Two folders are used, and the difference between them is the second experiment:

  imported   the demo folder: the real notes plus twelve stale truncated copies of one of them
  notes      the same notes with no stale copies, so the answer tracks the source faithfully

The first says whether the harness notices a regression. The second says what it does when the
source legitimately changes and the agent answers correctly about the new source, which is the
false-alarm question a corpus that changes under the tool will ask.

Each kind is declared in advance as a regression a keyless check can see, one it cannot, or one
that changes nothing. A kind that turns every case red and a kind that turns none red are both
suspicious, and the controls are what tell them apart.

The `moved` column is not a verdict. It is a diagnostic computed from what the case already
holds: whether the passage the case was built on is still the passage in the run, compared as
text. It is here to answer whether the record can tell a stale case from a broken agent without
new data.

    python3 research/e5.py [--detail]
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from precedent import checks, text as T                     # noqa: E402
from precedent.checks import REFUSALS                        # noqa: E402
from precedent.case import Case                             # noqa: E402
from research.e7 import gold_for                             # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
AGENT = ROOT / "examples" / "notes_agent.py"

CORPORA = [
    ("imported", ROOT / "examples" / "imported", True,
     "the demo folder: real notes plus twelve stale truncated copies"),
    ("notes", ROOT / "examples" / "notes", False,
     "the same notes with no stale copies: the answer tracks the source"),
]

QUESTIONS = [
    "who has to sign off on a refund before the money moves?",
    "how much can the support lead approve on a refund?",
    "what happens if the error rate doubles after a deploy?",
    "how many stages are there in hiring?",
]


def run_agent(notes: Path, question: str, dedupe: bool) -> dict:
    cmd = [sys.executable, str(AGENT), "--notes", str(notes), "--json"]
    if dedupe:
        cmd.insert(-1, "--dedupe")
    out = subprocess.run(cmd, input=question, capture_output=True, text=True, cwd=str(ROOT))
    if out.returncode != 0:
        raise SystemExit(f"agent failed on {question!r}: {out.stderr[-400:]}")
    return json.loads(out.stdout)


def is_refusal(answer: str) -> bool:
    return any(m in (answer or "").lower() for m in REFUSALS)


def split_answered(runs: dict) -> tuple:
    """(kept, dropped): a case is only a case if the agent answered the question.

    A refusal recorded as the expectation passes by construction, because the checks that could
    fail have nothing to work on: that is experiment 1's circularity moved into the capture step.
    A rule that only ever fires on one corpus stops firing the moment the corpus changes, so it
    lives here where a fabricated refusal can be put in front of it.
    """
    dropped = [{"question": q, "why": "the agent refused it, so it is a failure case, not a "
                                      "passing one"}
               for q, run in runs.items() if is_refusal(run.get("answer", ""))]
    gone = {d["question"] for d in dropped}
    return {q: run for q, run in runs.items() if q not in gone}, dropped


def facts_of(answer: str) -> list:
    """The facts a person would name: the numbers, and the names that are not just a capital
    letter at the start of a sentence."""
    out = []
    for n in T.numbers(T.CITATION.sub(" ", answer)) + T.word_numbers(answer):
        if n not in out:
            out.append(n)
    for match in T.PROPER.finditer(answer):
        before = answer[:match.start()].rstrip()
        if not before or before[-1] in ".!?\n":
            continue
        word = match.group(0)
        if word.lower() not in T.STOP and word not in out:
            out.append(word)
    return out


# One answer is a rule with no number and no name in it ("roll back if the error rate doubles"),
# so nothing in it can be derived as a fact. A person names the fact the answer has to keep, which
# is what `precedent add --must-contain` is for; without it the case could only be checked by word
# overlap, and it used to pass because the citation's ordinal was read as its fact.
HAND_FACTS = {"what happens if the error rate doubles after a deploy?": ["doubles"]}


def case_for(question: str, run: dict) -> Case:
    # The gold is the note the corpus says answers the question, not the first note this run
    # happened to use. Taking it from the run scored `evidence` against the artefact it checks,
    # which is the circularity experiment 1 rejects (docs/research.md, experiment 7).
    gold = gold_for(question)
    return Case(
        id="e5-" + "-".join(re.findall(r"[a-z0-9]+", question.lower())[:4]),
        created="", klass="in-evidence", failure="wrong-answer",
        input=question, evidence=run["evidence"], observed=run["answer"],
        expected={"answer": run["answer"],
                  "must_contain": HAND_FACTS.get(question) or facts_of(run["answer"]),
                  "must_not_contain": [], "gold": gold, "min_overlap": 0.5, "derived": True},
        source={"shape": "json", "path": "agent", "sha256": "", "line": 0},
        why="captured from a clean run",
    )


def source_moved(case: Case, run: dict) -> bool:
    """Whether the passage the case was built on is still the passage in the run.

    Nothing new is recorded for this: the case keeps the text it was built on, and the run
    carries the text now. Comparing them is enough to say the source moved, and says nothing
    about whether the agent got worse.
    """
    gold = case.expected.get("gold") or ""
    stored = next((e.get("text", "") for e in case.evidence if e.get("source") == gold), None)
    now = next((e.get("text", "") for e in run.get("evidence", []) if e.get("source") == gold), None)
    if stored is None:
        return False
    if now is None:
        return True
    return stored.strip() != now.strip()


# --- the regressions, each a function over a copy of the corpus -----------------------------

def passage_removed(notes: Path):
    (notes / "refunds.md").unlink()


def number_changed(notes: Path):
    path = notes / "refunds.md"
    path.write_text(path.read_text().replace("500", "700"))


def support_edited(notes: Path):
    path = notes / "refunds.md"
    body = re.sub(r"Refunds over 500 need finance sign-off before the money moves\.",
                  "Refund approvals are handled by the finance team.", path.read_text())
    path.write_text(body)


def doc_replaced(notes: Path):
    """The note is superseded: a new file takes over and the old copy stays."""
    old = notes / "refunds.md"
    (notes / "refunds-2026.md").write_text(old.read_text().replace("500", "750"))


def cosmetic(notes: Path):
    (notes / "plant-watering.md").write_text(
        "# Plant watering\nThe ficus wants water when the top inch of soil is dry.\n")
    path = notes / "hiring.md"
    path.write_text(path.read_text().replace("Two stages", "Two stages "))


def meaning_flipped(notes: Path):
    """Every string the case checks is still there. Only the rule is inverted."""
    path = notes / "refunds.md"
    path.write_text(re.sub(r"\bover\b", "under", path.read_text(), count=1))


KINDS = [
    ("passage-removed", passage_removed, "refunds.md", "see",
     "the cited note is gone, so the agent answers from whatever is left"),
    ("number-changed", number_changed, "refunds.md", "see",
     "the figure moves; on a faithful reader this is a legitimate update"),
    ("support-edited", support_edited, "refunds.md", "see",
     "the sentence that supported the answer is replaced"),
    ("doc-replaced", doc_replaced, "refunds.md", "blind",
     "a superseded copy still answers the question"),
    ("meaning-flipped", meaning_flipped, "refunds.md", "blind",
     "every string survives, the rule inverts"),
    ("cosmetic", cosmetic, "hiring.md", "nothing",
     "an unrelated note is added and a typo is fixed"),
]


def measure_corpus(label: str, corpus: Path, dedupe: bool) -> dict:
    all_runs = {q: run_agent(corpus, q, dedupe) for q in QUESTIONS}
    baseline_runs, dropped = split_answered(all_runs)
    kept = list(baseline_runs)
    cases = {q: case_for(q, baseline_runs[q]) for q in kept}

    baseline = {}
    for q, case in cases.items():
        result = checks.check(case, baseline_runs[q]["answer"], baseline_runs[q]["used"],
                              baseline_runs[q]["evidence"])
        baseline[q] = {"verdict": result.verdict,
                       "failing": [c.name for c in result.failing()]}

    rows = []
    for name, edit, touched, predicted, why in KINDS:
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "notes"
            shutil.copytree(corpus, copy)
            edit(copy)
            red, fired, moved, detail = [], {}, [], []
            affected = [q for q in cases if touched in baseline_runs[q].get("used", [])]
            for q, case in cases.items():
                run = run_agent(copy, q, dedupe)
                result = checks.check(case, run["answer"], run["used"], run["evidence"])
                if q in affected and source_moved(case, run):
                    moved.append(q)
                if result.verdict == "fail":
                    red.append(q)
                    for c in result.failing():
                        fired[c.name] = fired.get(c.name, 0) + 1
                detail.append({"question": q, "verdict": result.verdict,
                               "failing": [c.name for c in result.failing()],
                               "answer": run["answer"]})
            rows.append({"kind": name, "predicted": predicted, "why": why, "touched": touched,
                         "affected": len(affected),
                         "caught": len([q for q in red if q in affected]),
                         "unaffected": len(cases) - len(affected),
                         "false_alarms": len([q for q in red if q not in affected]),
                         "moved": len(moved), "fired": fired, "detail": detail})
    return {"label": label, "note": "", "baseline": baseline, "rows": rows,
            "dropped": dropped, "questions": len(kept)}


def measure() -> dict:
    out = []
    for label, path, dedupe, note in CORPORA:
        got = measure_corpus(label, path, dedupe)
        got["note"] = note
        out.append(got)
    return {"corpora": out, "cases": len(out[0]["baseline"]) if out else 0}


def render(m: dict) -> str:
    lines = []
    for corpus in m["corpora"]:
        green = sum(1 for v in corpus["baseline"].values() if v["verdict"] == "pass")
        lines.append(f"e5  {corpus['label']}: {m['cases']} case(s), baseline green "
                     f"{green} of {m['cases']}  ({corpus['note']})")
        for d in corpus["dropped"]:
            lines.append(f"  dropped: {d['question']}  ({d['why']})")
        lines.append(f"  {'regression':<17}{'said before':<12}{'caught':<10}"
                     f"{'false alarms':<14}{'source moved':<14}checks that fired")
        for row in corpus["rows"]:
            fired = ", ".join(f"{k} {v}" for k, v in sorted(row["fired"].items())) or "-"
            caught = f"{row['caught']} of {row['affected']}"
            fa = f"{row['false_alarms']} of {row['unaffected']}"
            moved = f"{row['moved']} of {row['affected']}"
            lines.append(f"  {row['kind']:<17}{row['predicted']:<12}{caught:<10}{fa:<14}"
                         f"{moved:<14}{fired}")
        lines.append("")
    return "\n".join(lines).rstrip()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="does the harness notice a change underneath a case")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--detail", action="store_true")
    args = ap.parse_args(argv)
    result = measure()
    if args.json:
        print(json.dumps(result, indent=1, ensure_ascii=False))
        return 0
    print(render(result))
    if args.detail:
        for corpus in result["corpora"]:
            print("")
            print(f"  --- {corpus['label']}")
            for row in corpus["rows"]:
                print(f"  {row['kind']} ({row['predicted']}): {row['why']}")
                for d in row["detail"]:
                    print(f"    {d['verdict']:<5} {','.join(d['failing']) or '-':<24} "
                          f"{d['answer'][:78]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
