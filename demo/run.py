#!/usr/bin/env python3
"""The whole loop, once, on three failures that are real and small enough to read.

1. A notes agent answers correctly.
2. Two imports land. A near-duplicate one leaves twelve truncated copies of the refunds note,
   and the agent answers from one of them. A stale one leaves a superseded 2024 policy note,
   and the agent answers a question from it with the old threshold.
3. Each failing turn is captured from its own transcript as a case. A third case is a
   control: a question nothing in the notes answers, where refusing is right.
4. The cases are replayed against the agent. Two stay red, the control stays green.
5. The agent is given the fix (collapse near-identical notes on ingest). All three go green.
6. The trap in the near-miss case is shown doing work no other check does.
7. The claim is written, including what the set cannot see.

Every number printed here comes from a command that ran.

    python3 demo/run.py
"""
from __future__ import annotations

import copy
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from precedent import case as case_mod, checks  # noqa: E402

OUT = ROOT / "demo" / "out"
STATE = OUT / "state"
REFUND = "who has to sign off on a refund before the money moves?"
APPROVE = "how much can the support lead approve on a refund?"
UNANSWERABLE = "how many days of parental leave do we get?"
REFUSAL = "I cannot find anything in these notes that answers that."

# Not a captured run: one line a generating agent would plausibly write, mixing the current
# note with the superseded one. It exists to show what the trap catches that the case-facts check
# does not, and it is labelled as written rather than captured wherever it is printed.
MIXED = ("Anything under 500 can be approved by the support lead, and the 2024 policy "
         "said 250.")


def run(args, stdin=None) -> tuple:
    proc = subprocess.run([sys.executable] + args, cwd=ROOT, input=stdin,
                          text=True, capture_output=True)
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def main() -> int:
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    runs = OUT / "runs"
    runs.mkdir()

    log = []

    def say(title: str, code: int, text: str) -> None:
        log.append(f"$ {title}")
        log.append(text.rstrip())
        log.append(f"[exit {code}]")
        log.append("")

    # 1. the clean runs
    for notes, question, trace in (
        ("examples/notes", REFUND, "refund-clean.jsonl"),
        ("examples/notes", APPROVE, "approve-clean.jsonl"),
    ):
        code, text = run(["examples/notes_agent.py", "--notes", notes,
                          "--question", question, "--trace", str(runs / trace)])
        say(f"notes_agent --notes {notes}   # {question}", code, text)

    # 2. the two imports
    code, text = run(["examples/notes_agent.py", "--notes", "examples/imported",
                      "--question", REFUND, "--trace", str(runs / "refund-import.jsonl")])
    say("notes_agent --notes examples/imported   # twelve truncated copies landed", code, text)
    code, text = run(["examples/notes_agent.py", "--notes", "examples/stale",
                      "--question", APPROVE, "--trace", str(runs / "approve-stale.jsonl")])
    say("notes_agent --notes examples/stale   # a superseded 2024 policy note is in there", code, text)

    # 2b. the control
    code, text = run(["examples/notes_agent.py", "--notes", "examples/imported",
                      "--question", UNANSWERABLE, "--trace", str(runs / "refusal.jsonl")])
    say("notes_agent --notes examples/imported   # a question nothing answers", code, text)

    # 3. capture three cases
    code, text = run(["-m", "precedent.cli", "add", str(runs / "refund-import.jsonl"),
                      "--expected-from", str(runs / "refund-clean.jsonl"),
                      "--why", "answered from a truncated copy of the refunds note; the "
                               "sign-off rule is in the note it never read",
                      "--gold", "refunds.md", "--state", str(STATE)])
    say("precedent add runs/refund-import.jsonl", code, text)

    code, text = run(["-m", "precedent.cli", "add", str(runs / "approve-stale.jsonl"),
                      "--expected-from", str(runs / "approve-clean.jsonl"),
                      "--class", "near-miss", "--must-not-contain", "250",
                      "--why", "answered from the superseded 2024 policy note; the current "
                               "note delegates up to 500",
                      "--gold", "refunds.md", "--state", str(STATE)])
    say("precedent add runs/approve-stale.jsonl --class near-miss --must-not-contain 250",
        code, text)

    code, text = run(["-m", "precedent.cli", "add", str(runs / "refusal.jsonl"),
                      "--expected", REFUSAL, "--class", "out-of-evidence",
                      "--must-not-contain", "25 days",
                      "--why", "a control: nothing in the notes covers parental leave, so the "
                               "right behaviour is to refuse rather than answer from the closest note",
                      "--state", str(STATE)])
    say("precedent add runs/refusal.jsonl --class out-of-evidence", code, text)
    if code:
        print("\n".join(log))
        return code

    # 4. replay them against the agent, which still fails two
    broken = f"{sys.executable} examples/notes_agent.py --notes examples/imported --json"
    stale = f"{sys.executable} examples/notes_agent.py --notes examples/stale --json"
    code, text = run(["-m", "precedent.cli", "check", "--agent", broken, "--state", str(STATE)])
    say("precedent check --agent '<agent before the fix>'", code, text)
    red = code
    code, text = run(["-m", "precedent.cli", "check", "--agent", stale, "--state", str(STATE)])
    say("precedent check --agent '<same agent, against the stale corpus>'", code, text)
    red_stale = code
    code, text = run(["-m", "precedent.cli", "claim", "--state", str(STATE)])
    say("precedent claim", code, text)
    red_claim = code

    # 5. the fix, and the same cases against the fixed agent
    fixed = (f"{sys.executable} examples/notes_agent.py --notes examples/imported "
             f"--dedupe --json")
    fixed_stale = (f"{sys.executable} examples/notes_agent.py --notes examples/stale "
                   f"--dedupe --json")
    code, text = run(["-m", "precedent.cli", "check", "--agent", fixed, "--state", str(STATE)])
    say("precedent check --agent '<agent after the fix>'", code, text)
    green = code
    code, text = run(["-m", "precedent.cli", "check", "--agent", fixed_stale, "--state", str(STATE)])
    say("precedent check --agent '<fixed agent, against the stale corpus>'", code, text)
    green_stale = code
    code, text = run(["-m", "precedent.cli", "claim", "--state", str(STATE)])
    say("precedent claim", code, text)
    green_claim = code

    # 6. the trap, shown doing work no other check does
    near_miss = [c for c in case_mod.load_all(STATE) if c.klass == "near-miss"][0]
    with_trap = checks.check(near_miss, MIXED)
    without = copy.deepcopy(near_miss)
    without.expected["must_not_contain"] = []
    without_trap = checks.check(without, MIXED)
    log.append("THE TRAP, AND WHAT IT CATCHES THAT NOTHING ELSE DOES")
    log.append("")
    log.append("One line, written here rather than captured, of the kind a generating agent")
    log.append("produces by mixing two notes:")
    log.append(f"  {MIXED}")
    log.append("")
    log.append(f"with the trap      {with_trap.verdict}")
    for c in with_trap.checks:
        log.append(f"  {c.name:<8} {c.verdict:<5} {c.detail}")
    log.append(f"without the trap   {without_trap.verdict}   <- the case-facts check is satisfied; only the trap catches it")
    for c in without_trap.checks:
        log.append(f"  {c.name:<8} {c.verdict:<5} {c.detail}")
    log.append("")

    log.append("Three cases, not one. The third is a control: a question the notes do not")
    log.append("answer, where the right answer is a refusal. It passes before the fix and")
    log.append("after it, which is the point of a control.")
    log.append("")
    log.append("What happened to the first: the import wrote twelve truncated copies of the")
    log.append("refunds note. The short copies win on length normalisation, so the agent")
    log.append("quoted one of them: a real sentence, from a real note, cited, and missing the")
    log.append("500 finance rule. The fact check caught it; the grounding check passed,")
    log.append("because the sentence really is in the passage it cites.")
    log.append("")
    log.append("What happened to the second: a superseded 2024 policy note was still in the")
    log.append("folder, saying 250 where the current note says 500. The agent answered with")
    log.append("the old threshold. That is the near-miss: a plausible wrong fact that was")
    log.append("already in the corpus.")
    log.append("")
    log.append(f"check   before the fix: exit {red} (import) and {red_stale} (stale)"
               f"    after: {green} and {green_stale}")
    log.append(f"claim   before the fix: exit {red_claim}    after: exit {green_claim}")
    if green_claim == 0:
        log.append("")
        log.append("The claim holds after the fix: every gate passes and the set covers all")
        log.append("three kinds of case, so there is no gap left for it to declare.")
    log.append(f"claim: {STATE / 'claim' / 'claim.md'}")

    transcript = "\n".join(log) + "\n"
    (OUT / "transcript.txt").write_text(transcript, encoding="utf-8")
    print(transcript)
    return 0 if (red == 1 and red_stale == 1 and green == 0 and green_stale == 0
                 and red_claim == 1 and green_claim == 0) else 1


if __name__ == "__main__":
    raise SystemExit(main())
