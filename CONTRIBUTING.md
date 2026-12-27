# Contributing

Small repo, two rules.

1. **Merges are merge commits, never squash.** Your commit stays yours.
2. **Every number in the README comes from a run on this repo.** If you change behaviour,
   re-run `make demo` and `make test`, and update the numbers the change moved, or say in the
   pull request which claim is now stale.

## Before you write code

A wrong verdict has its own issue form: a case that passes when the agent is still wrong, or
one that fails when the agent is right. Those are the two failures this project exists to
prevent, so they get asked about first.

A case set that grows is the normal way to contribute: capture a failure, keep the transcript
and the case file together in one pull request, and say which check caught it.

## Running the checks

```bash
make test     # 50 tests, no dependencies
make demo     # the loop end to end, writes demo/out/transcript.txt
```
