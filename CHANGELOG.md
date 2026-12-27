# Changelog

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
