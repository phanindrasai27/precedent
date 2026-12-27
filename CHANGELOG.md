# Changelog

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
