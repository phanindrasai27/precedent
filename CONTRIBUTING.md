# Contributing

Small repo, three rules.

1. **Merges are merge commits, never squash.** Your commit stays yours.
2. **Commits are authored and committed by Phanindra Sai Bollarapu
   <phanindrasai27@users.noreply.github.com>.** Set both explicitly with `GIT_AUTHOR_NAME`,
   `GIT_AUTHOR_EMAIL`, `GIT_COMMITTER_NAME` and `GIT_COMMITTER_EMAIL`. Never a tool default
   and never a made-up name: a new repository is the one history that is still clean, and a
   name in a commit cannot be cleanly removed afterwards.
3. **Every number in the README comes from a run on this repo.** If you change behaviour,
   re-run `make demo` and `make test`, and update the numbers the change moved, or say in the
   pull request which claim is now stale.

**Where to start.** The open asks across this family, each with the command that decides it is done, are in [contributing.md](https://github.com/phanindrasai27/evidence/blob/main/contributing.md). This repository's own open asks are the issues labelled [`good first issue`](https://github.com/phanindrasai27/precedent/labels/good%20first%20issue), and `kind:` and `size:` on each one say what it is and how long it should take.

## Before you write code

A wrong verdict has its own issue form: a case that passes when the agent is still wrong, or
one that fails when the agent is right. Those are the two failures this project exists to
prevent, so they get asked about first.

A case set that grows is the normal way to contribute: capture a failure, keep the transcript
and the case file together in one pull request, and say which check caught it.

## Running the checks

```bash
make test     # 179 tests, no dependencies
make demo     # the loop end to end, writes demo/out/transcript.txt
```
