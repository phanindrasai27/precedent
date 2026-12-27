# precedent

Your agent got something wrong once. You fixed it. Nothing stops it coming back.

`precedent` takes the transcript of that one turn, freezes it as a case, and replays the case
against the agent on every change. Keyless, no model, no network, standard library only.

It is for the failure that is hardest to notice: an answer that is fluent, cites a real
passage, and is wrong. Nothing crashes, no test fails, and a person reading it nods.

## Five commands

```console
$ precedent scan transcripts/                       # find the turns a person corrected
$ precedent add run.jsonl --expected-from clean-run.jsonl --why "answered from a truncated copy"
$ precedent check --agent "my-agent --stdin"        # replay the case against the agent
$ precedent check --recorded                        # or re-check the answers already captured
$ precedent claim                                   # write claims.json and claim.md
```

The agent is any command. It gets the question on stdin and prints either plain text or
`{"answer": ..., "used": [...], "evidence": [...]}`. Nothing is installed into it, wrapped,
or imported, so it does not have to know this tool exists.

## Finding the failures to capture

A case set stays empty for one reason: capturing is work, and a person has to already know
which turn went wrong. `scan` reads a folder of transcripts and finds the turns where the
person corrected the agent, because that is a failure label written by the person, in their
own words, at the moment they noticed.

```
$ precedent scan examples/scan
scan  examples/scan  3 transcript(s), 1 proposal(s)

1  examples/scan/session-01.jsonl  turn 1  (line 5)
   asked      who has to sign off on a refund before the money moves?
   answered   Refunds need sign-off before the money moves. [1]
   corrected  'no, over 500 it is finance sign-off'
   because    opens with a no; the correction adds: over, 500, finance
   next       Refunds over 500 need finance sign-off before the money moves. [1]
   capture    precedent add examples/scan/session-01.jsonl --turn 1 --expected 'Refunds over ...'
   expected   the answer after the correction
```

Three things it does deliberately:

- **it writes nothing.** A false case in the set is worse than a missing one, because it makes
  every future green a lie. The output is a proposal and a command, and the person runs it.
- **the turn is the question's turn, not the correction's.** Capturing the turn after a
  correction freezes the answer that is already right, and the case passes forever.
- **the expected answer is the agent's own answer after the correction**, because a person
  accepted it by not correcting it again. When there is nothing after it, the correction is
  used and labelled a fragment.

`--turn` works on `add` too, for any transcript with more than one exchange.

### What the markers are worth

Measured on 454 real user turns from one person's conversations with an agent, split by date
before anything was changed: 1 to 14 December to tune, 15 to 22 December held out and not
looked at until the tuning was finished.

| | proposals | right | precision |
|---|---|---|---|
| tune, before any change | 21 | 16 | 76.2% |
| tune, after | 17 | 15 | 88.2% |
| held out, before | 8 | 6 | 75.0% |
| held out, after | 8 | 6 | 75.0% |

The held-out number did not move. Neither rule fired once on that slice, so the change is
unproven there rather than validated: 12 points on the slice it was designed on, nothing on
the slice it was not. The rules are kept because they encode a real distinction (a question
put to the agent is not a correction, and a short reply to an offer is a decision), and they
cost nothing measured, not because they were shown to help.

The misses that remain are two kinds: a change of plan that opens with "actually", and a
follow-up question about the same subject. Both need to know whether the message refers back
to the answer, which these markers cannot do.

There is no confidence field. One was built and removed: on the held-out slice the single
highest-ranked proposal was wrong. A field that ranks by nothing teaches the reader to trust
a signal that is not there.

## The demo, with its numbers

`python3 demo/run.py` runs the whole loop on a failure that is real and small enough to read.
A notes agent answers a question correctly, a near-duplicate import lands, and the same
question now comes back from a truncated copy of the note: one real sentence, cited, missing
the one fact that made it right.

```
                       check   claim
before the fix         exit 1  exit 1   1 of 2 cases pass, 0 of 2 named facts
after the fix          exit 0  exit 3   2 of 2 cases pass, 2 of 2 named facts
```

The claim still exits 3 after the fix. That is not a failure: the set is incomplete, because
it covers two of the three kinds of case this tool defines, and a set does not get to call
itself complete while a kind is missing. The missing kind is a named, unproven claim rather
than a green line.

The second case is a control. It is a question the notes do not answer, where refusing is the
right answer. It passes before the fix and after it, and that is the point: the fix was dedupe,
and a dedupe that collapsed too much could make the agent answer from the closest note instead
of refusing. The control is what would have caught that, and the set says it covers 2 of the 3
kinds of case it knows rather than pretending the third is covered.

The fix is one flag in the demo agent (collapse near-identical notes on ingest). The case
does not change, which is the point: the failure was captured once, and the same file is what
says whether it is still there.

What caught it is the fact check, not the grounding check. The sentence really is in the
passage it cites, so `support` passes. That is the difference between "supported by its
evidence" and "right", and it is why the two are separate checks.

## What a case is

One file per case, in `.precedent/cases/`, readable and editable:

| field | what it holds |
|---|---|
| `input` | the question, as the transcript recorded it |
| `evidence` | the passages the agent actually had, with the ids its citations point at |
| `observed` | what it answered |
| `expected` | the right answer, the facts that make it right, the wrong fact to watch for |
| `klass` | `in-evidence`, `out-of-evidence` or `near-miss` |
| `failure` | what kind of failure it was, from a fixed list |
| `why` | what went wrong, in the words of whoever saw it |
| `source` | the transcript, its sha256 and the line the turn starts on |

The right answer comes from a clean run of the same question, or from a person. The tool never
invents one, and it never judges whether the right answer is right.

## The five checks

| check | question | can it be skipped |
|---|---|---|
| `fact` | does the answer contain the facts that make it right | yes, if the case names none |
| `overlap` | is this the same answer at all, or a different one that sounds like it | yes, if the case carries no right answer |
| `support` | is every sentence in the passage it cites, numbers included | yes, if the answer carries no citations |
| `refusal` | on a question the passages do not answer, did it say so | yes, on any other kind of case |
| `evidence` | did the run retrieve the passage that answers it | yes, if the case names no gold passage |

A skip is never a pass. Six checks that all skip make the case `unproven`, not green.

The tokenizer, the stop list and the 0.5 coverage floor are ported from vault-bookmarks, so a
sentence this calls supported is one that app would call supported too.

## The claim record

`precedent claim` writes the result as claims in the `basis/2` record the rest of this family
speaks, and validates every one against its rules before writing. Five claims, each with a
`mode`:

| claim | mode | what it says |
|---|---|---|
| `cases-pass` | gate | every captured failure still fails |
| `answer-supported` | gate | every cited sentence is still in the passage it cites |
| `expected-facts` | gate | every answer still contains the facts that make it right |
| `refusals-hold` | gate | on questions the passages do not answer, it still refuses |
| `case-classes` | gate, completeness | how many of the three kinds of case the set covers |

Two things the record made explicit and this emitter has to get right:

- **a gate is not a rate.** A gate asserts that every unit passes, so a gate over part of its
  units is `unproven`, never `supported`. The coverage claim takes its denominator from
  `CLASSES` in `precedent/case.py`, which is the same enum the case loader validates against,
  so adding a fourth kind turns three of three into unproven at three of four without this
  emitter changing.
- **a check that did not run is named, not dropped.** `refusals-hold` is written to the set's
  `not_attempted` with a reason when the set has no out-of-evidence case, and so is any check
  a case could not run. A claim that is never written leaves no trace, which is how a
  conditional emitter turns an unproven into an invisible.

`claim.md` is the page a person reads. For a red case it says which check failed, on which
case, what the answer was, what the right answer is, and which facts would make it green.

Exit codes: `0` the set holds, `1` a claim is refuted, `2` misuse, `3` the set is incomplete,
meaning a claim is unproven or a check was not attempted. Exit 3 is not a build failure, and
the CI recipe in the record's own MIGRATION.md prints the gap and carries on.

## What this cannot see

- It does not measure the agent. A case set is a memory of failures, not a sample of behaviour.
  Five cases that pass say five things, and the coverage on every claim says so.
- It cannot check the right answer. That came from a run or a person, and this tool has no
  opinion about it.
- An answer with no citations is not checked for grounding at all, and the `answer-supported`
  claim then stays unproven and holds the whole set back. That is the tool saying it cannot
  see the thing you asked it to see.
- The `fact` check compares strings. A fact written differently fails it. Every case says
  which strings it checks, and a derived one is printed when the case is created so it can be
  deleted.
- It does not tell you whether the cited passage is the text at the cited lines. That is a
  different check on a different object.

## Install

```console
$ pip install .
$ python3 -m unittest discover -s tests -p "test_*.py"   # 74 tests, no dependencies
$ python3 demo/run.py                                     # the loop, end to end
```

Python 3.10 or newer. Nothing else.

## Layout

```
precedent/          the tool: transcript readers, scan, checks, replay, claim emitter
precedent/_vendor/  the shared claim record and its two unit helpers, copied verbatim
examples/           a notes agent, its notes, and the import that breaks it
demo/run.py         the loop, once, with its numbers
tests/              74 tests
```
