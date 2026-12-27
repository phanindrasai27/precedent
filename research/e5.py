"""E5: when something real changes underneath a passing case, does the harness notice?

The harness's job is not to judge a new answer. It is to notice that an answer which used to
rest on the source no longer does. This measures that job, one kind of regression at a time,
because one number would hide the whole point: which regressions it is blind to.

Method. Cases are captured from a clean run of the notes agent and must be green on it, or they
are not cases. Then the corpus is edited, the agent is run again on the same questions, and each
case is checked against the new run. The agent is extractive, so every change in its answer comes
from the corpus change and nothing else.

Each kind is declared in advance as either a regression a keyless check can see, or one it
cannot, and the prediction is written next to it before the run. A kind that turns every case red
and a kind that turns none red are both suspicious, and the controls are what tell them apart.

    python3 research/e5.py [--detail]

Needs `examples/imported` and `examples/notes_agent.py`, which ship with the repository.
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
from precedent.case import Case                             # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "examples" / "imported"
AGENT = ROOT / "examples" / "notes_agent.py"

QUESTIONS = [
    "who has to sign off on a refund before the money moves?",
    "how much can the support lead approve on a refund?",
    "what happens if the error rate doubles after a deploy?",
    "how many stages are there in hiring?",
]


def run_agent(notes: Path, question: str) -> dict:
    out = subprocess.run(
        [sys.executable, str(AGENT), "--notes", str(notes), "--dedupe", "--json"],
        input=question, capture_output=True, text=True, cwd=str(ROOT),
    )
    if out.returncode != 0:
        raise SystemExit(f"agent failed on {question!r}: {out.stderr[-400:]}")
    return json.loads(out.stdout)


def facts_of(answer: str) -> list:
    """The facts a person would name: the numbers, and the names that are not just a capital
    letter at the start of a sentence."""
    out = []
    for n in T.numbers(answer):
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


def case_for(question: str, run: dict) -> Case:
    gold = run["used"][0] if run.get("used") else ""
    return Case(
        id="e5-" + "-".join(re.findall(r"[a-z0-9]+", question.lower())[:4]),
        created="", klass="in-evidence", failure="wrong-answer",
        input=question, evidence=run["evidence"], observed=run["answer"],
        expected={"answer": run["answer"], "must_contain": facts_of(run["answer"]),
                  "must_not_contain": [], "gold": gold, "min_overlap": 0.5, "derived": True},
        source={"shape": "json", "path": "agent", "sha256": "", "line": 0},
        why="captured from a clean run",
    )


# --- the regressions, each a function over a copy of the corpus -----------------------------

def passage_removed(notes: Path):
    (notes / "refunds.md").unlink()


def number_changed(notes: Path):
    path = notes / "refunds.md"
    path.write_text(path.read_text().replace("500", "700"))


def support_edited(notes: Path):
    path = notes / "refunds.md"
    body = path.read_text()
    body = re.sub(r"Refunds over 500 need finance sign-off before the money moves\.",
                  "Refund approvals are handled by the finance team.", body)
    path.write_text(body)


def doc_replaced(notes: Path):
    """A new note supersedes the old one, and the old copy is still in the folder."""
    old = notes / "refunds.md"
    new = notes / "refunds-2026.md"
    new.write_text(old.read_text().replace("500", "750"))
    # the superseded copy stays, which is what a real folder looks like after a re-import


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
     "the cited note is gone, so the agent answers from a truncated copy"),
    ("number-changed", number_changed, "refunds.md", "see",
     "the figure moves, so the answer stops carrying it"),
    ("support-edited", support_edited, "refunds.md", "see",
     "the sentence that supported the answer is replaced"),
    ("doc-replaced", doc_replaced, "refunds.md", "blind",
     "a superseded copy still answers the question"),
    ("meaning-flipped", meaning_flipped, "refunds.md", "blind",
     "every string survives, the rule inverts"),
    ("cosmetic", cosmetic, "hiring.md", "green", "nothing that matters changed"),
]


def measure() -> dict:
    baseline_runs = {q: run_agent(CORPUS, q) for q in QUESTIONS}
    cases = {q: case_for(q, baseline_runs[q]) for q in QUESTIONS}

    base = {}
    for q, case in cases.items():
        result = checks.check(case, baseline_runs[q]["answer"], baseline_runs[q]["used"],
                              baseline_runs[q]["evidence"])
        base[q] = {"verdict": result.verdict,
                   "failing": [c.name for c in result.failing()],
                   "skipped": [c.name for c in result.skipped()]}

    rows = []
    for name, edit, touched, predicted, why in KINDS:
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "notes"
            shutil.copytree(CORPUS, copy)
            edit(copy)
            red, fired, changed = [], {}, 0
            affected = [q for q in cases if touched in baseline_runs[q].get("used", [])]
            detail = []
            for q, case in cases.items():
                run = run_agent(copy, q)
                result = checks.check(case, run["answer"], run["used"], run["evidence"])
                if run["answer"] != baseline_runs[q]["answer"]:
                    changed += 1
                if result.verdict == "fail":
                    red.append(q)
                    for c in result.failing():
                        fired[c.name] = fired.get(c.name, 0) + 1
                detail.append({"question": q, "verdict": result.verdict,
                               "failing": [c.name for c in result.failing()],
                               "answer": run["answer"]})
            hit = [q for q in red if q in affected]
            false_alarm = [q for q in red if q not in affected]
            rows.append({"kind": name, "predicted": predicted, "why": why, "touched": touched,
                         "affected": len(affected), "caught": len(hit),
                         "unaffected": len(cases) - len(affected),
                         "false_alarms": len(false_alarm), "fired": fired,
                         "answers_changed": changed, "detail": detail})
    return {"corpus": str(CORPUS.relative_to(ROOT)), "cases": len(cases),
            "baseline": base, "rows": rows}


def render(m: dict) -> str:
    green = sum(1 for v in m["baseline"].values() if v["verdict"] == "pass")
    lines = [f"e5  {m['cases']} case(s) from {m['corpus']}, baseline green {green} of {m['cases']}", ""]
    lines.append(f"  {'regression':<17}{'said before':<12}{'caught':<10}"
                 f"{'false alarms':<14}checks that fired")
    for row in m["rows"]:
        fired = ", ".join(f"{k} {v}" for k, v in sorted(row["fired"].items())) or "-"
        caught = f"{row['caught']} of {row['affected']}"
        fa = f"{row['false_alarms']} of {row['unaffected']}"
        lines.append(f"  {row['kind']:<17}{row['predicted']:<12}{caught:<10}{fa:<14}{fired}")
    return "\n".join(lines)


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
        print("")
        for row in result["rows"]:
            print(f"  {row['kind']} ({row['predicted']}): {row['why']}")
            for d in row["detail"]:
                print(f"    {d['verdict']:<5} {','.join(d['failing']) or '-':<24} {d['answer'][:80]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
