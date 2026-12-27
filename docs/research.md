# What a keyless check can prove about an agent

A negative result, measured. Eight experiments, seven corpora that the checks had no hand in
building, and one conclusion that survives them: a keyless, model-free check cannot tell a
correct answer from a wrong one on data it has not seen. What it can do is tell you whether an
answer still rests on what the case was built on.

Written 27 December 2026, in `precedent`, the tool that made the claim. It is one of a set of
small evaluation tools in this programme: `precedent`, `basis`, `undone`, `vault-bookmarks`,
`twice`, `trueline`, `swarmtest` and `cadence`. "This family" below means those repositories.

## Abstract

Seven keyless checks were put through eight experiments, each with its bar fixed before it ran.
Five of the seven cannot run at all on conversational answers: no citations, no retrieved
passages, no gold id, no named wrong fact. The two that can run flag most correct answers
written by other people (19 of 20, and 13 of 20), so their detection rates are an artefact of
saying no. The coverage half of the support check passed 44 sentences whose meaning had been
inverted, because every word of them was in the source. The refusal list matched 23% of
ordinary answers by accident and missed 2 of 5 real refusals. What survives without
qualification is exact string comparison against an exact source: a number in the passage, an
id in the retrieved set.

A fifth experiment then put the harness to its actual job, noticing that a passing case has
stopped resting on its source. On a frozen corpus it does that job: it catches a removed passage
on both cases that depend on it and raises no false alarm on the ones that do not. On a corpus
that changes under it, it is wrong in both directions at once. Given a faithful reader that
answers correctly about the new source, five of six affected runs came back red, every one of
them meaning "this case is out of date" rather than "this agent is broken"; and the one change
that actually inverted a rule stayed green, because a source can be edited in a way that keeps
every string. A sixth measured the other way in, from a run that already graded itself. On this family's own
graded runs the tool never gets as far as proposing: four tried, none carries a verdict column it
reads, and every one gets a refusal. With the column named, one run yields 19 proposals, none
naming a turn that was not a failure, and 9 carrying an anchor a wrong answer would not contain by
accident. **The harness is correct only while the corpus is frozen.** That, and the
inability to tell a stale case from a broken agent, is the failure mode that gets a harness
switched off. The conclusion is that this class of tool is a regression harness and
not a correctness oracle, and that the difference is worth stating in the tool rather than
discovered by its users.

The two checks the first version of this paper called unmeasured are measured here (section 7).
Neither can be a gate. The retrieval check names the cause of a failure only when the cause is
absence: on twelve runs it caught 1 of 3 wrong answers and passed 2 of 3, because the note that
answers the question was in the set and the agent answered from another passage. The trap is a
string test with a person's named fact: it fires on 7 of 7 answers that repeat the string, misses
5 of 7 paraphrases, and flags 7 of 7 right answers that report the old fact as history, which is
the same answer shape it exists to catch.

## 1. The question

> Given an answer that is wrong, a keyless check that reads only the answer, the passages and
> the right answer will say so, and it will not say so about an answer that is right but worded
> differently.

The second clause is the one that decides the first, and it can fail in two directions:

- **it fires on everything**, so a correct answer is reported as broken and the case set
  becomes noise;
- **it fires on nothing**, so every green is a green about string identity and says nothing
  about the agent.

A check worth keeping is right in both directions on answers it was not built from. That last
clause is the difficulty, and the first experiment is about what happens when it is dropped.

## 2. Why the obvious experiment cannot answer it

Take a turn a person corrected, call the answer before the correction wrong and the answer
after it right, derive the expected facts from the right answer, and see whether the check
fires on the wrong one.

It always does. `precedent/text.py:anchors()` takes the numbers and names and words that the
right answer has and the observed answer does not, by construction. So the fact check cannot
pass on the observed answer and cannot fail on the expected one, whatever the check does.
Measured on 25 real corrected turns: it fired on **25 of 25** wrong answers and passed **25 of
25** right ones. That is not a detection rate; it is the derivation.

The overlap check has the same shape from the other side: it scores the candidate against the
reference answer's own vocabulary, so the reference scores 1.0 on itself. It fired on 23 of 25
wrong answers and passed 25 of 25 right ones, and neither number means anything either.

This generalises past one experiment. Any measurement that derives its expectation from the
pair it is scoring will report 100% detection and 0% false alarms for any check, including one
that returns `pass` unconditionally. Such a number is worse than no number, because it looks
like evidence. **The expectation has to come from somewhere other than the answer being
scored** — from a person, or from a different run.

## 3. What was measured, and on what

Five things are measurable without a model, and they answer different questions.

| measurement | question | corpus it needs |
|---|---|---|
| availability | can the check run on this kind of answer at all | real answers |
| teeth | can the check go red on this pair, if the thing it checks is removed | one pair plus a deliberate break |
| discrimination | does it separate an answer from something that is not an answer | questions, or wrong answers, not written for the check |
| label agreement | was the answer actually wrong | a person's reading, against a rubric written first |
| regression detection | does a passing case go red when the source underneath it changes | a passing case set and a corpus you can edit |

Five corpora were used, none of them built by the author of the checks.

| corpus | what it is | why it is independent |
|---|---|---|
| C1, real corrections | 25 corrected turns from 458 user turns, 1 to 22 December 2026, private | the failures were labelled by the person living them |
| C2, alternative answers | 20 questions from money.stackexchange.com, fetched 27 December 2026, each with the top answer, a second correct answer by a different author, and a downvoted answer | every answer written by someone who has never seen the tool; the wrong ones labelled wrong by other readers voting |
| C3, paraphrases | 5 Wikipedia articles paired with their Simple English counterparts, fetched 27 December 2026, 117 sentences | two articles on one subject, written independently by different editors |
| C4, ordinary answers | 60 answers from C2 | prose that was never meant to be a refusal or a support claim |
| C5, a case set and its corpus | four passing cases over `examples/imported` at commit `68a01cd`, plus six edits to that corpus | the edits are declared as visible or blind before the run, and the agent is extractive, so the answer changes only because the corpus did |
| C6, a gold table and three corpora | fifteen fresh runs over `examples/notes`, `examples/imported` and `examples/stale`, five questions, plus the five recorded runs in `examples/runs` | the note that answers each question is named from the corpus in `research/gold.jsonl`, written before any run, not taken from the run |
| C7, near-miss pairs | seven questions on the shipped notes, each with a current note and a superseded one, the wrong fact written down before any run | the wrong answers are produced by the extractive agent from the superseded note alone; the wrong facts are knowledge, and section 7.2 says what that costs |

The bar, fixed before any result:

- **kept as a gate** at ≥80% caught and ≤10% false alarms, on at least 20 of each;
- **kept but not as a gate** between that and the removal line;
- **removed** above 25% false alarms, below 50% caught, or if it cannot run on the corpus at
  all. A check that always skips is not a check.

These numbers are a judgement, and they are the author's. They are stated here rather than
after the results so the results can be read against them. The same bar applies to C6 and C7, and
neither reaches twenty of each, so neither can make its check a gate on this evidence. What
section 7 reports is what each check does, and where it goes green while wrong.

## 4. Results

### 4.1 Availability: five of seven checks do not run on real traffic

| check | could run on, of 25 real answers |
|---|---|
| `case-facts` | 25 |
| `answer-overlap` | 25 |
| `cited-numbers` | 0 |
| `word-floor` | 0 |
| `refusal` | 0 |
| `trap` | 0 |
| `evidence` | 0 |

A conversational answer carries no `[n]` citations, no retrieved passages, no gold id and no
named wrong fact. Four checks are not weak here, they are absent. On this traffic the tool's
seven checks are two checks, and everything the other five claim is a claim about a corpus shape
the traffic does not have.

**What the person was actually correcting**, against a rubric written before the labels were
applied:

| label | count | what it means |
|---|---|---|
| `off-target` | 7 | the answer addressed something other than what was asked |
| `preference` | 5 | the answer was not wrong; the person wanted different content or a different next step |
| `new-business` | 5 | the message is a new request or question, not about the answer |
| `clarifies` | 4 | the question was ambiguous and the person restated it |
| `wrong-fact` | 2 | the answer asserted something the correction contradicted, with a nameable value |
| `declined` | 2 | a short no to an offer the answer made |

Two of 25 corrections were factual errors a string check could name (8%, 95% CI 2–25%). Seven
were failures of aim (28%, CI 14–48%), which none of these checks can see, because none
compares the answer to the question. Sixteen were not failures of the answer at all.

"The person corrected it" is therefore a weaker label than it looks. A corpus built by
collecting corrections and calling them failures would be wrong about two thirds of its own
members, and every check would be scored against a label that does not mean what it says.

### 4.2 Correct answers written by other people: the two runnable checks flag most of them

| | rate over 20 | bar |
|---|---|---|
| `case-facts` passes the correct alternative (all its facts) | 1 (5%) | ≥90% |
| `case-facts` passes the correct alternative (half its facts) | 5 (25%) | ≥90% |
| `case-facts` catches the wrong answer | 20 (100%) | ≥80% |
| `answer-overlap` passes the correct alternative | 7 (35%) | ≥90% |
| `answer-overlap` catches the wrong answer | 16 (80%) | ≥80% |

Teeth: deleting one fact from the reference turned the fact check red on 20 of 20, so it could
fire on this text and its silence would have meant something.

`case-facts` catches every downvoted answer and flags 19 of 20 correct ones. A check that says
no to 95% of correct answers and no to 100% of wrong ones is not discriminating; it is a
constant no with a little noise, and the detection column is an artefact of that.
`answer-overlap` is better and still flags 13 of 20 correct answers, which would turn a case set
red most times it met an answer it had not seen.

The strict rule is arguable, so the run reports a looser one: with half the facts counting, the
fact check still flags 15 of 20. Restricted to the four quadruples whose reference named five
facts or fewer, one alternative passes. The result is not an artefact of demanding every fact.

One non-circular number does favour the overlap check: a question put to it as if it were an
answer cleared the floor on 1 of 25 pairs (4%, CI 1–20%). So it is not merely rewarding topic;
it can tell an answer from a reply about the same subject.

### 4.3 The two halves of support: one exact rule, one vocabulary test

| | rate | bar |
|---|---|---|
| a sentence copied out of the passage passes | 200 of 200 (100%) | 100% |
| a Simple English paraphrase passes | 104 of 117 (89%) | ≥90% |
| a changed number is caught | 166 of 166 (100%) | 100% |
| a sentence with its meaning flipped is caught | 0 of 44 (0%) | ≥80% |

**The number rule earns its place exactly.** 166 of 166, no misses, no judgement calls. A
number in an answer either appears in the source it points at or it does not, and that is
decidable without a model.

**The coverage floor is a vocabulary test.** Swap `over` for `under`, `before` for `after`,
`more` for `less`, and the sentence passes every time, because every word of it is in the
passage: 0 of 44 caught. It also rejects 11% of faithful paraphrases. A floor that passes an
inverted sentence and fails a paraphrase is measuring which words are present.

### 4.4 The refusal list: too narrow and too broad at once

- **Precision**, on 60 ordinary answers: 14 contain one of the 15 phrases, 23%, against a bar
  of ≤5%. The offender is `can't`, which fires eight times in ordinary prose: "I can't
  completely agree with the tone of most of these answers" is not a refusal to answer.
- **Recall**, on real refusals from C1: of 949 agent answers, 42 mention a limitation in any of
  23 phrasings, and 5 have refusal as their whole point. The list matched 3 of 5 (60%, bar
  ≥80%). The two it missed are the phrasing this agent actually uses: "I don't have a confirmed
  answer for whether X, so I won't invent one."

Both halves fail. It is a list of phrases tuned to the demo's wording, not a check of how an
agent declines when it has no documents to cite. Five refusals is a small sample; the precision
number rests on 60 answers against a 5% bar and is the one with weight.

### 4.5 A control that cannot fail measures the corpus

The first run of the number rule reported 41% caught, and the control was wrong, not the check.
With a whole article as the passage, a number changed from 1960 to 1961 often appears elsewhere
in the article, so the rule was satisfied legitimately and the "miss" was the article's fault.
The control now counts only a change to a number the passage does not contain, and the rate goes
to 100%.

The same discipline caught a defect in the tool before any of this could be said: two of 25 real
pairs failed the fact check on their own right answer, because `anchors()` stores numbers with
their commas removed (`1237`) and words in stemmed form (`tendency`) while the check compared
them to the raw text. An answer saying `1,237` or `tendencies` failed a fact taken from itself.
Fixed, with a test that asserts a case never fails its own right answer.

## 5. Does the harness notice a change underneath a case?

Everything above measures what a check says about an answer. A regression harness has a
different job: a case passes, something real changes in the source, and the harness has to
notice that the answer no longer rests on what it used to. That job had not been measured.

Method. Questions are put to the notes agent against a clean corpus and every answer is green, so
each case is a passing case. One of the four was dropped for a while and then restored, and why is
the first result in this section: see "a case that was passing by omission" below. Then the corpus
is edited, the agent is run again on the same questions, and each case is checked against the new
run. The agent is extractive, so every change in its answer comes from the corpus edit and nothing
else. Detection is counted over the cases that depend on the edited note, and false alarms over the
cases that do not.

Each kind was declared before the run as one a keyless check can see, one it cannot, or one that
changes nothing.

| regression | said before | caught | false alarms | checks that fired |
|---|---|---|---|---|
| the cited note is deleted | see | 2 of 2 | 0 of 2 | `case-facts` 1, `evidence` 2 |
| the figure in the note changes | see | 1 of 2 | 0 of 2 | `case-facts` 1 |
| the sentence that supported the answer is replaced | see | 1 of 2 | 0 of 2 | `case-facts` 1 |
| the note is superseded and the old copy stays | blind | 2 of 2 | 0 of 2 | `case-facts` 1, `evidence` 2 |
| the rule is inverted, every string survives | blind | 0 of 2 | 0 of 2 | none |
| a note nothing depends on is added, a typo fixed | nothing | 0 of 3 | 0 of 1 | none |

Four things come out of it.

**It is not a constant.** It catches the deletion, it stays quiet on the cosmetic edit, and it
raises no false alarm on the cases a change does not touch. That is the shape a harness should
have, and it is worth saying because the previous four experiments found checks that answered the
same way to everything.

**It is blind to an inverted rule.** Swap `over` for `under` in the source and the agent answers
"Refunds under 500 need finance sign-off" while the case passes every check, because the number
and the words are all still there. This is experiment 3's finding at case level: the harness compares
strings to a source, and a source can be changed in ways that keep every string.

**One prediction was wrong, and it is instructive.** I declared the superseded-note case blind,
and it went red. It went red because the agent answered from the stale copy and dropped the
figure, which is a real regression, and because `evidence` could not find the gold file once it
was renamed, which is not a regression at all but a case that no longer matches the folder.
Both fired at once and the report cannot separate them.

**It cannot tell a broken agent from a stale case.** `case-facts` fires whenever the answer no
longer carries the strings the case recorded. That is the right signal when the agent got worse
and the wrong one when the source legitimately moved: an agent that answers "over 700" after the
policy changed to 700 is correct, and the case is out of date. This run did not exercise that
path, because the agent dropped the figure instead of updating it, so the number above is a
detection rate and not yet a false-alarm rate for legitimate source changes. A harness that cries
wolf on a policy update is a harness people switch off, and nothing here measures how often it
would.

### A case that was passing by omission

The baseline was four cases. Under a later change to what "passing" means, where a check that is
required and cannot run makes a case unproven, the fourth came back `unproven`, and the assertion
that every baseline case is green failed with `['pass', 'pass', 'pass', 'unproven']`.

It was `how many stages are there in hiring?`. The agent answered "I cannot find anything in these
notes that answers that", and five checks skipped: `case-facts` because the answer named no fact,
`cited-numbers` and `word-floor` because it carried no citation, `refusal` because the case was
recorded as in-evidence, and `trap` because no wrong fact was named. Only `answer-overlap` and
`evidence` ran, and both passed, so the case was green.

**There were two faults under it, and they are different.** The note does answer the question:
`hiring.md` says "Two stages: a work sample, then a conversation with the team". The agent refused
anyway, because its term matching needs two question terms in the note body, the note's title is
stripped out of the body before matching, and only "stages" is left to hit. That is a real bug in
the example agent, and the harness found it by holding a case that said the answer was a refusal.

The second fault is the one that belongs to this programme. The case was captured from a single
run, and that run's answer became the expectation, so a refusal to a question the corpus answers
became the right answer and the case passed by construction. That is experiment 1's circularity in
the capture step, and it survived four experiments because a case that skips most of its checks
still reads as green. The circularity was not eliminated by the experiments; it moved into the
tool's input.

The tool's part is that a green over two of seven checks looked exactly like a green over seven. The
required-check change is what made the difference visible, and it is the best argument for that
change: the experiment measuring whether the harness can be trusted contained a case that was
passing by omission, and only a change to what passing means could reveal it.

The case was dropped rather than repaired, by a rule written before the rerun: a case is only a case
if the agent answered it. A refusal to a question its own corpus answers is a failure, and a failure
recorded as the expectation is not a passing case. While it was dropped nothing else moved: it was not
one of the two cases any refunds edit touches, so every per-kind detection count was unchanged, the
cosmetic row's denominator went from three cases to two, and its `source moved` figure from 1 of 3
to 0 of 2, because the case that moved was the one dropped. Those are the numbers of the drop, kept
here because they are what the case cost while it was out.

Two fixes landed after the rule was written, both in the example agent rather than in the checks: a
note's title counts as part of the note when matching, and a fact anchor can be a word-number like
"Two". The question is back with a real answer and a real anchor, and it is the first case in the
set captured from a failure the harness found rather than one a person had already noticed. With it
back, the counts in the tables above return to what they were before the drop, measured rather than
predicted: 4 of 4 green, 0 of 2 false alarms, 3 cases touched by the cosmetic edit, 1 of 3 moved.
The rule that drops a refused question is unchanged and now keeps this one, because the agent
answers it.

**The rule drops nothing on either shipped corpus, and that is worth stating rather than
leaving to be discovered.** `research/e5.py` reports four questions and an empty `dropped` list
on both `examples/imported` and `examples/notes`, baseline 4 of 4 green on each at `5ad7712`, with
the corpus unchanged from `68a01cd`, so every count in the tables above holds whether or not the
rule exists. To exercise it, one question the notes
cannot answer, `what is the parental leave policy?`, was added to the same set: the rule dropped
exactly that one, 1 of 5, and left the four cases and every per-kind count in the tables
unchanged. With the rule disabled the same run reports five cases, the fifth `unproven` rather
than green, no detection count moved, and the false-alarm denominators on the five kinds that
touch the refunds notes rose by one, 0 of 2 to 0 of 3. So the rule changes no number this
document reports. What it changes is that a corpus holding a question the agent cannot answer
fails the baseline instead of losing a case quietly. The only trace of a removal is the
`dropped` list, and `tests/test_regressions.py` asserts it is empty on both corpora, which is
what stops a removal from passing as a green.

### The variant: a faithful re-reader, and the false-alarm rate

The first run used the demo folder, where twelve stale truncated copies of one note sit beside it
and the agent's answer can move for reasons that have nothing to do with the edit. That measures
detection. It does not measure what happens when the source legitimately changes and the agent
answers correctly about the new source, which is the question every corpus that changes under the
tool will ask. So the same six edits were run against `examples/notes`, the same notes without the
stale copies, where the answer tracks the source.

| regression | said before | caught | false alarms | source moved |
|---|---|---|---|---|
| the cited note is deleted | see | 2 of 2 | 0 of 2 | 2 of 2 |
| the figure in the note changes | see | 2 of 2 | 0 of 2 | 2 of 2 |
| the sentence that supported the answer is replaced | see | 1 of 2 | 0 of 2 | 2 of 2 |
| the note is superseded, old copy stays | blind | 2 of 2 | 0 of 2 | 0 of 2 |
| the rule is inverted, every string survives | blind | 0 of 2 | 0 of 2 | 2 of 2 |
| a note nothing depends on is added, a typo fixed | nothing | 0 of 3 | 0 of 1 | 1 of 3 |

Every one of those five reds is a correct answer. Where the figure moved the agent answered
"Refunds over 700 need finance sign-off", which is true of the new source, and the case was out
of date. Where the note was superseded it answered "over 750" from the new file. Where the
supporting sentence was replaced and where the note was deleted, it refused, which is the right
behaviour when the note no longer answers the question. So on a corpus that changes, the harness
reports five reds that mean "this case is out of date", and reports green on the one edit that
actually inverted the rule.

That is the sharpest statement this measurement supports, and it is not the one I expected:

> The harness is correct while the corpus is frozen. When the corpus moves, it is wrong in both
> directions at once: red for answers that are right about the new source, green for a rule that
> the source no longer says.

### Is a stale case distinguishable from a broken agent?

Not built, and the paragraph on the move signal below says why. The narrower question was whether
the distinction is recoverable from
what the record already holds. Half of it is.

**The source moving is recoverable, with no new data.** The case stores the passage text it was
built on; the run carries the text now; comparing them is the `source moved` column. It reads
2 of 2 for every kind that edits the note a case depends on, 0 of 2 when a new file takes over
(the gold name is simply gone, which is also a move), and 1 of 3 for a typo in a note three cases
only retrieve: the signal follows the passage the case was built on, not every file in the folder.
That 1 of 3 is the hiring case, whose gold passage is the note the typo edit touches; while the case
was dropped the figure read 0 of 2, and it is worth seeing that the number followed the case rather
than the folder. No new field, no new capture.

**Whether the answer is worse is not recoverable.** That needs an expectation for the new source,
which is a person or a known-good run against the new corpus: new data, and the cost is one
re-capture per affected case. The person maintaining the corpus pays it every time the corpus
legitimately changes, which is exactly when they are least inclined to.

**And the move signal is too coarse to be a verdict.** It fires on a typo fix in a passage a case
merely retrieves. Used as a third verdict it would replace one wrong red with another, which is
why the honest answer today is that the tool should stay quiet rather than guess, and why nothing
was built.

**And the check that did the work is the one experiment 2 rejected.** Every detection came from
`case-facts` or `evidence`, the string checks. `cited-numbers` and `word-floor` fired zero times,
because these answers carry no numbers and their sentences are quoted verbatim. The check that
failed as a correctness gate is the check that does the harness's job, which is the whole reason
the claim was renamed rather than deleted.

## 6. Can a graded run become a case?

Everything above measures a case the tool was given. A graded run is the other way in: an eval
harness has already marked each item met or not met, and that label is cheaper than a person's
correction because the harness wrote it per item, at the moment it graded. `precedent propose`
reads such a run and prints a capture command for each item it thinks is worth keeping.

The question is whether those proposals are ones a person should capture. Four graded runs were
found in this family, and one more file that is not a graded run at all.

| run | rows | failures by its own label | verdict column | as-is |
|---|---|---|---|---|
| `undone/results/blind-run-1.verdicts.jsonl` | 60 | 30 | `flagged` against `class` | exit 3 |
| `undone/results/blind-verdicts-run1.jsonl` | 60 | 30 | `flagged` against `class` | exit 3 |
| `undone/results/blind-verdicts.jsonl` | 126 | 65 | `flagged` against `class` | exit 3 |
| `vault-bookmarks/.../falsifier-anchor-per-item.json` | 30 | 19 | `exact` | exit 3 |
| `vault-bookmarks/.../falsifier-elliptical-per-item.json` | 40 | - | none | not a graded run |

The numbers are for `undone` at commit `66c17e2` and `vault-bookmarks` at commit `db71749`, the
commits those working trees were on when the runs were read. Both trees were clean, so the files
are the ones those commits hold, and these are their sha256 sums, first eight characters, so a
reader can check the exact bytes rather than trusting a path:

```
undone/results/blind-run-1.verdicts.jsonl        a966e37c
undone/results/blind-verdicts-run1.jsonl         ffb62fdc
undone/results/blind-verdicts.jsonl              36377e26
vault-bookmarks/.../falsifier-anchor-per-item.json  7538923e
```

**As it stands, zero of four.** Every one exits 3 and says "nothing to propose from: no row
carries a verdict", which is the right answer: none of those columns is a verdict the tool reads,
and guessing that `exact` means met would be the tool inventing a fact about somebody's harness.
The funnel's failure is here, one step before proposals can be wrong: on this family's own graded
runs, the tool never gets as far as proposing.

**With the column named**, `--verdict-field exact --gold-field gold_phrase`, the retrieval run
becomes readable and the numbers are real.

**Of 19 proposals, 9 carried an anchor a wrong answer would not contain by accident.** That is
the number to take away: 47%. The looser rule, an anchor of any kind, gives 16 of 19 and 84%, and
a reader who stops at 84% will over-trust this.

| | count |
|---|---|
| items | 30 |
| failures by the run's own label | 19 |
| proposals | 19 |
| proposals naming a turn that was not a failure | 0 |
| proposals with no fact anchor | 3 |
| proposals with an anchor | 16 |
| of those, an anchor that is a number, a name, or a word of eight letters or more | 9 |

The gap between 16 and 9 is the finding, and it has a cause: **the run carries no answer column.**
Facts are derived from the gold minus the wrong answer, and with no wrong answer the subtraction
does nothing, so what comes back is the gold's own words. `project`, `navigation` and `philosophy`
are not anchors, they are vocabulary, and a case checked by them passes almost anything. A graded
run that keeps its grades and drops the answers it graded produces proposals that are anchorable
in form and weak in substance.

**And the undone shape cannot be rescued by a flag.** There the run's decision and the run's truth
are two different columns: `flagged` is what the agent said, `class` is what was true, so met means
the two agree. Naming `flagged` as the verdict does not fix it, it inverts it: `flagged: false`
reads as a failure, so the tool proposes the clean items. Measured, that is 20 proposals and none
keepable, 11 naming turns that were not failures and 9 with no anchor. A flag is a person saying
which column is the verdict; it is not a licence to name a column that is not one.

The derived rule would not help either, and this is the sentence to publish: **a grading label is
not a fact anchor.** Those rows carry a decision, a class, an answer and a reason, and no gold, so
even a correct derivation of met from the two columns leaves every proposal unanchorable. The
expected number for that shape, stated before anybody builds it, is zero keepable proposals, and
the nearest available proxy, naming `flagged` directly, gave exactly zero out of twenty.

## 7. The two checks that were claims

Sections 1 to 6 measured five checks and left two. `trap` was "unmeasured. It cannot be derived
without circularity, so it needs a person's named wrong fact, and no corpus of those exists here".
`evidence` was "unmeasured. It is deterministic and the only true retrieval check, and it has never
been run against a set of runs with gold files recorded". Both sentences were the admission that
part of the family was a claim rather than a check. Both are measured here, and both come out
narrower than their names.

The bar is the one fixed in section 3. Neither corpus reaches twenty of each, so neither check can
be a gate on this evidence. What follows is what each check does, and where it goes green while
wrong.

### 7.1 `evidence`: the note was in the set

Two things were missing, and neither was a corpus.

**The gold.** Experiment 5 took it from the run's own first used passage, so the check was scored
against the artefact it checks: a run that retrieved nothing would still have passed its own gold.
`research/gold.jsonl` names the note that answers each question from the corpus, written down
before any run. Experiment 5 now reads its gold from that file, and every count in section 5 is
unchanged, which is the check that this was a fix and not a re-scoring.

**The run.** A recorded transcript carries the passages it retrieved, but the check read only an
agent's `used` list, so it skipped on every recorded run. It now reads both. The five runs in
`examples/runs` can be checked without running an agent, and one of them is a retrieval failure
that no fresh run was needed to find.

The corpus is the three folders the repository ships: `notes` (clean), `imported` (twelve
truncated copies of one note) and `stale` (a superseded 2024 policy beside the current note). Five
questions, one of them out-of-evidence, so fifteen fresh runs. Each answer is labelled right or
wrong against the current note by the rubric in `research/e7.py`: right when the sentence it quotes
answers the question as the current note answers it, wrong when it quotes a superseded or truncated
copy, or drops the fact the question asks for.

**What the tree cannot show.** `research/gold.jsonl` and the rubric are committed with the runs
that score against them, and a file committed with a run is consistent with being written before it
and with being written after it. So the ordering is the author's account of how the work was done,
not something a reader can check. What the tree can show is that the gold was not read off the
answers, which is the defect this section says it fixed: `approve-stale`'s transcript lists
`policy-2024.md` first, and the gold for that question is `refunds.md`. A gold derived from what
the runs retrieved would have named the other file.

Of the twelve runs that have a gold:

| | answer right | answer wrong |
|---|---|---|
| the gold was retrieved | 8 | 2 |
| the gold was not retrieved | 1 | 1 |

- **It caught 1 of 3 wrong answers.** The one it caught is the near-duplicate import: the agent
  retrieved three truncated copies and never the note the case names.
- **It passed 2 of 3 wrong answers.** Both are the stale corpus: the current note was retrieved
  second and the agent answered from the superseded one. Retrieval succeeded, the answer did not
  rest on what was retrieved, and this check has nothing to say about that.
- **It flagged 1 of 9 right answers.** On the imported corpus the agent answers "how much can the
  support lead approve" correctly from a truncated copy whose name is not the gold's. The check
  compares file names, so a right answer from a copy is a missing passage.

The five recorded runs say the same thing without an agent: `clean` and `approve-clean` pass,
`import` fails and is the failure it should be, `approve-stale` passes with a wrong answer, and
`refusal` skips for want of a gold.

**What it is.** The passage the case names was in the set the run retrieved. That is a fact about
retrieval, and it is the only check here that can name a retrieval failure as a retrieval failure.
It is not a statement that the answer rests on that passage, and on this corpus it went green on
2 of 3 wrong answers because the right note was present and unused.

### 7.2 `trap`: a named fact, compared as a string

A trap cannot be derived. Derived from the pair being scored, it fires by construction (section
2). Derived from the wrong answer, it fires on that answer by construction. So it needs a person's
named wrong fact, and the question was whether a corpus of those can exist without the person who
builds it also being the person who knows the answer the check is supposed to catch.

It can, in the only sense that matters, and the distinction is worth stating. A named wrong fact
is knowledge: whoever writes "250" down knows the right answer is 500, and no design removes that.
What the design has to avoid is deriving the wrong fact from the answer being scored, because that
is what makes the number meaningless. `research/e8.py` writes seven wrong facts down before any
run, one per superseded fact, and the wrong answer is produced afterwards by the extractive agent
from the superseded note alone. The builder knows the answer; the builder does not read the answer
before naming the fact. As in 7.1, that ordering is the author's account: the wrong facts and the
runs are committed together, so the tree shows the wrong answers came from the superseded notes and
not from the facts, but not which was written first.

The corpus is seven questions on the shipped notes, each with a current note and a superseded one
that states one fact differently: 250 for 500 in both refund questions, three stages for two,
triples for doubles, 25 for 29, 9,000 for 12,000, and two retries for three.

| | now | before this change | which way is good |
|---|---|---|---|
| fires on the answer that repeats the named fact | 7 of 7 | 6 of 7 | high: the check caught a wrong answer |
| passes the right answer | 7 of 7 | 7 of 7 | high: no false alarm |
| a wrong fact in other words | 2 of 7 | 2 of 7 | high: the paraphrase is caught; it catches 2 of 7 |
| a number written another way | 2 of 2 | 0 of 2 | high: the fact was caught in the form it was written |
| fires on a right answer that reports the old fact | 7 of 7 | 6 of 7 | **low: every one is a false alarm on a correct answer** |

**It had the defect `case-facts` was fixed for.** The check compared substrings, so a case naming
`9000` stayed green on an answer that said `9,000`, and a case naming `three` stayed green on `3
stages`. Section 4.5 reports the same defect in the fact check, fixed there and not here. It is
fixed here now: a fact that is itself a number is compared as a number, and a count written as a
word is compared with its digits. The measurement went from 0 of 2 to 2 of 2 on the two number
forms. The fix is not free: the same change raised the firing on a right answer that reports the
old figure from 6 to 7 of 7, because 9,000 in that answer is now recognised as the fact it is.

**The one thing it does that nothing else does is also the thing it gets wrong.** A near-miss case
exists to catch an answer that carries the right fact and the wrong one: "Anything under 500 can
be approved by the support lead, and the 2024 policy said 250." The fact check passes that line,
because every fact the case names is present, and only the trap fires. Measured across the seven
items, a right answer that also reports the old figure is flagged 7 of 7, and the fact check
passes 7 of 7 of them. So the trap cannot tell a wrong fact asserted from a wrong fact reported.
Both are the same string, and the question the README asks of this check ("does the answer repeat
a wrong fact the case names") is broader than what it measures ("contains the string"). The
check's own failure line now says "contains" rather than "repeated", because that is what it can
see.

**And it cannot see the fact in other words.** Five of seven paraphrases pass it: "goes up
threefold" is not "triples", "two hundred and fifty" is not "250". The two it caught kept the word.

**What it is.** A string test with a person's named fact. It earns its place on a mixed answer,
where every other check passes and the wrong value is still there. It cannot be a gate, and a case
that names a wrong fact is only safe where the right answer does not mention that fact at all.

## 8. What survives

| check | verdict |
|---|---|
| the number rule inside support | **survives as claimed.** 166 of 166 changed numbers caught, exact, keyless |
| `case-facts` | survives only narrowed: 1 of 20 correct alternatives passed it, so it can say whether an answer came back to the case's facts, not whether it is right |
| `answer-overlap` | survives only as a floor: 7 of 20 correct alternatives passed, but a question cleared the floor 1 time in 25, so it does catch "this is not even an answer to the question" |
| `word-floor` (support's coverage half) | fails: passes inverted meaning 44 times out of 44, rejects 11% of faithful paraphrases |
| `refusal` | fails both ways: 23% of ordinary answers match a phrase, 60% of real refusals do |
| `trap` | measured and narrow: fires on 7 of 7 answers that repeat the named string, misses 5 of 7 paraphrases, and flags 7 of 7 right answers that report the old fact. A string test with a person's named fact, not a correctness check (section 7.2) |
| `evidence` | measured: caught 1 of 3 wrong answers, passed 2 of 3 whose gold was retrieved and not used, and flagged 1 of 9 right answers that came from a copy. It says whether the named note was in the set, not whether the answer rests on it (section 7.1) |

One thing survives as a whole rather than as a part: the harness notices a removed passage and a
changed figure on the cases that depend on them, and raises no false alarm on the ones that do
not. It is blind to a rule inverted in the source, and it cannot tell a broken agent from a case
that has gone stale. Both of those are in section 5.

The pattern is not that these checks are bad. It is that each answers a narrower question than
its name implies, and the narrowing is always the same one:

> A keyless check can tell you whether an answer still rests on what the case was built on. It
> cannot tell you whether an answer is correct on data it has not seen.

What survives without qualification is exactly what compares an exact string to an exact
source: a number, an id. That is a regression harness, and it is worth having.

## 9. What would falsify this

The claim is not "keyless checks are impossible". It is narrower, and these would break it:

1. **A keyless check that compares structure rather than strings.** Arithmetic consistency
   (a total that equals its parts), a date that follows from the dates around it, a unit that
   converts. If one of those clears the same bar on C2, the class conclusion is too strong and
   the conclusion becomes "string comparison is not enough" rather than "keyless checks cannot
   judge correctness".
2. **A corpus where correct alternatives are guaranteed equivalent.** C2's alternatives are
   other people's answers to the same question, which can legitimately cover a different aspect.
   If the same measurement on a corpus of verified-equivalent answers showed ≥90% passing, the
   fact check would stand in that domain and the failure would be attributed to the corpus.
3. **A traffic mix where the failures are mostly factual.** C1 is conversational and mostly not
   about correctness. On document question answering, where answers are short and facts are
   numbers, the ceiling could be far higher than 8%.
4. **A stale-case signal that is not coarse.** The false alarm rate is measured above and it is
   high: five of six affected runs on a faithful reader. What is missing is a way to say "this
   case is out of date" that does not also fire on a typo in a note a case merely retrieves. A
   design that separates those two without new data would change the conclusion above; nothing
   here does.
5. **Two readers agreeing on the labels.** If independent readers disagree about whether an
   answer was wrong, the label is not stable enough to score anything, and the corpus has to be
   built differently: failures named by whoever noticed them, with the wrong value written down.
6. **A corpus of wrong facts that real answers contained.** Section 7.2 measures the trap on wrong
   facts written before the run. If a fact named from one person's answer caught the same wrong
   fact in another person's words, the limitation there would be a limitation of that corpus and
   not of the check. Nothing here tests it, and it is the cheapest missing experiment.

## 10. What the field should conclude

1. **A tool that replays captured failures is a regression harness.** Say so in the first
   paragraph. The failure mode of not saying so is specific: users read "checks" as "correctness"
   and trust a green that only means "the answer has not changed back".
2. **Build checks that compare an exact string to an exact source.** Numbers, ids, dates, names,
   currency amounts. Those are decidable without a model, they were the only thing that passed
   here, and they catch the failure that matters most in document work: a fluent answer quoting
   a real passage with the wrong number in it.
3. **Do not ship a claim called "supported" or "correct" without an alternative-answer corpus.**
   The corpus is the whole experiment. Without one, every published precision number about a
   checker is a tautology, including the flattering ones.
4. **Publish the negative result.** The family of tools this came from each implies more than it
   measures. A set of tools that each imply a correctness oracle is worse than one tool saying
   plainly that it remembers failures and compares strings.
5. **The missing artefact is a corpus of alternative correct answers.** Two correct answers per
   question, written independently, is the only way to measure whether any checker tells right
   from wrong. Public Q&A with two accepted answers is the cheapest source and it is what
   experiment 2 used. Nobody publishes this corpus, and until someone does, claims about
   keyless checkers rest on the author's own answers.

## 11. The thread

The mistakes in this document have two shapes. The common one is a check measuring something
other than what its name claimed: `case-facts` measures whether an answer came back to a case's
facts, not whether it is right; the support floor measures which words are present, not whether the
sentence means them; `refusal` measures whether a phrase appears, not whether the agent declined;
`evidence` measures whether the gold source file is in the retrieved set, not whether the answer rests on it;
`trap` measures whether a wrong string is present, not whether the answer asserted it, which is why it
flags a right answer that reports the old figure as readily as a wrong one that repeats it.
Each is a narrower question wearing a broader name, and the numbers here answer the narrow question.

The second shape is a piece of the record mistaken for a piece of the world: a grading label taken
for a fact anchor, a citation's ordinal taken for a fact, a refusal recorded as the right answer, a
note's title cut off and then reported as a note that says nothing, a rule about what counts as a
case applied only to the corpus it was written against.

Both are worth naming because each looked like a detail of its own experiment, and neither was
visible from inside the experiment that contained it. The first shape turned up elsewhere in this
family: in `cadence`, cardio art is picked by a regex over the exercise name
(`library/tools/build_library.py`, `refine_pictogram`), with `run` as the fallback, so the drawing
is decided by the words in a name rather than by the movement, and `library/INTEGRATION.md` records
the consequence, that two different cardio machines can look the same. A check is only as good as
its ability to say which of the two it is holding.

## 12. Limits

- C1 is one person's private traffic, read by the author of the checks. The rubric is printed;
  applying it again by someone else is the cheapest check on the check.
- C1's corpus was rebuilt from the observation store for this run: 458 user turns and 25
  proposals, against 454 and 29 in the scan measurement's own build of the same period. The two
  builds are not identical and the difference is not reconciled here.
- C2 is twenty questions from one site and one subject. The selection rules are written down and
  the script takes any quadruples file; it has not been run on another site.
- Experiment 6 rests on one readable graded run out of four. The other three are a different shape, and
  the statement about that shape is a derivation that was deliberately not built.
- Experiment 5 is four cases over one small corpus and six regressions. Its per-kind counts are one and
  two, which is enough to see which kinds are visible and not enough to quote as a rate.
- C3 is five article pairs and C4 is sixty answers. The rates are reported with their counts
  because the intervals are wide.
- Everything is English, and every corpus is prose. Tables, code and structured output were not
  measured, and a check that compares numbers may well do better there.
- C6 is one agent, three corpora and five questions, and the labels are the author's reading of
  fifteen answers. The two checks it measures get counts of one and two, not rates.
- C7 is authored for the purpose. It gives the trap's mechanics and its two failure modes, and it
  is not a detection rate: no corpus of wrong facts that real answers actually contained exists
  here. C1 holds two, and naming them from the answers that carried them is the circularity in
  section 2.
- `evidence` compares file names. A gold that is renamed, or a copy that carries the same
  sentence, is a missing passage to it, and section 7.1 measures one right answer flagged that
  way. Comparing passage text instead would pass a truncated copy, which is worse.
- The trap's number comparison is still a comparison of exact values. It cannot see 9,000 written
  as "nine thousand", and it cannot tell a fact asserted from a fact reported.

## 13. Reproduction

```console
$ python3 research/e1.py path/to/transcripts              # availability, teeth, verdicts
$ python3 research/e1.py path/to/transcripts --labels my-labels.jsonl --detail
$ python3 research/e2.py quadruples.jsonl --detail        # answers written by other people
$ python3 research/e3.py articles.jsonl                   # the two halves of support
$ python3 research/e4.py answers.jsonl --refusals labelled.jsonl
$ python3 research/e5.py --detail                          # regressions under a passing case
$ python3 research/e6.py --run graded.jsonl --proposals propose-output.txt --truth-field exact
$ python3 research/e7.py --detail                          # the retrieval check, gold named from the corpus
$ python3 research/e8.py --detail                          # named wrong facts, and what the trap does with them
```

C2's twenty question ids and links are in `research/e2-sources.txt`; the answers are not copied
into this repository. E7 and E8 run the notes agent on the folders the repository ships, so both
reproduce with no network and no fixture outside the tree; E7's gold is `research/gold.jsonl`. C3 is two API calls per topic to Wikipedia and Simple English Wikipedia.
C1 is private and will not be published, so its numbers cannot be reproduced from here; the
script and the rubric run on any folder of transcripts, which is the part that transfers.

The experiments are in `research/`, the checks in `precedent/checks.py`, and the record they
write into is `basis/2`.
