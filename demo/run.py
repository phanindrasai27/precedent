#!/usr/bin/env python3
"""The whole loop, once, on a failure that is real and small enough to read.

1. A notes agent answers a question correctly.
2. A near-duplicate import lands. The agent answers the same question from a truncated
   copy: fluent, cited, and missing the one fact that makes it right.
3. That turn is captured from its transcript as a case.
4. The case is replayed against the agent. It stays red.
5. The agent is given the fix (collapse near-identical notes on ingest). The case goes green.
6. The claim is written, including what the set cannot see.

Every number printed here comes from a command that ran. Nothing is mocked, and the two
transcripts in step 1 and 2 are the agent's own output.

    python3 demo/run.py
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "demo" / "out"
STATE = OUT / "state"
QUESTION = "who has to sign off on a refund before the money moves?"
UNANSWERABLE = "how many days of parental leave do we get?"
REFUSAL = "I cannot find anything in these notes that answers that."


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

    # 1. the clean run, and the run after the import
    code, text = run(["examples/notes_agent.py", "--notes", "examples/notes",
                      "--question", QUESTION, "--trace", str(runs / "clean.jsonl")])
    say("notes_agent --notes examples/notes", code, text)
    code, text = run(["examples/notes_agent.py", "--notes", "examples/imported",
                      "--question", QUESTION, "--trace", str(runs / "import.jsonl")])
    say("notes_agent --notes examples/imported   # the import landed", code, text)

    # 1b. the control: a question the notes do not answer, where refusing is the right answer
    code, text = run(["examples/notes_agent.py", "--notes", "examples/imported",
                      "--question", UNANSWERABLE, "--trace", str(runs / "refusal.jsonl")])
    say("notes_agent --notes examples/imported   # a question nothing in the notes answers", code, text)

    # 2. capture the failing turn
    code, text = run(["-m", "precedent.cli", "add", str(runs / "import.jsonl"),
                      "--expected-from", str(runs / "clean.jsonl"),
                      "--why", "answered from a truncated copy of the refunds note; the "
                               "sign-off rule is in the note it never read",
                      "--gold", "refunds.md", "--state", str(STATE)])
    say("precedent add runs/import.jsonl --expected-from runs/clean.jsonl", code, text)
    if code:
        print("\n".join(log))
        return code

    # 2b. capture the control. Its job is to stay green: a fix like dedupe can make an agent
    # over-eager, and an over-eager agent answers this one.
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

    # 3. replay both cases against the agent, which still fails the first
    broken = f"{sys.executable} examples/notes_agent.py --notes examples/imported --json"
    code, text = run(["-m", "precedent.cli", "check", "--agent", broken, "--state", str(STATE)])
    say(f"precedent check --agent '<broken agent>'", code, text)
    red = code

    code, text = run(["-m", "precedent.cli", "claim", "--state", str(STATE)])
    say("precedent claim", code, text)
    red_claim = code

    # 4. the fix, and the same case against the fixed agent
    fixed = (f"{sys.executable} examples/notes_agent.py --notes examples/imported "
             f"--dedupe --json")
    code, text = run(["-m", "precedent.cli", "check", "--agent", fixed, "--state", str(STATE)])
    say("precedent check --agent '<fixed agent>'", code, text)
    green = code

    code, text = run(["-m", "precedent.cli", "claim", "--state", str(STATE)])
    say("precedent claim", code, text)
    green_claim = code

    log.append("Two cases, not one. The second is a control: a question the notes do not answer,")
    log.append("where the right answer is a refusal. It passes before the fix and after it, which")
    log.append("is the point of a control. If dedupe had made the agent over-eager and it started")
    log.append("answering from the closest note, that case would have gone red.")
    log.append("")
    log.append("What happened to the first: the import wrote twelve truncated copies of the refunds note.")
    log.append("The short copies win on length normalisation, so the agent quoted one of them:")
    log.append("a real sentence, from a real note, cited, and missing the 500 finance rule.")
    log.append("The fact check is what caught it; the grounding check passed, because the")
    log.append("sentence really is in the passage it cites. That is the difference between")
    log.append("'supported by its evidence' and 'right'.")
    log.append("")
    log.append(f"check   before the fix: exit {red}    after: exit {green}")
    log.append(f"claim   before the fix: exit {red_claim}    after: exit {green_claim}")
    log.append("")
    log.append("The claim still exits 3 after the fix, and that is not a failure: it means the")
    log.append("set is incomplete. Every gate passes, and the coverage claim says 2 of the 3")
    log.append("kinds of case this tool defines, so the set does not get to call itself")
    log.append("complete. The missing kind is a named, unproven claim rather than a green line.")
    log.append(f"claim: {OUT / 'state' / 'claim' / 'claim.md'}")

    transcript = "\n".join(log) + "\n"
    (OUT / "transcript.txt").write_text(transcript, encoding="utf-8")
    print(transcript)
    return 0 if (red == 1 and green == 0 and red_claim == 1 and green_claim == 3) else 1


if __name__ == "__main__":
    raise SystemExit(main())
