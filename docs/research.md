# What a keyless check can prove about an agent

A negative result, measured. Four experiments, four corpora that the checks had no hand in
building, and one conclusion that survives them: a keyless, model-free check cannot tell a
correct answer from a wrong one on data it has not seen. What it can do is tell you whether an
answer still rests on what the case was built on.

Written 27 December 2026, in `precedent`, the tool that made the claim.

## Abstract

Six keyless checks were put through four experiments, each with its bar fixed before it ran.
Five of the seven cannot run at all on conversational answers: no citations, no retrieved
passages, no gold id, no named wrong fact. The two that can run flag most correct answers
written by other people (19 of 20, and 13 of 20), so their detection rates are an artefact of
saying no. The coverage half of the support check passed 44 sentences whose meaning had been
inverted, because every word of them was in the source. The refusal list matched 23% of
ordinary answers by accident and missed 2 of 5 real refusals. What survives without
qualification is exact string comparison against an exact source: a number in the passage, an
id in the retrieved set. The conclusion is that this class of tool is a regression harness and
not a correctness oracle, and that the difference is worth stating in the tool rather than
discovered by its users.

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

Four things are measurable without a model, and they answer different questions.

| measurement | question | corpus it needs |
|---|---|---|
| availability | can the check run on this kind of answer at all | real answers |
| teeth | can the check go red on this pair, if the thing it checks is removed | one pair plus a deliberate break |
| discrimination | does it separate an answer from something that is not an answer | questions, or wrong answers, not written for the check |
| label agreement | was the answer actually wrong | a person's reading, against a rubric written first |

Four corpora were used, none of them built by the author of the checks.

| corpus | what it is | why it is independent |
|---|---|---|
| C1, real corrections | 25 corrected turns from 458 user turns, 1 to 22 December 2026, private | the failures were labelled by the person living them |
| C2, alternative answers | 20 questions from money.stackexchange.com, each with the top answer, a second correct answer by a different author, and a downvoted answer | every answer written by someone who has never seen the tool; the wrong ones labelled wrong by other readers voting |
| C3, paraphrases | 5 Wikipedia articles paired with their Simple English counterparts, 117 sentences | two articles on one subject, written independently by different editors |
| C4, ordinary answers | 60 answers from C2 | prose that was never meant to be a refusal or a support claim |

The bar, fixed before any result:

- **kept as a gate** at ≥80% caught and ≤10% false alarms, on at least 20 of each;
- **kept but not as a gate** between that and the removal line;
- **removed** above 25% false alarms, below 50% caught, or if it cannot run on the corpus at
  all. A check that always skips is not a check.

These numbers are a judgement, and they are the author's. They are stated here rather than
after the results so the results can be read against them.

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

## 5. What survives

| check | verdict |
|---|---|
| the number rule inside support | **survives as claimed.** 166 of 166 changed numbers caught, exact, keyless |
| `case-facts` | survives only narrowed: 1 of 20 correct alternatives passed it, so it can say whether an answer came back to the case's facts, not whether it is right |
| `answer-overlap` | survives only as a floor: 7 of 20 correct alternatives passed, but a question cleared the floor 1 time in 25, so it does catch "this is not even an answer to the question" |
| `word-floor` (support's coverage half) | fails: passes inverted meaning 44 times out of 44, rejects 11% of faithful paraphrases |
| `refusal` | fails both ways: 23% of ordinary answers match a phrase, 60% of real refusals do |
| `trap` | unmeasured. It cannot be derived without circularity, so it needs a person's named wrong fact, and no corpus of those exists here |
| `evidence` | unmeasured. It is deterministic and the only true retrieval check, and it has never been run against a set of runs with gold ids |

The pattern is not that these checks are bad. It is that each answers a narrower question than
its name implies, and the narrowing is always the same one:

> A keyless check can tell you whether an answer still rests on what the case was built on. It
> cannot tell you whether an answer is correct on data it has not seen.

What survives without qualification is exactly what compares an exact string to an exact
source: a number, an id. That is a regression harness, and it is worth having.

## 6. What would falsify this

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
4. **Two readers agreeing on the labels.** If independent readers disagree about whether an
   answer was wrong, the label is not stable enough to score anything, and the corpus has to be
   built differently: failures named by whoever noticed them, with the wrong value written down.

## 7. What the field should conclude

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
   measures. Five tools each implying a correctness oracle is worse than one tool saying plainly
   that it remembers failures and compares strings.
5. **The missing artefact is a corpus of alternative correct answers.** Two correct answers per
   question, written independently, is the only way to measure whether any checker tells right
   from wrong. Public Q&A with two accepted answers is the cheapest source and it is what
   experiment 2 used. Nobody publishes this corpus, and until someone does, claims about
   keyless checkers rest on the author's own answers.

## 8. Limits

- C1 is one person's private traffic, read by the author of the checks. The rubric is printed;
  applying it again by someone else is the cheapest check on the check.
- C1's corpus was rebuilt from the observation store for this run: 458 user turns and 25
  proposals, against 454 and 29 in the scan measurement's own build of the same period. The two
  builds are not identical and the difference is not reconciled here.
- C2 is twenty questions from one site and one subject. The selection rules are written down and
  the script takes any quadruples file; it has not been run on another site.
- C3 is five article pairs and C4 is sixty answers. The rates are reported with their counts
  because the intervals are wide.
- Everything is English, and every corpus is prose. Tables, code and structured output were not
  measured, and a check that compares numbers may well do better there.
- `trap` and `evidence` were not measured at all. Nothing here says they are weak; it says they
  are unproven, which is a different and more honest thing than a green.

## 9. Reproduction

```console
$ python3 research/e1.py path/to/transcripts              # availability, teeth, verdicts
$ python3 research/e1.py path/to/transcripts --labels my-labels.jsonl --detail
$ python3 research/e2.py quadruples.jsonl --detail        # answers written by other people
$ python3 research/e3.py articles.jsonl                   # the two halves of support
$ python3 research/e4.py answers.jsonl --refusals labelled.jsonl
```

C2's twenty question ids and links are in `research/e2-sources.txt`; the answers are not copied
into this repository. C3 is two API calls per topic to Wikipedia and Simple English Wikipedia.
C1 is private and will not be published, so its numbers cannot be reproduced from here; the
script and the rubric run on any folder of transcripts, which is the part that transfers.

The experiments are in `research/`, the checks in `precedent/checks.py`, and the record they
write into is `basis/2`.
