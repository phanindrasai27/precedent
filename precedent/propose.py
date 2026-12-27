"""Propose cases from a graded run: a run that already carries a verdict per item.

`scan` finds the turns where a person corrected the agent. `propose` finds the items a run
already marked as not met: an eval harness, a graded results file, a batch of questions
answered and scored. That label is cheaper than a correction because the run wrote it itself,
per item, at the moment it graded, and it is the only label a stranger has before they own a
single case.

The gold answer comes from the run when the run carries one. When it does not, the proposal
says so: a run that marks an answer wrong without saying what was right cannot become a case
that checks a fact, and `add` refuses one that would be checked by word overlap alone. A
proposal that cannot become a case is a list, so the note is part of the output.

A run with no failures says that it has no failures to propose from. That sentence is not an
empty result and must not read like one: `scan` learned this the hard way, when its own state
directory made an empty folder look like a folder with nothing in it.

Nothing here writes to disk. A proposal is a line on the screen and a capture command the
person runs, edits, or ignores.
"""
from __future__ import annotations

import json
import shlex
from dataclasses import dataclass, field
from pathlib import Path

from . import text as T

# Field names seen in the wild. A graded run is not a format anyone agreed on, so the reader
# takes the names people actually use and says what it read rather than asking for a schema.
VERDICT = ("correct", "pass", "passed", "ok", "verdict", "score", "grade", "result", "success")
QUESTION = ("question", "q", "input", "prompt", "query", "ask")
ANSWER = ("answer", "output", "response", "completion", "prediction", "actual", "got")
GOLD = ("expected", "gold", "target", "reference", "key", "label_answer", "want")
ITEM_ID = ("id", "qid", "item_id", "question_id", "case_id", "idx")
TRANSCRIPT = ("transcript", "trace", "messages", "session", "transcript_path", "messages_path")
REASON = ("reason", "error", "notes", "note", "comment", "judge", "why", "critique", "feedback")

FAIL_WORDS = ("fail", "failed", "false", "incorrect", "wrong", "no", "error", "missed")
PASS_WORDS = ("pass", "passed", "true", "correct", "right", "yes", "ok", "hit")

# The lists a run is usually wrapped in when it is a .json file rather than .jsonl.
WRAPPERS = ("results", "rows", "items", "data", "examples", "records", "evals")


def _scalar(value):
    """A field's value when it can carry a verdict, else None.

    A nested object named "result" is a record, not a grade, and reading it as one would
    turn a graded run into a run with no verdicts at all.
    """
    return None if isinstance(value, (dict, list, tuple)) else value


def _first(row: dict, names) -> object:
    for name in names:
        if name in row:
            value = _scalar(row[name])
            if value is not None:
                return value
    return None


def _text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, (int, float, bool)):
        return str(value)
    return ""


def verdict_of(row: dict) -> str:
    """pass, fail, or "" when the run does not say.

    A number is read only where it is unambiguous: 0 is a failure, 1 is a pass. A score of
    3.0 on a five point scale is not a pass and not a failure without the scale, and guessing
    one would put a case in front of a person that their own harness never called a failure.
    """
    value = _first(row, VERDICT)
    if value is None:
        return ""
    if isinstance(value, bool):
        return "pass" if value else "fail"
    if isinstance(value, (int, float)):
        if value == 0:
            return "fail"
        if value == 1:
            return "pass"
        return ""
    word = str(value).strip().lower()
    if word in FAIL_WORDS:
        return "fail"
    if word in PASS_WORDS:
        return "pass"
    return ""


@dataclass
class Item:
    row: int
    item_id: str
    verdict: str
    question: str
    answer: str
    gold: str
    transcript: str
    reason: str

    @property
    def label(self) -> str:
        return f"row {self.row}" + (f"  (id {self.item_id})" if self.item_id else "")


@dataclass
class Proposal:
    item: Item
    facts: list = field(default_factory=list)
    notes: list = field(default_factory=list)

    @property
    def checked_by_facts(self) -> bool:
        return bool(self.facts)

    def command(self) -> str:
        """The `precedent add` line, with the trace left as a placeholder when the run has none.

        A graded results file usually keeps the answers and drops the turns that produced
        them, so there is often no transcript to point at. Printing a path that does not
        exist would be worse than printing the hole: the person knows where their trace is,
        and the command is one edit away from running.
        """
        target = self.item.transcript or f"<the trace for: {self.item.question[:60]}>"
        parts = ["precedent", "add", target]
        if self.item.gold:
            parts += ["--expected", " ".join(self.item.gold.split())]
        for fact in self.facts:
            parts += ["--must-contain", fact]
        why = self.item.reason or f"row {self.item.row} of the graded run was marked not met"
        parts += ["--why", " ".join(why.split())]
        return " ".join(shlex.quote(p) if " " in p or not p else p for p in parts)

    def as_dict(self) -> dict:
        return {
            "row": self.item.row,
            "id": self.item.item_id,
            "question": self.item.question,
            "answer": self.item.answer,
            "expected": self.item.gold,
            "transcript": self.item.transcript,
            "reason": self.item.reason,
            "must_contain": self.facts,
            "capture": self.command(),
            "notes": self.notes,
        }


def _rows(path: str) -> tuple:
    """(rows, shape) from a .jsonl or .json graded run."""
    text = Path(path).read_text(encoding="utf-8")
    stripped = text.lstrip()
    if stripped.startswith("[") or stripped.startswith("{"):
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            data = None
        if data is not None:
            if isinstance(data, list):
                return [r for r in data if isinstance(r, dict)], "a JSON array"
            for name in WRAPPERS:
                if isinstance(data.get(name), list):
                    return [r for r in data[name] if isinstance(r, dict)], f"a JSON object under {name!r}"
            return [data], "one JSON object"
    rows = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows, "JSONL"


def _companion(path: str) -> dict:
    """Questions and gold from a second file, keyed by id.

    A results file often carries the answer and the verdict but not the question that was
    asked, because the question lives in the harness's own questions file. Reading that file
    is cheaper than asking a person to merge two files by hand.
    """
    if not path:
        return {}
    rows, _ = _rows(path)
    out = {}
    for n, row in enumerate(rows, 1):
        key = _first(row, ITEM_ID)
        if key is None:
            continue
        # In a questions file the gold is usually just called "answer": it is the answer that
        # was right, and the run's own row holds the answer that was given.
        gold = _text(_first(row, GOLD)) or _text(_first(row, ("answer",)))
        out[str(key)] = (_text(_first(row, QUESTION)), gold)
    return out


def _facts(gold: str, answer: str) -> list:
    """The facts the gold carries and the wrong answer does not. The same rule `add` uses.

    One fact once, in the form the gold writes it: `anchors` reads names twice, as proper
    nouns and again as words, and five `--must-contain` flags for three facts read as a
    stronger case than they are.
    """
    out, seen = [], set()
    for fact in T.anchors(gold, answer):
        key = fact.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(fact)
    return out[:4]


def read(path: str, questions: str = "") -> tuple:
    rows, shape = _rows(path)
    extra = _companion(questions)
    items = []
    for n, row in enumerate(rows, 1):
        item_id = _text(_first(row, ITEM_ID))
        asked = _text(_first(row, QUESTION))
        gold = _text(_first(row, GOLD))
        if item_id and item_id in extra:
            asked = asked or extra[item_id][0]
            gold = gold or extra[item_id][1]
        items.append(Item(
            row=n,
            item_id=item_id,
            verdict=verdict_of(row),
            question=asked,
            answer=_text(_first(row, ANSWER)),
            gold=gold,
            transcript=_text(_first(row, TRANSCRIPT)),
            reason=_text(_first(row, REASON)),
        ))
    return items, shape


def proposals(items: list, limit: int = 20) -> list:
    out = []
    for item in items:
        if item.verdict != "fail":
            continue
        facts = _facts(item.gold, item.answer)
        notes = []
        if not item.gold:
            notes.append("this run marks the answer wrong but does not say what was right, so "
                         "there is no fact anchor: add --must-contain with the fact that makes "
                         "the right answer right before capturing, or `add` will refuse it")
        elif not facts:
            notes.append("the gold answer adds no fact the wrong answer lacks, so the fact "
                         "check would not run: add --must-contain by hand, or `add` will refuse it")
        if not item.transcript:
            notes.append("this run records answers, not the turns that produced them: point the "
                         "capture command at your trace for this question")
        out.append(Proposal(item=item, facts=facts, notes=notes))
    return out[:limit]


def propose(path: str, questions: str = "", limit: int = 20) -> dict:
    root = Path(path)
    if not root.exists():
        raise FileNotFoundError(f"{path}: no such file")
    items, shape = read(str(root), questions)
    graded = [i for i in items if i.verdict]
    found = proposals(items, limit=limit)
    return {
        "run": str(root),
        "shape": shape,
        "rows": len(items),
        "graded": len(graded),
        "ungraded": len(items) - len(graded),
        "not_met": sum(1 for i in items if i.verdict == "fail"),
        "proposals": found,
    }
