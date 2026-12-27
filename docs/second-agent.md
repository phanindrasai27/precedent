# A second agent, and what the cases say about it

The three cases in the demo were captured on one agent. A case set that only passes on the
agent it came from is a regression test for that agent, and it should say so rather than imply
it measures something wider. This is the test of that question, run 27 December 2026.

## The second agent

`examples/other_agent.py`, built differently on purpose and sharing no scoring code with
`examples/notes_agent.py`:

| | notes_agent | other_agent |
|---|---|---|
| index unit | whole note | single sentence |
| scoring | BM25, term frequency with length normalisation against the average note | query-term coverage weighted by rarity, with a flat length penalty |
| answer | best sentence inside the winning note | best sentence in the whole corpus |
| refusal | fewer than two query terms in the best sentence of the top note | fewer than two query terms covered by the best sentence anywhere |

Only the tokenizer is shared, which is a text utility rather than a retrieval decision.

## What happened

Same corpus as the cases were captured on:

| case | expected | other_agent | verdict |
|---|---|---|---|
| near-duplicate import | finance and 500 in the answer | answered from a truncated copy | fail, `case-facts` missing 500 and finance |
| stale policy note, same corpus as capture | 500, never 250 | answered 250 | fail, `trap` repeated 250 |
| unanswerable question | refuse | refused | pass |

That is the same outcome, on the same reasons, as the agent the cases came from. The cases
generalise to an agent built a different way.

## Why they generalise, and what that does not prove

Both failures are in the corpus, not in the agent's logic. A duplicate that outranks the real
note, and a superseded note that still answers the question, break any retriever that trusts
its folder. The second agent reproduces them because it makes the same assumption the first
one does, not because the cases found something about its design.

So the honest claim is narrow: these cases travel across agents that read a folder the same
way. They do not test an agent's reasoning, and they would not catch a failure that lives in
how an agent decides rather than in what it was given.

## The limitation this exposed

A case records the transcript, the passages that run saw, the right answer and the trap. It
does not record the folder, the index, or the agent's settings, because it never had them.
Replaying the near-miss case against a different corpus than the one it was captured on gave
a third outcome:

```
FAIL  how-much-can-the-support-7e092b  (near-miss)
      fact     pass  all 1 named facts present
      overlap  pass  100% of the right answer's words
      trap     pass  no named wrong fact appears
      evidence fail  the passage that answers it was not retrieved
```

The agent answered correctly and the case still failed, because the note that answers the
question was not among the three it read. That is a setup artefact, and it is worth knowing
before reading any cross-setup run as a verdict on an agent.

`cases-pass` says this in its `cannot_see`: whether the run was against the corpus the case was
captured on. A case is a memory of a run, not a description of a system.

## Reproducing it

```console
$ make case                                  # capture the three cases
$ make second                                # the same cases against other_agent
$ python3 -m precedent.cli check --state .precedent \
    --case <near-miss id> --agent "python3 examples/other_agent.py --notes examples/stale --json"
```
