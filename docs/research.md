# What can a keyless check prove?

A programme for turning "the checks caught these three things and missed the rest" into a
finding, with the first experiment run and its result. Written 27 December 2026.

The short answer, from two experiments: **on real conversational traffic, two of the six checks
can run at all; neither can be scored by the obvious experiment, because that experiment is
circular; and measured properly, against correct answers written by people who never saw these
checks, both flag most of them.** They are reference checks, not correctness checks. The rest
of this page is the question, the proof that the obvious experiment cannot answer it, the
corpus each check would need, the bar it has to clear, and both results.

## The question, stated so it could be wrong

> Given an answer that is wrong, a keyless check that reads only the answer, the passages and
> the right answer will say so — and it will not say so about an answer that is right but
> worded differently.

Stated that way it can fail in two directions, and both failures are worth knowing:

- **it fires on everything**, so it marks a correct answer as broken and the case set becomes
  noise;
- **it fires on nothing**, so every green is a green about string identity and says nothing
  about the agent.

A check that is worth keeping has to be right in both directions on answers it was not built
from. That last clause is the whole difficulty, and the first experiment is about what happens
when it is dropped.

## Why the obvious experiment cannot answer it

The obvious experiment: take a turn a person corrected, call the answer before the correction
wrong and the answer after it right, derive the expected facts from the right answer, and see
whether the check fires on the wrong one.

It always does. `precedent/text.py:anchors()` takes the numbers and names and words that the
right answer has and the observed answer does not — by construction. So `case-facts` cannot pass on
the observed answer and cannot fail on the expected one, whatever the check does. Measured on
25 real corrected turns (Experiment 1 below): `case-facts` fired on **25 of 25** wrong answers and
passed **25 of 25** right ones. That is not a detection rate. It is the derivation.

`answer-overlap` has the same shape from the other side: it scores the candidate against the
reference answer's own vocabulary, so the reference answer scores 1.0 on itself. It fired on
23 of 25 wrong answers and passed 25 of 25 right ones, and neither number means anything
either.

This matters beyond one experiment. Any measurement that derives its expectation from the pair
it is scoring will report 100% detection and 0% false alarms, for any check, including one
that returns `pass` unconditionally. A number produced that way is worse than no number,
because it looks like evidence.

**What has to be true for a check to be measurable:** the expected value must come from
somewhere other than the answer being scored. Two sources qualify — a person, or a different
run that was not the one being judged. The corpus that makes this possible is a set of
*alternative correct answers*: the same question, answered right, in different words. This
repository has none, and the demo cannot supply one, because every expected answer in it was
written by the same person who wrote the checks.

## What can be measured without a model

Four things, and they are worth separating because they answer different questions.

| measurement | question | needs |
|---|---|---|
| availability | can the check run on this kind of answer at all | a corpus of real answers |
| teeth | can this check go red on this pair, if I break it on purpose | one pair, plus a deliberate break |
| discrimination | does it separate an answer from something that is not an answer | questions, or wrong answers, that are not the reference |
| label agreement | was the answer actually wrong | a person's reading, recorded as a rubric |

Availability and teeth are cheap and are what Experiment 1 measured. Discrimination is
partially measurable (a question put to the check should not pass). Label agreement is the one
that decides how much any of this is worth, and it is measured by a person, not a check.

## The checks, one at a time

The corpus named in each row is the one that would test the claim. "Alternative answers" means
correct answers to the same question, worded differently, written by someone other than the
person who wrote the check.

| check | what it claims | what it actually compares | corpus that would test it | keep if |
|---|---|---|---|---|
| `case-facts` | the answer contains the facts that make it right | substring, stem and comma-stripped-number containment of strings taken from a reference answer | 20 wrong answers that contain the right strings, plus 20 correct alternatives that word them differently | ≥80% of the wrong caught, ≤10% of the alternatives flagged |
| `answer-overlap` | this is the same answer, not a different one that sounds like it | share of the reference answer's distinct stemmed terms present in the candidate, floor 0.5 | 20 correct alternatives (must pass) and 20 wrong answers on the same topic (must fail) | ≥80% / ≤10%, and a question put to it must not clear the floor |
| `support` | every sentence is in the passage it cites, numbers included | 50% word coverage of the sentence against the passage, plus every number present | cited sentences from real runs, each with one number changed (must fail) and one word replaced by a synonym (must pass) | 100% of changed numbers caught, ≤10% of faithful paraphrases flagged |
| `refusal` | on a question the passages do not answer, it said so | 15 fixed phrases as substrings | real refusals from real agents (must match), and real answers (must not) | ≥80% of real refusals matched, ≤5% of real answers matched by accident |
| `trap` | the answer repeats a wrong fact the case names | substring containment of a string a person chose | a corpus where the wrong fact is known independently of the answer being scored | fires on the mixed line, silent on the corrected one, and the string is not a legitimate fact elsewhere |
| `evidence` | the run retrieved the passage that answers it | id membership in the run's retrieved set | 20 runs with a gold passage a person named | 100% agreement with a person reading the retrieved set |

Two of these are already known to be weak in one direction and it is written down nowhere:
`case-facts` compares strings (a different word for the same thing fails it), and `support`'s 50%
floor was ported from vault-bookmarks and has never been measured for false alarms on a
paraphrase. `trap` cannot be derived at all — a trap taken from the wrong answer is circular
for the same reason `case-facts`'s anchors are, so it needs a person who knows what the right answer
was.

## The bar, stated before the results

A check is **kept as a gate** when, on at least 20 labelled failures of its kind and 20
alternative correct answers, it catches ≥80% and flags ≤10%.

It is **kept but not as a gate** — reported as a warning, not written to a claim's `supported`
set — when it is between that and the removal bar.

It is **removed** when it flags more than 25% of correct alternatives, catches fewer than 50%
of the failures it claims, or cannot run on the corpus at all. A check that always skips is
not a check; the README already says a skip is never a pass, and this is the same rule applied
to the check itself rather than to a case.

These numbers are a judgement, not a law. 80/10 is where a gate stops being worth the red it
prints: one failure in five missed is not a gate, and one correct answer in ten flagged makes
the set noisy enough that people stop reading it. The removal bar is looser because a noisy
check that is never wrong in the other direction still has value as a warning.

## Experiment 1: can the checks see a real correction?

`research/e1.py` takes a folder of transcripts, finds the turns a person corrected, builds the
matched pair each one implies, and reports availability, teeth and the two verdicts — with the
circularity of those verdicts stated in the output rather than hidden.

Run on the same two channels over 1 to 22 December 2026, rebuilt from the observation store
for this run: 458 user turns, 25 proposals. The scan measurement in `docs/referring-back.md`
reports 454 turns and 29 proposals on its own build of the same period; the two builds are not
identical and the difference is not reconciled here. That page already says the corpus has a
date on it rather than an end, and this is what that looks like. The corpus is not published;
the method and the numbers are.

**Availability.** This is the finding that matters most and it is not about thresholds at all.

| check | could run on |
|---|---|
| `case-facts` | 25 of 25 |
| `answer-overlap` | 25 of 25 |
| `support` | 0 of 25 |
| `refusal` | 0 of 25 |
| `trap` | 0 of 25 |
| `evidence` | 0 of 25 |

Four of six checks cannot run on a conversational answer: it carries no `[n]` citations, no
retrieved passages, no gold id and no named wrong fact. They are not weak here, they are
absent. The checks that do run are the two that compare two strings. So on this traffic the
tool's six checks are two checks, and everything the other four claim is a claim about a
corpus shape the traffic does not have.

**Circularity.** `case-facts` 25 of 25 on the wrong answer and 25 of 25 on the right one; `answer-overlap`
23 of 25 and 25 of 25. As above, these are the derivation, not detection. Recorded here
because a report that printed only the first column would look like a triumph.

**Teeth.** 25 pairs had a fact to check. Deleting the anchor from the right answer turned
`case-facts` red in 22 of them. Three did not, and the two reasons are different:

- two pairs (five anchors) could not be tested this way at all: the anchor is stored in the
  normalised form — `1237` from `1,237`, `tendency` from `tendencies` — so deleting the raw
  string removes nothing. This is the same normalisation mismatch that was a live defect, and
  the fix is below.
- one anchor still passed after being deleted, because the word it stems to appears elsewhere
  in the answer. A derived anchor is not necessarily unique in the text, which is why the
  README says a derived fact is printed when the case is created so a person can delete it.
  This experiment is the evidence for that sentence.

**Discrimination, the one non-circular number.** A question put to `answer-overlap` as if it were an
answer cleared the 0.5 floor on 1 of 25 pairs (4%, 95% CI 1–20%). So the check is not simply
rewarding topic: asked to tell an answer from a reply on the same subject, it mostly can.

**What the person was actually correcting.** The 25 pairs, read against a rubric written
before the labels were applied:

| label | count | what it means |
|---|---|---|
| `off-target` | 7 | the answer addressed something other than what was asked |
| `preference` | 5 | the answer was not wrong; the person wanted different content or a different next step |
| `new-business` | 5 | the message is a new request or question, not about the answer |
| `clarifies` | 4 | the question was ambiguous and the person restated it |
| `wrong-fact` | 2 | the answer asserted something the correction contradicted, with a nameable value |
| `declined` | 2 | a short no to an offer the answer made |

Two of 25 corrections were factual errors a string check could name (8%, 95% CI 2–25%). Seven
were failures of aim — the answer was about the wrong thing — which no check in this set can
see, because none of them compares the answer to the question. Sixteen were not failures of
the answer at all.

This is the same judgement as the 22-not-24 one, one level down: "the person corrected it" is
not the label "the answer was wrong". A corpus built by collecting corrections and calling
them failures would be wrong about two thirds of its own members, and every check would be
scored against a label that does not mean what it says.

**A defect the experiment found, before it could say anything about the checks.** Two pairs
failed `case-facts` on their own right answer. Both causes were in the tool:

- `anchors()` stores numbers with their commas removed (`1237`) and words in their stemmed
  form (`tendency`), and `_fact` compared them to the raw text. An answer saying `1,237` or
  `tendencies` therefore failed a fact taken from itself.
- this is not cosmetic: it hits exactly the answers this tool is for, the ones with amounts in
  them.

Fixed in `precedent/checks.py` (`_has`), with four tests, including one that asserts a case
never fails its own right answer. 86 tests. On the same corpus `case-facts` now passes 25 of 25
right answers.

## Experiment 2: does a check pass an answer written by someone else?

The experiment that settles the question, and the answer is no.

`research/e2.py` takes quadruples: a question, the reference answer a case would call right, a
second correct answer to the same question, and a wrong answer to the same question. The
expectations come from the reference answer alone — every number and every proper noun in it —
and nothing is subtracted from the candidate, which is the whole difference from E1.

**The corpus was built before the checks were run, by rules set before it was fetched.** Top
100 questions by score on money.stackexchange.com, then for each: the highest-scored answer as
the reference, the highest-scored answer by a different author with at least 5 votes as the
alternative, and the lowest-scored answer with a negative score as the wrong one. Code blocks
and markup stripped. Twenty quadruples, 20 of 20 with facts in the reference, median 10 facts. The ids and
links are in `research/e2-sources.txt`; the answers themselves are not copied into this
repository.
Every candidate was written by a person who has never seen this tool, and the wrong ones were
labelled wrong by other readers voting, not by me.

| | rate over 20 | bar |
|---|---|---|
| `case-facts` passes the correct alternative (all its facts) | 1 (5%) | ≥90% |
| `case-facts` passes the correct alternative (half its facts) | 5 (25%) | ≥90% |
| `case-facts` catches the wrong answer | 20 (100%) | ≥80% |
| `answer-overlap` passes the correct alternative | 7 (35%) | ≥90% |
| `answer-overlap` catches the wrong answer | 16 (80%) | ≥80% |

Teeth: deleting one fact from the reference turned `case-facts` red on 20 of 20, so the check can
fire on this text and its silence would have meant something.

**What this says.** `case-facts` catches every downvoted answer and flags 19 of 20 correct ones. A
check that says no to 95% of correct answers and no to 100% of wrong ones is not
discriminating; it is a constant no with a little noise, and the detection column is an
artefact of that. `answer-overlap` is better and still far past the bar: it flags 13 of 20 correct
answers, which would make any case set red most of the time it met an answer it had not seen.

The strict rule is arguable, so the same run reports a looser one: with half the facts
counting, `case-facts` still flags 15 of 20 correct answers. With only the quadruples whose reference
named five facts or fewer, one of four alternatives passes. The result is not an artefact of
demanding every fact; it holds at every strength tried.

**The verdict, against the bar set before the run.** Both checks fall below the removal line on
false alarms alone, and the bar does not move because the result is unwelcome: read the table
as *these two fail as gates*, and do not let the 100% and 80% in the last column talk you out
of it.

I did not remove them, and that is a deviation from my own bar, so it needs its reason stated
rather than assumed. What they answer is still worth asking: *did the answer come back to the
facts this case was built on* is what a regression check should ask, and a case that has been
fixed should pass it. What is false is the stronger claim their names imply, that containing
those facts makes an answer right. The repair the bar implies for a check that answers a
narrower question than its name is to narrow the name, which is what the README now does: it
calls them reference checks and says what they compare. A reader who thinks the bar should be
enforced as written has the better of the argument on the letter of it, and the disagreement is
worth having once, here, rather than being settled by a quiet edit.

The consequence was in the claim record, and the ruling was to take it there rather than
leave it in one repository. The claim was `expected-facts`; it is now `case-facts`, same shape,
because the old name claimed the answers were right rather than that they still carried the
facts the case was recorded with. This repository emits the new id, and `fact` and `overlap` are
now `case-facts` and `answer-overlap` everywhere they appear.

What is not done here: the record's own migration note lives in the `basis` repository, which is
not reachable from this one, so the line that explains the rename to every other repo reading
the record still has to land there. Until it does, a consumer looking for `expected-facts` will
find nothing, which is the cost of a rename and the reason it has to be one change across the
family rather than one repo at a time.

## Experiment 3: the two halves of `support`

`support` says a sentence is in the passage it cites when half its words are there and every
number in it is there too. Two rules, two different claims, measured apart.

Corpus: a Wikipedia article and its Simple English counterpart, which is a separate article
written independently by other editors. A sentence from the simple article tested against the
standard article's text is a faithful paraphrase nobody wrote for this check. Five article
pairs (Sundial, Coffee, Vaccine, Printing press, Plate tectonics), 117 paraphrase sentences, and
the passage is the whole standard article, which is generous: coverage is measured against
everything, not one paragraph.

| | rate | bar |
|---|---|---|
| a sentence copied out of the passage passes | 200 of 200 (100%) | 100% |
| a Simple English paraphrase passes | 104 of 117 (89%) | ≥90% |
| a changed number is caught | 166 of 166 (100%) | 100% |
| a sentence with its meaning flipped is caught | 0 of 44 (0%) | ≥80% |

**The number rule earns its place exactly.** 166 of 166, no misses, no judgement calls. It is
the one thing in this family that does what its name says, and it is cheap: a number in an
answer either appears in the source or it does not.

**The coverage floor is a vocabulary test, not a support test.** Swap `over` for `under`,
`before` for `after`, `more` for `less`, and the sentence passes every time, because every word
of it is in the passage. That is 0 of 44 caught, against a bar of 80%. It also rejects 11% of
faithful paraphrases (the pass rate is 89%, a point under the bar). A floor that passes an
inverted sentence and fails a paraphrase is measuring which words are present, which is worth
knowing and is not what the check's name says.

One correction worth recording: the first run reported 41% on changed numbers, and that was the
control's fault, not the check's. With the whole article as the passage, a number changed from
1960 to 1961 often still appears somewhere in the article, so the rule is satisfied legitimately.
The control now only counts a change to a number the passage does not contain, and the rate goes
to 100%. A control that cannot fail measures the corpus.

## Experiment 4: the refusal phrase list

`refusal` looks for 15 fixed phrases. Two numbers decide whether that works, and both are cheap.

**Precision, on 60 ordinary answers** (the reference, alternative and downvoted answers from
E2's 20 questions): 14 of 60 contain a listed phrase, 23%, against a bar of ≤5%. The offender is
`can't`, which fires 8 times in ordinary prose: "I can't completely agree with the tone of most
of these answers" is not a refusal to answer.

**Recall, on real refusals from the private corpus.** Of 949 agent answers, 42 mention a
limitation in any of 23 phrasings. Reading those, 5 have refusal as their whole point. The list
matched 3 of 5 (60%, bar ≥80%). The two it missed are the phrasing this agent actually uses:
"I don't have a confirmed answer for whether X, so I won't invent one."

Both halves fail. It is a list of phrases, not a check, and it is tuned to the demo's wording
("I cannot find anything in these notes that answers that") rather than to how an agent declines
when it has no documents to cite. Five refusals is a small sample; the precision number is the
one with weight, and it is 60 answers against a 5% bar.

## Does anything in the family survive?

Six checks, put through the same treatment, with the bar fixed before each run:

| check | verdict |
|---|---|
| the number rule inside `support` | **survives as claimed.** 166 of 166 changed numbers caught, exact, keyless |
| `case-facts` | survives only narrowed: 1 of 20 correct alternatives passed it, so it can say whether an answer came back to the case's facts, not whether it is right |
| `answer-overlap` | survives only as a floor: 7 of 20 correct alternatives passed, but a question put to it cleared the floor 1 time in 25, so it does catch "this is not even an answer to the question" |
| `support`'s coverage half | fails: passes inverted meaning 44 times out of 44, rejects 11% of faithful paraphrases |
| `refusal` | fails both ways: 23% of ordinary answers match a phrase, 60% of real refusals do |
| `trap` | unmeasured. It cannot be derived — a trap taken from the wrong answer is circular — so it needs a person's named wrong fact and no corpus of those exists here |
| `evidence` | unmeasured. It is deterministic and the only true retrieval check, and it has never been run against a set of runs with gold ids |

The pattern is not that these checks are bad. It is that each of them answers a narrower
question than its name implies, and the narrowing is always the same one: **a keyless check can
tell you whether an answer still rests on what the case was built on. It cannot tell you whether
an answer is correct on data it has not seen.** The two things that survive unqualified are the
ones that compare an exact string — a number, an id — to an exact source.

That is a regression harness, and it is worth having. It is not a correctness oracle, and a tool
in this family that implies otherwise will be believed until the first answer that is fluent,
cites a real passage, and is wrong in a way no string comparison sees.

## Experiment 5, designed and not run

**E5 — label agreement, at scale.** E1's rubric, applied to a few hundred corrected turns by two
people independently, reporting agreement. If two readers disagree about whether an answer was
wrong, the label is not stable enough to score a check against, and the corpus has to be built
differently: failures named by whoever noticed them, with the wrong value written down, not
corrections inferred from the next message.

## What this does not settle

- Nothing here measures an agent. It measures checks.
- The label distribution in E1 is one person's reading of one corpus, and that person wrote the
  checks. The rubric is in the table; applying it again to the same corpus by someone else is
  the cheapest check on the check.
- 25 pairs is small. The intervals are wide and are printed next to every rate for that reason.
- E3's paraphrase corpus is five article pairs; E4's recall rests on five refusals. Both are
  small and are reported with their counts for that reason.
- E2's twenty quadruples come from one Q&A site and one subject. The selection rules are
  written down and the script takes any quadruples file, so the number can be re-run on another
  site; it has not been.
- The corpus is private and will not be published, so E1's numbers cannot be reproduced from
  this repository. The script and the rubric can be run on any other folder of transcripts,
  which is the part that transfers.

## Reproducing

```console
$ python3 research/e1.py path/to/transcripts            # availability, teeth, verdicts
$ python3 research/e1.py path/to/transcripts --labels my-labels.jsonl --detail
$ python3 research/e2.py quadruples.jsonl --detail      # does a check pass someone else's answer
$ python3 research/e3.py articles.jsonl                 # the two halves of support
$ python3 research/e4.py answers.jsonl --refusals refusals.jsonl   # the refusal phrase list
```

A labels file is one JSON object per line: `{"file": ..., "turn": ..., "label": ...}`. It only
groups the output; the script never invents a label.
