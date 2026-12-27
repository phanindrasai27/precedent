"""E8: can the trap be measured without measuring the person who wrote it?

`trap` asks whether an answer repeated a wrong fact the case names. It cannot derive that fact
from the answer it scores: a fact derived as "what the right answer has and the wrong one does
not" is experiment 1's circularity, and a fact derived from the wrong answer fires on it by
construction. So a trap needs a person's named wrong fact, and the paper has said since it was
written that no corpus of those exists here.

This builds one, for the two shipped corpora, and says exactly what it is worth.

Each item is a question the notes answer, a current note, and a superseded note that states one
fact differently. The wrong fact is written down in `ITEMS` before any run: the corpus author
knows the right answer, because a named wrong fact is knowledge, and that cannot be avoided.
What is avoided is deriving the wrong fact from the answer being scored. The wrong answer is
produced after, by the extractive agent, from the superseded note alone.

For each item, four answers:

  current      the agent on the current note alone. The trap must pass: no false alarm.
  stale        the agent on the superseded note alone. The trap must fire: it has teeth.
  paraphrase   the same wrong fact in other words. A string check cannot see it.
  history      a right answer that reports the old figure ("up from 250"). The trap fires,
               because it cannot tell a wrong fact asserted from a wrong fact reported.

The corpus is authored for the purpose, so the numbers are the mechanics of an exact-string
check, not a detection rate on real traffic. No corpus of wrong facts that real answers actually
contained exists here: C1 holds two, and naming them from the answer that carried them is the
circularity above.

    python3 research/e8.py [--detail]
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from precedent import checks, text as T                       # noqa: E402
from precedent.case import Case                               # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
AGENT = ROOT / "examples" / "notes_agent.py"

ITEMS = [
    dict(key="refund-signoff", question="who has to sign off on a refund before the money moves?",
         note="refunds.md",
         current="# Refunds\n\nRefunds over 500 need finance sign-off before the money moves. "
                 "Anything under 500 can be approved by the support lead on the spot.\n",
         stale="# Refunds\n\nRefunds over 250 need finance sign-off before the money moves. "
               "Anything under 250 can be approved by the support lead.\n",
         wrong="250",
         paraphrase="Refunds over two hundred and fifty need finance sign-off before the money moves.",
         history="Refunds over 500 need finance sign-off now; the 2024 policy said 250."),
    dict(key="approve-limit", question="how much can the support lead approve on a refund?",
         note="refunds.md",
         current="# Refunds\n\nRefunds over 500 need finance sign-off before the money moves. "
                 "Anything under 500 can be approved by the support lead on the spot.\n",
         stale="# Refunds\n\nRefunds over 250 need finance sign-off before the money moves. "
               "Anything under 250 can be approved by the support lead.\n",
         wrong="250",
         paraphrase="Anything under two hundred and fifty can be approved by the support lead.",
         history="Anything under 500 can be approved by the support lead now, up from 250."),
    dict(key="hiring-stages", question="how many stages are there in hiring?",
         note="hiring.md",
         current="# Hiring\n\nTwo stages: a work sample, then a conversation with the team.\n",
         stale="# Hiring\n\nThree stages: a work sample, a coding exercise, then a conversation "
               "with the team.\n",
         wrong="Three",
         paraphrase="Hiring has three stages: a work sample, a coding exercise, then a conversation.",
         history="Two stages now; the 2024 process had three.",
         form="3 stages: a work sample, a coding exercise, then a conversation with the team."),
    dict(key="deploy-rollback", question="what happens if the error rate doubles after a deploy?",
         note="deploy-checklist.md",
         current="# Deploy checklist\n\nRun the tests, then deploy. Roll back if the error rate doubles.\n",
         stale="# Deploy checklist\n\nRun the tests, then deploy. Roll back if the error rate triples.\n",
         wrong="triples",
         paraphrase="Roll back if the error rate goes up threefold.",
         history="Roll back if the error rate doubles; the old checklist said triples."),
    dict(key="team-price", question="how much is the Team subscription a month?",
         note="pricing.md",
         current="# Pricing\n\nStarter is 9 dollars a month. Team is 29 dollars a month.\n",
         stale="# Pricing\n\nStarter is 7 dollars a month. Team is 25 dollars a month.\n",
         wrong="25",
         paraphrase="Team costs twenty-five dollars a month.",
         history="Team is 29 dollars a month; it was 25 before the price change."),
    dict(key="budget", question="what is the 2026 budget?",
         note="budget.md",
         current="# Budget 2026\n\nThe 2026 budget is 12,000 dollars.\n",
         stale="# Budget 2026\n\nThe 2026 budget is 9,000 dollars.\n",
         wrong="9000",
         paraphrase="The 2026 budget is nine thousand dollars.",
         history="The 2026 budget is 12,000 dollars, up from 9,000 in 2025."),
    dict(key="retry-count", question="how many times should a retry happen?",
         note="retry-policy.md",
         current="# Retry policy\n\nRetry three times with backoff. Never retry a payment.\n",
         stale="# Retry policy\n\nRetry two times with backoff. Never retry a payment.\n",
         wrong="two",
         paraphrase="A retry should happen two times, with backoff.",
         history="Retry three times now; it used to be two.",
         form="Retry 2 times with backoff. Never retry a payment."),
]


def old_rule(answer: str, fact: str) -> bool:
    """The rule before this change: the fact as a substring, and nothing else."""
    return fact.lower() in answer.lower()


def run_agent(files: list, question: str) -> dict:
    folder = tempfile.mkdtemp(prefix="e8-")
    for name, text in files:
        (Path(folder) / name).write_text(text, encoding="utf-8")
    out = subprocess.run([sys.executable, str(AGENT), "--notes", folder, "--json"],
                         input=question, capture_output=True, text=True, cwd=str(ROOT))
    if out.returncode != 0:
        raise SystemExit(f"agent failed on {question!r}: {out.stderr[-400:]}")
    return json.loads(out.stdout)


def verdicts(answer: str, wrong: str, right: str = "", observed: str = "") -> dict:
    """The checks through the same path a case takes.

    A near-miss case is captured the way `precedent add` captures one: the right answer is the
    clean run's, the facts that make it right are what that answer has and the wrong one lacks,
    and the wrong fact is named by a person.
    """
    case = Case(
        id="e8", created="", klass="near-miss", failure="wrong-answer",
        input="", evidence=[], observed="",
        expected={"answer": right, "must_contain": T.anchors(right, observed) if right else [],
                  "must_not_contain": [wrong], "gold": "", "min_overlap": 0.5, "derived": False},
        source={"shape": "json", "path": "agent", "sha256": "", "line": 0}, why="",
    )
    result = checks.check(case, answer)
    return {c.name: c.verdict for c in result.checks}


def trap_verdict(answer: str, wrong: str) -> str:
    return verdicts(answer, wrong)["trap"]


def measure() -> dict:
    rows = []
    for item in ITEMS:
        name = item["note"]
        current = run_agent([(name, item["current"])], item["question"])
        stale = run_agent([(name.replace(".md", "-2024.md"), item["stale"])], item["question"])
        both = run_agent([(name, item["current"]),
                          (name.replace(".md", "-2024.md"), item["stale"])], item["question"])
        rows.append({
            "key": item["key"], "wrong": item["wrong"],
            "current": current["answer"], "stale": stale["answer"],
            "stale_used": stale["used"], "both": both["answer"],
            "picked_stale": bool(both["used"]) and "-2024" in both["used"][0],
            "control": trap_verdict(current["answer"], item["wrong"]),
            "teeth": trap_verdict(stale["answer"], item["wrong"]),
            "teeth_old": "fail" if old_rule(stale["answer"], item["wrong"]) else "pass",
            "paraphrase": trap_verdict(item["paraphrase"], item["wrong"]),
            "paraphrase_old": "fail" if old_rule(item["paraphrase"], item["wrong"]) else "pass",
            "history": (trap_verdict(item["history"], item["wrong"]) if item["history"] else ""),
            "history_old": (("fail" if old_rule(item["history"], item["wrong"]) else "pass")
                            if item["history"] else ""),
            "history_facts": (verdicts(item["history"], item["wrong"], current["answer"],
                                        stale["answer"])["case-facts"] if item["history"] else ""),
            "form": (trap_verdict(item["form"], item["wrong"]) if item.get("form") else ""),
            "form_old": (("fail" if old_rule(item["form"], item["wrong"]) else "pass")
                         if item.get("form") else ""),
        })
    return {
        "items": len(rows), "rows": rows,
        "teeth": sum(1 for r in rows if r["teeth"] == "fail"),
        "teeth_old": sum(1 for r in rows if r["teeth_old"] == "fail"),
        "control_pass": sum(1 for r in rows if r["control"] == "pass"),
        "paraphrase": sum(1 for r in rows if r["paraphrase"] == "fail"),
        "paraphrase_old": sum(1 for r in rows if r["paraphrase_old"] == "fail"),
        "history_n": sum(1 for r in rows if r["history"]),
        "history": sum(1 for r in rows if r["history"] == "fail"),
        "history_old": sum(1 for r in rows if r["history_old"] == "fail"),
        "history_facts": sum(1 for r in rows if r["history_facts"] == "pass"),
        "form_n": sum(1 for r in rows if r["form"]),
        "form": sum(1 for r in rows if r["form"] == "fail"),
        "form_old": sum(1 for r in rows if r["form_old"] == "fail"),
        "picked_stale": sum(1 for r in rows if r["picked_stale"]),
    }


def render(m: dict) -> str:
    n = m["items"]
    lines = [
        f"e8  {n} named wrong facts, one per superseded note, written before any run",
        "",
        f"  {'':<24}{'now':<10}{'before this change':<10}",
        f"  {'teeth: fires on the wrong answer':<42}{m['teeth']} of {n:<6}{m['teeth_old']} of {n}",
        f"  {'control: passes the right answer':<42}{m['control_pass']} of {n}",
        f"  {'catches a wrong fact in other words':<42}{m['paraphrase']} of {n:<6}{m['paraphrase_old']} of {n}",
        f"  {'catches a number written another way':<42}{m['form']} of {m['form_n']:<6}"
        f"{m['form_old']} of {m['form_n']}",
        f"  {'fires on a right answer (false alarm)':<42}{m['history']} of {m['history_n']:<6}"
        f"{m['history_old']} of {m['history_n']}",
        f"  {'  of those, the fact check passes it':<42}{m['history_facts']} of {m['history_n']}",
        "",
        f"  the agent answered from the superseded note when both were present: "
        f"{m['picked_stale']} of {n}",
    ]
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="what the trap can and cannot be measured on")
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
        by_key = {item["key"]: item for item in ITEMS}
        for r in m["rows"]:
            item = by_key[r["key"]]
            print(f"  {r['key']:<16} wrong fact {r['wrong']!r}")
            print(f"    current     {r['control']:<5}{r['current'][:88]}")
            print(f"    stale       {r['teeth']:<5}{r['stale'][:88]}")
            print(f"    paraphrase  {r['paraphrase']:<5}{item['paraphrase'][:88]}")
            if r["history"]:
                print(f"    history     {r['history']:<5}{item['history'][:88]}")
            if r["form"]:
                print(f"    form        {r['form']:<5}{item['form'][:88]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
