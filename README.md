# precedent

Your agent got something wrong once. You fixed it. Nothing stops it coming back.

`precedent` takes the transcript of that one turn, freezes it as a case, and replays the case
against the agent on every change. Keyless, no model, no network, standard library only.

It is for the failure that is hardest to notice: an answer that is fluent, cites a real
passage, and is wrong. Nothing crashes, no test fails, and a person reading it nods.

That makes this a regression harness, not a correctness oracle, and the distinction is the
whole of it. A keyless check cannot tell a correct answer from a wrong one on data it has not
seen: measured against answers written by people who never saw this tool, the two checks that
could run flagged 19 of 20 and 13 of 20 of the correct ones. What a keyless check can do is
tell you whether an answer still rests on what the case was built on, which is the question a
regression is.

Measured on that job, on three passing cases: it catches a deleted passage on both cases that
depend on it, raises no false alarm on the cases that do not, and is blind to a rule inverted in
the source, because every string of the rule is still there. On a corpus that changes under it,
it is wrong in both directions at once: a faithful reader that answers correctly about the new
source turns five of six affected runs red, and the inverted rule stays green. It is a harness
for a frozen corpus, and it cannot tell a stale case from a broken agent. `docs/research.md` has
the five experiments, the bar each was measured against, and what each check would have to do to
be worth keeping.

## The family it belongs to

`basis` and `precedent` are one pair, and neither is much use alone.

- **basis** is the record: a claim, the checks behind it, the coverage it has, the blind spot it
  leaves, and one of three answers - `holds`, `refuted`, `incomplete`. One reader answers across
  every tool that writes in the format.
- **precedent** is the harness that fills and checks the record: it freezes one turn where an
  agent was wrong as a case, replays the case on every change, and writes what happened as a
  claim in that format.

What the pair does not do: decide whether an answer is correct. Neither is a correctness oracle.
The checks compare an answer to the passage the case was built on, so they notice a regression and
cannot certify a new answer. `precedent` is valid while the corpus is frozen; when the corpus
moves, a red means "this case is out of date" until someone re-captures it, and it says so rather
than guessing.

The walkthrough runs the pair on a public trace from an agent that is not ours, and lists the six
places where the path still does not work.

Six repositories sit around the pair: `trueline` asks the retrieval version of this question, `undone`
gives a grader something to be tested against, `swarmtest` decides which generated tests to keep,
`github-talker` answers questions about a repository with citations, and `cadence` and
`vault-bookmarks` are phone apps. [Where to start](https://github.com/phanindrasai27/evidence) says
what each one answers and which to open first.

## The precondition

**It is valid while the corpus is frozen.** Every check compares an answer against the source the
case was captured on, so when that source legitimately changes, the harness reports red on answers
that are right about the new source, and it cannot see a rule inverted in the source at all.
Measured on a faithful reader that answers correctly about the new source: five of six runs
affected by a legitimate change came back red, and the one edit that inverted a rule stayed green.
`docs/research.md` has the experiment.

That is the shape of the thing rather than a bug in it, and three things follow:

- **re-capture a case when its source legitimately changes.** `precedent recapture` takes the new
  expectation from an answer about the current source, keeps the old one in the case's history,
  and prints what the new answer drops. Read that line before you accept it.
- **`precedent check` lists the cases built on passages that have changed since capture**, under
  the results and separate from them. It is maintenance, not a verdict: no colour, no exit code,
  and it claims nothing about whether an answer is right.
- **do not wire it into CI on a corpus that moves daily** and read the reds as broken answers.
  They are not. They are the corpus telling you the cases are out of date.

## Seven commands

```console
$ precedent scan transcripts/                       # find the turns a person corrected
$ precedent propose results.jsonl --questions questions.json  # cases from a run that graded itself
$ precedent add run.jsonl --expected-from clean-run.jsonl --why "answered from a truncated copy"
$ precedent check --agent "my-agent --stdin"        # replay the case against the agent
$ precedent check --recorded                        # or re-check the answers already captured
$ precedent claim                                   # write claims.json and claim.md
$ precedent recapture --agent "my-agent --stdin"    # take a new expectation from the current source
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
   capture    precedent add --turn=1 '--expected=Refunds over ...' '--why=the correction adds ...' --must-contain=over --must-contain=500 --must-contain=finance examples/scan/session-01.jsonl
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

**Those numbers cannot be reproduced from this repository, and they are not offered as if they
could.** The corpus is one person's private conversations with his agent and it will not be
published. It was 454 user turns across two channels, the app chat and WhatsApp, from 1 to 22
December 2026, with the agent's replies and nothing else: no tool calls, no messages between
agents. `docs/referring-back.md` carries the rubric, the method and the steps to re-run the
same measurement against any other folder of transcripts, which is the part that transfers.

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

### What a correction is worth as a label

`scan` treats "the person corrected it" as a failure label, and it is a weaker label than it
looks. On 25 real corrections, read against the rubric in `docs/research.md`: 2 were factual
errors a string check could name, 7 were the answer addressing the wrong thing, and 16 were not
failures of the answer at all — a different preference, new business, a clarification, a
decline. The correction says something happened; it does not say what. That is why `scan`
proposes and a person decides, and why a case is worth capturing only when somebody can say
what went wrong.

The misses that remain are two kinds: a change of plan that opens with "actually", and a
follow-up question about the same subject. Both need to know whether the message refers back
to the answer, which these markers cannot do.

There is no confidence field. One was built and removed: on the held-out slice the single
highest-ranked proposal was wrong. A field that ranks by nothing teaches the reader to trust
a signal that is not there.

## When the run already graded itself

Anyone with a corpus usually has a graded run too: an eval harness, a batch of questions
answered and marked, a results file with a verdict on every row. That label is per item, and
the run wrote it at the moment it graded. It is the only failure label a stranger has before
they own a single case.

```console
$ precedent propose eval/results.jsonl --questions eval/questions.json
propose  eval/results.jsonl  JSONL  20 row(s), 20 graded, 1 not met

1  row 1  (id 1)
   asked      Who is my manager at work?
   answered   Your manager is Delphine Achebe, who runs the studio.
   graded     not met
   expected   Rosalind Achterberg (CEO)  (from this run)
   facts      Rosalind, Achterberg, CEO
   capture    precedent add '--expected=Rosalind Achterberg (CEO)' --must-contain=Rosalind --must-contain=Achterberg --must-contain=CEO '--why=row 1 of the graded run was marked not met' '<the trace for: Who is my manager at work?>'
   note       this run records answers, not the turns that produced them: point the capture
              command at your trace for this question
```

If the run names its columns differently, say which is which: `--verdict-field exact
--gold-field gold_phrase`, and the same for `--question-field`, `--answer-field`, `--trace-field`
and `--id-field`. A flag is you telling the tool what a column is; the tool does not decide that
`exact` probably means met, and a name it does not know gets the refusal below rather than a guess.
A flag that names a column no row has is a mistake it will not paper over: it lists the columns
the run does have.

A flag can also be wrong in a way nothing can catch, and it is worth knowing what that looks
like. Pointed at a run whose `flagged` column holds a decision rather than a verdict,
`--verdict-field flagged` read the decision as a verdict and inverted the truth, and every
proposal it made named a turn that was not a failure. The tool cannot check that a column means
what you say it means: the run is the only record, and you are the only one who knows. What it
can do is print the columns it found, which is the cheapest way to notice you named the wrong
one.

It reads JSONL, a JSON array, or a JSON object with the rows under `results`, `rows`, `items`
and the like. A verdict comes from `correct`, `pass`, `verdict`, `score` or `grade`. True and
false are a pass and a failure, and a number is read only where it is unambiguous: 0 or 1. A
score of 3 out of 5 is not a failure unless the run says so, and reading it as one would put a
case in front of you that your own harness never called wrong. `--questions` takes a second
file with the question and the gold per id, which is how most harnesses split the two.

Three things it does the way `scan` does them:

- **it writes nothing.** A proposal is a line on the screen and a command, and a false case in
  the set is worse than a missing one.
- **the gold comes from the run.** When a row is marked wrong without saying what was right,
  the proposal says so and names the flag to add, because `add` refuses a case whose only
  remaining check would be word overlap.
- **a run with no failures says so.** "no failures to propose from" is a sentence about your
  run, not an empty result: every item was graded as met, so there is no turn to freeze. A run
  whose rows carry no verdict at all gets a different answer and exit code 3, because that run
  cannot say which items were met, so it cannot say which were not.

A graded results file usually keeps the answers and drops the turns, so the capture command can
carry a placeholder where your trace goes. That is the honest output: you know where your trace
is, and a path this tool invented would be worse than the hole.

## The demo, with its numbers

`python3 demo/run.py` runs the whole loop on three failures that are real and small enough to
read. A notes agent answers correctly, two imports land, and two of the answers come back
wrong in the two ways that are hardest to notice.

```
                       check   claim
before the fix         exit 1  exit 1   1 of 3 cases pass, 0 of 2 named facts
after the fix          exit 0  exit 0   3 of 3 cases pass, 2 of 2 named facts
```

The two failures:

- **a near-duplicate import.** Twelve truncated copies of the refunds note land next to it.
  The short copies win on length normalisation, so the agent quotes one: a real sentence, from
  a real note, cited, missing the 500 finance rule. The `case-facts` check catches it and `support`
  passes, because the sentence really is in the passage it cites. That is the difference
  between "supported by its evidence" and "right", and why they are separate checks.
- **a stale note.** A superseded 2024 policy note is still in the folder, saying 250 where the
  current note says 500. The agent answers with the old threshold. This is the near-miss: a
  plausible wrong fact that was already in the corpus, caught by the trap.

The third case is a control: a question the notes do not answer, where refusing is right. It
passes before the fix and after it. A fix like dedupe can make an agent over-eager, and the
control is what would catch it answering from the closest note instead of refusing.

The fix is one flag in the demo agent (collapse near-identical notes on ingest). The case
files do not change, which is the point: a failure is captured once, and the same file says
whether it is still there.

### The trap, and what it catches that nothing else does

A near-miss case is only worth having if its trap can fire. The demo proves it on a line
written for the purpose, the kind a generating agent produces by mixing two notes:

```
Anything under 500 can be approved by the support lead, and the 2024 policy said 250.

with the trap      fail    fact pass, overlap pass, trap fail: contains the wrong fact '250'
without the trap   pass    every check that ran passed
```

The fact check is satisfied by that line. Only the trap catches it. That is the check earning
its place, and the demo prints both runs so the difference is not a claim.

### What that costs, measured

The same answer shape is the trap's failure. A right answer that reports the old figure ("up from
250") is the same string as one that asserts it, and the trap fires on both: on seven named wrong
facts it flagged 7 of 7 of those answers while the fact check passed 7 of 7 of them, and it
missed 5 of 7 wrong facts written in other words. The retrieval check has the same shape of limit
in the other direction: it caught 1 of 3 wrong answers and passed 2 of 3, because the note that
answers the question was in the set and the agent answered from another passage. Both are
measured in `docs/research.md` section 7, with the corpora in `research/e7.py` and
`research/e8.py`; neither check can be a gate on that evidence, and the paper says so.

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

## The seven checks

| check | question | can it be skipped |
|---|---|---|
| `case-facts` | does the answer carry the facts the case names | yes, if the case names none |
| `answer-overlap` | is this the case's right answer, or a different one that sounds like it | yes, if the case carries no right answer |
| `cited-numbers` | is every number in a cited sentence in the passage it cites | yes, if the answer carries no citations |
| `word-floor` | are most of a cited sentence's words somewhere in that passage | yes, if the answer carries no citations |
| `refusal` | on a question the passages do not answer, did it say so | yes, on any other kind of case |
| `trap` | does the answer contain a wrong fact the case names | yes, if the case names no wrong fact |
| `evidence` | did the run retrieve the passage that answers it | yes, if the case names no gold passage |

A skip is never a pass. Seven checks that all skip make the case `unproven`, not green.

The tokenizer, the stop list and the 0.5 coverage floor are ported from vault-bookmarks, so a
sentence above this floor is one that app would call supported too. It is a floor, not a
support test: see `docs/research.md`.

### Two of the seven, on real traffic

Five of these need something a conversational answer does not have: a `[n]` citation, the
passages the run retrieved, the id of the passage that answers it, or a wrong fact somebody
wrote down. Measured on 25 real corrected turns from one person's chats, `case-facts` and
`answer-overlap` ran on all 25, and `cited-numbers`, `word-floor`, `refusal`, `trap` and
`evidence` ran on none. On that traffic they are not weak, they are absent. It is seven checks
when the run records its passages and the answer cites them, and two when it does not.

### And the two that run are reference checks

`case-facts` and `answer-overlap` ask whether the answer matches the case's own right answer. That is the
question a regression check should ask, and it is not the question "is this correct". Given 20
questions from a public Q&A site, each with a second correct answer written by someone who
never saw this tool, `case-facts` passed that answer 1 time in 20 and `answer-overlap` 7 times in 20, while
catching 20 and 16 of the downvoted answers. Both flag correct work at a rate no gate can
afford. Read them as "the answer came back to the case's facts", not as "the answer is right".
`docs/research.md` has the experiment and the bar it was measured against.

## The claim record

`precedent claim` writes the result as claims in the `basis/2` record the rest of this family
speaks, and validates every one against its rules before writing. Five claims, each with a
`mode`:

| claim | mode | what it says |
|---|---|---|
| `cases-pass` | gate | every captured failure still fails |
| `cited-numbers-hold` | gate | every number in a cited sentence is still in the passage it cites |
| `case-facts` | gate | every answer still carries the facts its case was recorded with |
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

## Does it travel to another agent

`make second` replays the same three cases against `examples/other_agent.py`, a second agent
that indexes sentences instead of notes and scores by rarity-weighted coverage instead of BM25.
It reproduces both failures and the refusal, on the same checks, so the cases travel to an
agent they were not captured on. `docs/second-agent.md` has the table, the reason they travel
(a failure in the corpus breaks any retriever that trusts its folder), and the limitation the
run exposed: a case records a transcript, not the folder or the agent's settings, so a run
against a different corpus can fail for a reason that is about the setup.

## When the source moves

`precedent check` prints a second list under the results: cases whose captured passage is no longer
the passage in the run, either because the text changed or because the passage is gone. It is the
only thing in the tool that looks at the corpus rather than at the answer, it has no verdict and no
effect on the exit code, and it is the list to read before re-capturing.

```
  built on passages that have changed since capture
  (a maintenance list, not a check: no verdict, no colour, no exit code)
    how-much-can-the-support-7e092b  refunds.md  the passage has changed since this case was captured
```

`precedent recapture` is the other half. It runs the agent on the case's question against the
current source, shows the old answer and the new one side by side, and writes the new expectation
only with `--apply`. It never decides that the new answer is right; it records that somebody ran
the agent and accepted what came back.

**It refuses by default when the new answer stops carrying the facts the case requires.** The
case's own anchors are the only record of what it used to demand, so they are the guard, and a
re-capture cannot quietly lower the bar it was built to hold:

```
  who-has-to-sign-off-9f4832  refused: the new answer does not carry what this case requires: 500, finance
           re-capturing would lower the bar this case was built to hold, and the
           case's own anchors are the only record of it. Read the answer against
           the source; if the source moved and the answer is right, run it again
           with --accept-dropped-facts.
```

The override exists because a source can legitimately drop a fact the old answer needed. Passing
it prints exactly what is being given up, so accepting a weaker case is a decision somebody makes
with the list in front of them rather than a warning they scrolled past.

## What this cannot see

- It does not measure the agent. A case set is a memory of failures, not a sample of behaviour.
  Five cases that pass say five things, and the coverage on every claim says so.
- It cannot check the right answer. That came from a run or a person, and this tool has no
  opinion about it.
- An answer with no citations is not checked for grounding at all, and the `cited-numbers-hold`
  claim then stays unproven and holds the whole set back. That is the tool saying it cannot
  see the thing you asked it to see.
- The `case-facts` check compares strings. An inflected form of a fact passes it (`tendency` against
  `tendencies`), and so does a number written with commas; a different word for the same thing
  does not. Every case says which strings it checks, and a derived one is printed when the case
  is created so it can be deleted: a derived anchor is not always unique in the answer.
- It has not measured its own checks. Five of the seven cannot run on an answer that carries no
  citations or passages, and the two that can are compared against a right answer they helped
  choose, which makes the obvious measurement circular. `docs/research.md` states the question,
  the corpus each check would need, the bar it has to clear, and the first result.
- It does not tell you whether the cited passage is the text at the cited lines. That is a
  different check on a different object.
- `word-floor` checks vocabulary, not meaning. A sentence with `over` swapped for `under`
  passes every time, measured 44 times out of 44, because every word of it is in the passage.
  `cited-numbers` is the opposite: exact, 166 of 166 changed numbers caught. They are two
  checks because they were two questions, and only one of them gates a claim.
- `refusal` looks for 15 fixed phrases. On 60 ordinary answers, 23% contain one by accident,
  and on real refusals it missed 2 of 5, both phrased the way this agent actually declines: "I
  don't have a confirmed answer for that, so I won't invent one". `docs/research.md` has both
  experiments.

## Install

```console
$ pip install .
$ python3 -m unittest discover -s tests -p "test_*.py"   # 176 tests, no dependencies
$ python3 demo/run.py                                     # the loop, end to end
```

Python 3.10 or newer. Nothing else.

## Layout

```
precedent/          the tool: transcript readers, scan, checks, replay, claim emitter
precedent/_vendor/  the shared claim record and its two unit helpers, copied verbatim
research/           the experiments behind docs/research.md, run against a corpus you supply
examples/           a notes agent, its notes, the two imports that break it, and scan fixtures
demo/run.py         the loop, once, with its numbers
tests/              the suite
```
