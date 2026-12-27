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
right answer has and the observed answer does not — by construction. So `fact` cannot pass on
the observed answer and cannot fail on the expected one, whatever the check does. Measured on
25 real corrected turns (Experiment 1 below): `fact` fired on **25 of 25** wrong answers and
passed **25 of 25** right ones. That is not a detection rate. It is the derivation.

`overlap` has the same shape from the other side: it scores the candidate against the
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
| `fact` | the answer contains the facts that make it right | substring, stem and comma-stripped-number containment of strings taken from a reference answer | 20 wrong answers that contain the right strings, plus 20 correct alternatives that word them differently | ≥80% of the wrong caught, ≤10% of the alternatives flagged |
| `overlap` | this is the same answer, not a different one that sounds like it | share of the reference answer's distinct stemmed terms present in the candidate, floor 0.5 | 20 correct alternatives (must pass) and 20 wrong answers on the same topic (must fail) | ≥80% / ≤10%, and a question put to it must not clear the floor |
| `support` | every sentence is in the passage it cites, numbers included | 50% word coverage of the sentence against the passage, plus every number present | cited sentences from real runs, each with one number changed (must fail) and one word replaced by a synonym (must pass) | 100% of changed numbers caught, ≤10% of faithful paraphrases flagged |
| `refusal` | on a question the passages do not answer, it said so | 15 fixed phrases as substrings | real refusals from real agents (must match), and real answers (must not) | ≥80% of real refusals matched, ≤5% of real answers matched by accident |
| `trap` | the answer repeats a wrong fact the case names | substring containment of a string a person chose | a corpus where the wrong fact is known independently of the answer being scored | fires on the mixed line, silent on the corrected one, and the string is not a legitimate fact elsewhere |
| `evidence` | the run retrieved the passage that answers it | id membership in the run's retrieved set | 20 runs with a gold passage a person named | 100% agreement with a person reading the retrieved set |

Two of these are already known to be weak in one direction and it is written down nowhere:
`fact` compares strings (a different word for the same thing fails it), and `support`'s 50%
floor was ported from vault-bookmarks and has never been measured for false alarms on a
paraphrase. `trap` cannot be derived at all — a trap taken from the wrong answer is circular
for the same reason `fact`'s anchors are, so it needs a person who knows what the right answer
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
| `fact` | 25 of 25 |
| `overlap` | 25 of 25 |
| `support` | 0 of 25 |
| `refusal` | 0 of 25 |
| `trap` | 0 of 25 |
| `evidence` | 0 of 25 |

Four of six checks cannot run on a conversational answer: it carries no `[n]` citations, no
retrieved passages, no gold id and no named wrong fact. They are not weak here, they are
absent. The checks that do run are the two that compare two strings. So on this traffic the
tool's six checks are two checks, and everything the other four claim is a claim about a
corpus shape the traffic does not have.

**Circularity.** `fact` 25 of 25 on the wrong answer and 25 of 25 on the right one; `overlap`
23 of 25 and 25 of 25. As above, these are the derivation, not detection. Recorded here
because a report that printed only the first column would look like a triumph.

**Teeth.** 25 pairs had a fact to check. Deleting the anchor from the right answer turned
`fact` red in 22 of them. Three did not, and the two reasons are different:

- two pairs (five anchors) could not be tested this way at all: the anchor is stored in the
  normalised form — `1237` from `1,237`, `tendency` from `tendencies` — so deleting the raw
  string removes nothing. This is the same normalisation mismatch that was a live defect, and
  the fix is below.
- one anchor still passed after being deleted, because the word it stems to appears elsewhere
  in the answer. A derived anchor is not necessarily unique in the text, which is why the
  README says a derived fact is printed when the case is created so a person can delete it.
  This experiment is the evidence for that sentence.

**Discrimination, the one non-circular number.** A question put to `overlap` as if it were an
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
failed `fact` on their own right answer. Both causes were in the tool:

- `anchors()` stores numbers with their commas removed (`1237`) and words in their stemmed
  form (`tendency`), and `_fact` compared them to the raw text. An answer saying `1,237` or
  `tendencies` therefore failed a fact taken from itself.
- this is not cosmetic: it hits exactly the answers this tool is for, the ones with amounts in
  them.

Fixed in `precedent/checks.py` (`_has`), with four tests, including one that asserts a case
never fails its own right answer. 86 tests. On the same corpus `fact` now passes 25 of 25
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
| `fact` passes the correct alternative (all its facts) | 1 (5%) | ≥90% |
| `fact` passes the correct alternative (half its facts) | 5 (25%) | ≥90% |
| `fact` catches the wrong answer | 20 (100%) | ≥80% |
| `overlap` passes the correct alternative | 7 (35%) | ≥90% |
| `overlap` catches the wrong answer | 16 (80%) | ≥80% |

Teeth: deleting one fact from the reference turned `fact` red on 20 of 20, so the check can
fire on this text and its silence would have meant something.

**What this says.** `fact` catches every downvoted answer and flags 19 of 20 correct ones. A
check that says no to 95% of correct answers and no to 100% of wrong ones is not
discriminating; it is a constant no with a little noise, and the detection column is an
artefact of that. `overlap` is better and still far past the bar: it flags 13 of 20 correct
answers, which would make any case set red most of the time it met an answer it had not seen.

The strict rule is arguable, so the same run reports a looser one: with half the facts
counting, `fact` still flags 15 of 20 correct answers. With only the quadruples whose reference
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

The open consequence is in the claim record: `expected-facts` is written as a `gate` over a
case set, and under this reading it is a gate about the case's own facts, not about the agent's
correctness. Renaming it would touch the shared record and every repo that reads it, so it is
left as it is and flagged rather than changed in one repository.

A check can only be as good as its reference. Where a person has read the case and named the
one fact that makes the difference, `fact` is a sharp test of that fact. Where the reference is
a whole answer and the facts are everything in it, `fact` asks whether two people wrote the
same words, which is not a question about correctness and should not be reported as one.

## Experiments 3 to 5, designed and not run

Each is stated so it can come back negative, and each has its negative case built in: an
experiment where the check cannot be made to fail has not tested the check.

**E3 — the two halves of `support`.** Take 20 cited sentences from real runs. Change one
number in each (must go red: the number rule). Replace one content word with a synonym (must
stay green: the coverage rule). Report both rates separately, because they fail differently:
the number rule is exact and cheap, the 50% floor is a borrowed threshold nobody has measured.
Negative case: a sentence whose meaning is inverted by one word ("refunds over 500 are
approved" → "refunds under 500 are approved") — both words are in the passage, so coverage
passes. If `support` passes that, say so plainly: it checks vocabulary, not meaning.

**E4 — the refusal phrase list.** 15 substrings, no measurement. On any corpus of real agent
answers: how many real refusals use none of the phrases (recall), and how many ordinary
answers contain one by accident (precision). "Not in" and "cannot" are common in ordinary
sentences. This is the cheapest experiment here — a folder of answers and a person reading
them — and it needs no passages at all.

**E5 — label agreement, at scale.** E1's rubric, applied to a few hundred corrected turns by
two people independently, reporting agreement. If the two readers disagree about whether an
answer was wrong, the label is not stable enough to score a check against, and the corpus has
to be built differently: failures named by whoever noticed them, with the wrong value written
down, not corrections inferred from the next message.

## What this does not settle

- Nothing here measures an agent. It measures checks.
- The label distribution in E1 is one person's reading of one corpus, and that person wrote the
  checks. The rubric is in the table; applying it again to the same corpus by someone else is
  the cheapest check on the check.
- 25 pairs is small. The intervals are wide and are printed next to every rate for that reason.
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
```

A labels file is one JSON object per line: `{"file": ..., "turn": ..., "label": ...}`. It only
groups the output; the script never invents a label.
