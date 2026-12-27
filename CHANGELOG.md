# Changelog

## 0.10.0

- The two checks the paper called unmeasured are measured, and both are narrower than their names.
- `evidence`: the gold was taken from the run's own first used passage in experiment 5, so the
  check was scored against the artefact it checks. `research/gold.jsonl` now names the note that
  answers each question from the corpus, before any run, and experiment 5 reads it from there with
  every count unchanged. The check also reads the passages a recorded run already carries, so the
  five runs in `examples/runs` can be checked without an agent, so a recorded re-check can now
  come back red on `evidence` where it used to skip. On twelve runs with a gold it
  caught 1 of 3 wrong answers, passed 2 of 3 whose gold was retrieved and not used, and flagged 1
  of 9 right answers that came from a copy.
- `trap`: seven named wrong facts written before any run, one per superseded note, with the wrong
  answer produced afterwards by the extractive agent. It fires on 7 of 7 answers that repeat the
  named fact and passes 7 of 7 right answers. It had the defect `case-facts` was fixed for: a fact
  that is a number is now compared as a number, so 9000 matches 9,000 and three matches 3 (0 of 2
  to 2 of 2). The fix also raised the firing on a right answer that reports the old figure from 6
  to 7 of 7, and 5 of 7 wrong facts written in other words still pass it.
- Neither check can be a gate on this evidence; `docs/research.md` section 7 says what each one is.
- The section 7.2 table says which way each row runs. The trap firing on a right answer that reports
  the old fact is a 100% false-alarm rate on correct answers, not a success, and the table now says
  so instead of leaving the prose to undo it (#4).
- Section 7 says what the repository cannot show: the gold and the rubric are committed with the
  runs, so the order they were written in is the author's account, not something the tree proves.
  What the tree does show is that the gold differs from the passages the runs retrieved, which rules
  out deriving it from the answers (#5).
- `research/e7.py`, `research/e8.py`, `tests/test_checks.py`, `tests/test_research.py`.
- 176 tests.

## 0.9.0

- Experiment 6: can a graded run become a case? Four graded runs in the family and one file that
  is not graded. As it stands, zero of four are readable: every one exits 3 with "no row carries a
  verdict", which is the right answer rather than an empty result.
- With the verdict and gold columns named, one run becomes readable: 19 failures, 19 proposals,
  none naming a turn that was not a failure, 3 unanchorable, and 9 of the 16 anchored ones carrying
  a fact distinctive enough to matter. The gap is because the run carries no answer column, so the
  facts come from the gold minus nothing.
- The other shape cannot be rescued by a flag: naming `flagged` as the verdict inverts it and
  yields 20 proposals, none keepable. A grading label is not a fact anchor.
- `research/e6.py` scores a `propose` output against the run's own labels, counts a proposal for a
  right turn or a failure with no anchor as a false positive rather than filtering it, and takes
  the truth column when the run does not use the class/flagged shape. `tests/test_proposals.py`.
- 150 tests.

## 0.8.0

- One of the four baseline cases in experiment 5 was passing by omission: a refusal recorded as the
  right answer, with five of seven checks skipping and the case green on the two that ran. A change
  elsewhere, where a required check that cannot run makes a case unproven, is what surfaced it. The
  case is dropped by a rule written before the rerun, the per-kind detection counts are unchanged,
  and the finding is written into `docs/research.md` beside the numbers it affects.
- `research/e5.py` drops a question whose answer is a refusal, and says so in its output.
- 145 tests.
- Fix generated capture commands: run-derived values stay shell data, and option values stay values even when they begin with a dash. Earlier `propose` output containing shell syntax should be reviewed before running.

## 0.7.0

- `propose` takes `--verdict-field`, `--gold-field`, `--question-field`, `--answer-field`, `--trace-field` and `--id-field` for a run whose columns are named differently. A flag is a person saying which column is which, which is knowledge the tool cannot have; a name it does not know still gets the refusal, and a named column no row has is misuse.
- `propose` reads a graded run (an eval harness's results, one row per item with a verdict) and proposes the items marked not met, taking the gold from the run when it carries one and printing the capture command rather than writing a case. A run with no failures says it has none; a run whose rows carry no verdict exits 3, so nothing readable cannot read as nothing wrong.
- The precondition is now the first thing the README says: the harness is valid while the corpus
  is frozen, and when the corpus moves it is wrong in both directions at once. Three consequences
  follow it: re-capture on a legitimate change, read the maintenance list, and do not read CI reds
  on a live corpus as broken answers.
- `precedent check` reports a second list under the results: cases whose captured passage has
  changed since capture or is gone from the run. It is maintenance and not a verdict. It has no
  colour, no effect on the exit code, and it appears in `--json` as a separate `moved` key so it
  cannot be read as a check.
- `precedent recapture`: takes a new expectation from an answer about the current source. Dry run
  by default, `--apply` to write. The failure the case records is untouched, the old expectation
  moves into the case's `history`, the passages are refreshed so the maintenance list can clear,
  and it says loudly when the new answer drops a fact the case used to require, with the reason:
  if that is not acceptable, fix the agent, not the case.
- `precedent case.moved()` and `precedent case.recapture()`, the two functions behind those, and
  `tests/test_recapture.py`. 119 tests.

## 0.6.0

- Experiment 5, the harness's actual job: does a passing case go red when something real changes
  underneath it. Six edits to the corpus, each declared visible or blind before the run, counted
  over the cases that depend on the edited note and the ones that do not.
- It catches a deleted passage on 2 of 2 affected cases and a changed figure on 1 of 2, raises no
  false alarm on unaffected cases and none on a cosmetic edit, and catches nothing when a rule is
  inverted in the source with every string intact. The inverted-rule blindness is E3's finding at
  case level.
- One pre-registered prediction was wrong: the superseded-note case was declared blind and went
  red, for two reasons at once that the report cannot separate (a real regression in the agent's
  answer, and a gold id that no longer exists after a rename).
- The harness cannot tell a broken agent from a stale case: the check that fires on a changed
  figure fires whether the agent got worse or the policy legitimately moved. That false-alarm
  path was not exercised by this agent and is written down as unmeasured.
- Every detection came from `case-facts` and `evidence`, the string checks; `cited-numbers` and
  `word-floor` fired zero times on these answers. The check that failed as a correctness gate is
  the one that does the harness's job.
- The variant run, on the same notes without the stale copies so the answer tracks the source:
  a faithful reader that answers correctly about the new source turns 5 of 6 affected runs red,
  and every one of those reds means "this case is out of date" rather than "this agent is broken".
  The inverted rule stays green on both folders. The harness is correct while the corpus is
  frozen, and wrong in both directions once it moves.
- The stale-case question, answered without building anything: the source moving is recoverable
  from what the record already holds (the case keeps the passage text it was built on and the run
  carries the text now, compared as a `source moved` column), while whether the answer is worse
  needs a fresh expectation and so new data. The move signal is too coarse for a verdict: it
  fires on a typo fixed in a note a case merely retrieves.
- `research/e5.py` and `tests/test_regressions.py`, which run the whole experiment as a test.

## 0.5.0

- `fact` is now `case-facts` and `overlap` is now `answer-overlap`, in the check names and in
  the claim record (`expected-facts` becomes `case-facts`, same shape). The old names claimed a
  correctness question; the checks answer a reference question, and the rename is the fix rather
  than removing the only checks that fire on the demo's central failure.
- Experiment 3, `support`'s two halves apart: a changed number is caught 166 times out of 166,
  and a sentence with its meaning flipped is caught 0 times out of 44, because every word of it
  is in the passage. The number rule earns its place; the coverage floor is a vocabulary test.
- Experiment 4, the refusal phrase list: 23% of 60 ordinary answers contain one of the 15
  phrases by accident, and it matched 3 of 5 real refusals, missing the phrasing this agent
  actually uses. Both halves fail.
- The research doc ends with which checks survive the same treatment: one exactly (the number
  rule), three narrowed, one failed, two unmeasured, and the class conclusion that this is a
  regression harness rather than a correctness oracle.
- `support` is split into two checks that each say what they measure: `cited-numbers` (every
  number in a cited sentence is in the passage it cites, exact) and `word-floor` (most of a
  cited sentence's words are somewhere in that passage, a topical floor). The claim
  `cited-numbers-hold` (then called `answer-supported`) gates the first and nothing gates the
  second. Renaming one check was not
  enough while one half of it measured a different thing from the other.
- `docs/research.md` is rewritten as an argument: the question, why the obvious experiment is
  circular, what was measured and on what, the four results, what would falsify the conclusion,
  what the field should conclude, and the limits. It ends with the claim that a keyless check
  can tell you whether an answer still rests on what the case was built on and cannot tell you
  whether it is correct on data it has not seen.

## 0.4.0

- `docs/research.md`: what a keyless check can prove, stated so it can come back negative. For
  each check, what it claims, the corpus that would test the claim, and the bar it has to clear
  to stay. Four experiments designed, the first run.
- Experiment 1, on 25 real corrected turns: four of the six checks of the time cannot run at all on a
  conversational answer, and the two that can are scored against an expectation derived from
  the answer they are judging, so the obvious measurement reports 100% detection for any check
  including one that always passes. The experiment that settles it needs a set of alternative
  correct answers, which this repository does not have.
- Two of 25 corrections were factual errors a string check could name; seven were the answer
  addressing the wrong thing; sixteen were not failures of the answer. "The person corrected
  it" is not the label "the answer was wrong".
- Fixed: `fact` compared a derived fact to the raw text, and `anchors()` stores numbers with
  their commas removed and words in their stemmed form, so a case could fail its own right
  answer. Two of 25 real pairs did. `_has` now matches the substring, the stem and the
  comma-stripped number. Four tests, one of which asserts a case never fails its own right answer.
- `research/e1.py`, which reports availability, teeth and verdicts for any folder of
  transcripts, and states in its own output which of those numbers are circular.
- Experiment 2, on 20 quadruples from a public Q&A site selected by rules fixed before the
  fetch: a reference answer, a second correct answer by a different author, and a downvoted
  answer. the fact check passes the correct alternative 1 time in 20 and catches the wrong one 20
  times in 20; the overlap check passes 7 and catches 16. Both fail the bar set before the run, on false
  alarms alone. Teeth 20 of 20.
- They are kept and described differently rather than removed: what they answer is whether the
  answer came back to the facts the case was built on, which is a regression question, not a
  correctness one. The README calls them reference checks and says what they compare.
- The README states the two findings a user meets first: four of the six checks cannot run on
  conversational traffic at all, and a correction is a weaker label than it looks — 2 of 25
  corrections were factual errors, 7 were the answer addressing the wrong thing, 16 were not
  failures of the answer.

## 0.3.0

- The claim emitter moves to `basis/2`. Every claim carries a `mode`: a `gate` asserts that
  every unit passes, so a gate over part of its units is unproven, never supported.
- `case-classes` is now a completeness claim whose denominator comes from `CLASSES` in
  `precedent/case.py`, the same enum the case loader validates against, and a set that covers
  two of three kinds reports `incomplete`, exit 3, instead of a green line.
- A check that cannot run is written to the set's `not_attempted` with a reason rather than
  dropped: `refusals-hold` with no out-of-evidence case, and any check a case could not run.
- `precedent claim` prints the set state and the reason it is incomplete.
- The demo captures a near-miss case: a superseded policy note that makes the agent answer with
  a stale threshold. Its trap is proven to fire on a line that satisfies the fact check and is
  caught by nothing else, with both runs printed.
- `answer-supported` and `expected-facts` are gated over the cases that make a claim from a
  passage; an out-of-evidence case answers by refusing, so it is gated by `refusals-hold`
  instead. That is scope, and it is stated in `cannot_see` rather than left as a gap.
- Takes the corrected `basis/2` record, where the reason a set is incomplete is a list of
  strings that joins.
- `examples/other_agent.py`, a second agent that indexes sentences and scores differently, and
  `docs/second-agent.md` with the result: the three cases reproduce on it, because both
  failures are in the corpus rather than in the agent.
- `cases-pass` now states that it cannot see whether a run used the corpus the case was
  captured on, which a cross-setup replay showed matters.

## 0.2.0

- `scan` proposes cases from the turns where a person corrected the agent, and writes
  nothing. The proposal carries the person's own correction, the turn it corrects, why it
  matched, what the correction adds, and the `add` command that would capture it. The
  expected answer is the agent's own answer after the correction, or the correction itself
  when there is nothing after it.
- `add --turn N` freezes any exchange in a transcript, not only the last.
- Measured on 454 real user turns split by date: 76.2% of proposals were corrections before
  the two structural rules, 88.2% after, and 75.0% on the held-out slice both times. The
  held-out number did not move, so the rules are recorded as unproven rather than validated.
- A confidence field was built, measured and removed: on the held-out slice its highest
  ranked proposal was wrong.
- The demo captures a second case, a refusal control, so the set covers 2 of the 3 kinds of
  case it knows rather than claiming a coverage it does not have.

## 0.1.0

First version.

- `add` freezes one turn from a transcript as a case: messages JSONL, Claude Code session
  JSONL, or a question/answer object, detected rather than configured.
- `check` replays every case against any agent command, or re-checks the answers already
  captured. Five keyless checks, and a skip is never a pass.
- `claim` emits the results as `basis/1` claims, validated against the shared record's rules,
  with a `claim.md` that says why a case is red and what would make it green.
- The demo: a near-duplicate import that makes a notes agent answer from a truncated copy,
  captured, replayed red, fixed, replayed green.
