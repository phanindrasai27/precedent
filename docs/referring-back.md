# Does the message refer back to the answer?

A note for whoever tunes `precedent scan` next. It records a question I could not answer, the
measurement that rules out the obvious approach, and what is left to try. Written 27 December
2026, after the marker list had been measured on real traffic.

## The question

`scan` proposes a case when a message looks like a correction of the answer above it. The
marker list answers "does this message open like a correction". It does not answer the
question that actually decides whether a proposal is good:

> Is this message about the answer above it at all, or is it new business that happens to
> start with "no", "but" or "actually"?

Both kinds are common. Of 29 proposals on 454 real user turns, 7 were new business:

| kind | count | what it looks like |
|---|---|---|
| a new request or a change of plan | 2 | opens with "actually", then states something to do next |
| a new or follow-up question | 3 | a question about the same subject, not about the answer |
| declining an offer the agent made | 2 | a short "no" to an answer that ended by offering something |

## What does not work: word overlap with the answer

The obvious test is whether the message shares words with the answer. It does not separate
the two kinds at all. Measured on the 21 proposals from the tuning slice, overlap being the
share of the message's content words that also appear in the answer:

| | n | min | median | max |
|---|---|---|---|---|
| a real correction | 16 | 0.00 | 0.18 | 0.50 |
| new business | 5 | 0.00 | 0.07 | 0.20 |

The false set reaches higher than the true set's median. Every threshold that removes a
false proposal also removes true ones:

| threshold | true kept | false kept |
|---|---|---|
| 0.05 | 12 of 16 | 3 of 5 |
| 0.10 | 10 of 16 | 2 of 5 |
| 0.15 | 9 of 16 | 1 of 5 |
| 0.20 | 8 of 16 | 1 of 5 |

The best threshold loses seven of sixteen real corrections to remove four of five false
ones. A correction is often short and introduces words the answer never had ("no, it is 3
and we just need 1"), which reads as *no* overlap. A follow-up question reuses the answer's
subject, which reads as *high* overlap. The signal points the wrong way as often as the right
way.

## What does work, a little

Two structural rules, both in `precedent/scan.py`:

- **a question put to the agent.** If the message opens with "can you", "how do", "is it" and
  so on, after stripping a leading "actually" or "but", it is a new question. This caught 2 of
  the 3 question-shaped misses.
- **a short reply to an offer.** If the answer ended by offering to do something, and the
  reply is eight words or fewer with no fact in it, it is a decision about the offer. This
  caught 1 of the 2 declines.

Neither fired once on the held-out slice, so neither is measured as an improvement. They are
kept because they encode a distinction that is true by construction, and they removed nothing
real on the slice they were not designed on.

## The corpus has a date on it, not an end

`phone_messages` is the only table where his own turns are unambiguously his, and it holds
1 to 22 December when this was written. That is an indexing lag, not the end of the data: he
keeps talking to his agent and the turns land in that table later. So the held-out slice is
dated (15 to 22 December), and a fresh one will exist in a few weeks that nobody has seen.
Re-run the measurement then rather than treating 75.0% on 8 proposals as the number forever.

## Why `chat_events` was not used to widen it

`chat_events` has plenty of user-role rows after 22 December, and they are agent-to-agent
traffic: task reports and peer messages. There is no field that says which rows are his, so
using it would need a style heuristic for "is this him" sitting underneath the measurement.
Two guesses stacked do not become a measurement, and a precision figure produced that way is
fiction. The right fix is a speaker field in the data, not a cleverer filter.

## How to re-run it, in an hour

1. Pull his turns and the agent's replies: `phone_messages`, service `agent_chat` and
   `WhatsApp`, `kind='message'`, ordered by time, `author='user'` mapped to `user` and
   `author='agent'` to `assistant`. One JSONL per service, nothing else in the file.
2. Split by date before running anything. The split used here is 1 to 14 December and 15 to
   22 December; pick a new boundary for a new slice, and do not look at the later half.
3. `precedent scan <folder> --json --limit 100`, then label every proposal with the rubric
   below. Report true, false and the false ones by kind, plus the interval.
4. Change nothing between the two halves. If a rule is added, it is designed on the early
   half only, and the later half is measured once.

## What is left

Two miss kinds survive both rules:

1. **a change of plan.** "Actually, I had planned to ..." states a new intention. It refers to
   the future, not to the answer, and it has no marker that separates it from a correction.
2. **a follow-up question on the same subject.** It shares the answer's vocabulary, so overlap
   cannot see it, and it is not a correction, so no negation marker fires.

Neither can be separated by words alone, because the words are the same words. What would
separate them is one of:

- a small classifier trained on labelled corrections. The labels exist for 454 turns and are
  the only ground truth in this repository; 29 proposals is far too few to train on and the
  454 would need labelling in full.
- a shape rule about what a new plan looks like (a future intention, a first person verb, no
  reference to the answer's subject). Untested, and I would not trust it without a held-out
  slice, because that is exactly how the last set of rules looked convincing.

## The labelling rubric, because it is the ground truth

A proposal counts as **a real correction** when the message says or implies that the answer
was wrong, missed something, answered the wrong question, or refused something it should have
done, and the fix is about that answer.

It counts as **new business** when it is a new request, a change of plan, a follow-up
question, or a decision about an offer. A message declining an offer is *not* a correction:
a case built from one would encode a preference as a correctness requirement, and a case set
that does that makes every later green a lie.

Two of the 29 were borderline and I counted them strictly, which is why the reported
precision is 75.9% rather than 82.8%.
