"""Read a run out of a transcript an agent already wrote.

No adoption and no instrumentation: the three shapes below are what agent logs look like
on disk today.

  messages    JSONL, one object a line: {"role": "user"|"assistant"|"tool", "content": ...}
              also a single {"messages": [...]} object, which is what the OpenAI and
              LangChain loggers write
  claude-code JSONL from ~/.claude/projects/<slug>/<session>.jsonl: {"type": "user"|
              "assistant", "message": {"role", "content": [{"type": "text", "text"},
              {"type": "tool_result", "content"}]}}
  qa          one object: {"question", "answer", "passages": [{"id", "text", "source"}]}

The shape is detected, not configured. A file that matches none of them is refused with
the three shapes named, because guessing would put a wrong run in the case file.

A transcript usually holds more than one exchange. `turn` picks which one (1 is the first
user turn); the default is the last, because that is the one a person just watched fail.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path


class Unreadable(ValueError):
    """A transcript this tool cannot read, with the shapes it does read named."""


@dataclass
class Turn:
    role: str
    text: str
    name: str = ""
    line: int = 0


@dataclass
class Evidence:
    id: str
    text: str
    source: str = ""


@dataclass
class Run:
    shape: str
    path: str
    sha256: str
    input: str
    answer: str
    evidence: list = field(default_factory=list)
    used: list = field(default_factory=list)
    line: int = 0
    turn: int = 1
    turns: int = 1

    def as_dict(self) -> dict:
        return {
            "shape": self.shape,
            "path": self.path,
            "sha256": self.sha256,
            "line": self.line,
            "turn": self.turn,
            "turns": self.turns,
            "input": self.input,
            "answer": self.answer,
            "evidence": [e.__dict__ for e in self.evidence],
        }


def _text_of(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict):
                if block.get("type") == "text" and block.get("text"):
                    parts.append(block["text"])
                elif "text" in block and isinstance(block["text"], str):
                    parts.append(block["text"])
        return "\n".join(p for p in parts if p)
    return ""


def _evidence_from(content, name: str, start: int) -> list:
    """A tool message is either a JSON list of passages or one blob of text.

    Both are real. A structured list keeps the ids the agent's own citations point at; a
    blob becomes one passage, and the check that needs ids says it was skipped.
    """
    out: list = []
    if isinstance(content, str):
        stripped = content.strip()
        if stripped[:1] in "[{":
            try:
                parsed = json.loads(stripped)
            except json.JSONDecodeError:
                parsed = None
            if isinstance(parsed, dict) and isinstance(parsed.get("passages"), list):
                parsed = parsed["passages"]
            if isinstance(parsed, list):
                for i, item in enumerate(parsed):
                    if not isinstance(item, dict):
                        continue
                    text = item.get("text") or item.get("content") or ""
                    if not text:
                        continue
                    out.append(Evidence(
                        id=str(item.get("id") or f"e{start + i + 1}"),
                        text=str(text),
                        source=str(item.get("source") or item.get("file") or item.get("path") or name or ""),
                    ))
                if out:
                    return out
        if stripped:
            out.append(Evidence(id=f"e{start + 1}", text=content, source=name or "tool"))
    elif isinstance(content, list):
        for item in content:
            if isinstance(item, dict) and item.get("type") == "tool_result":
                out.extend(_evidence_from(item.get("content"), name, start + len(out)))
    return out


def _turns_from_messages(rows: list) -> list:
    turns = []
    for n, row in enumerate(rows, 1):
        role = str(row.get("role") or row.get("type") or "").lower()
        if role not in ("user", "assistant", "tool", "system"):
            continue
        name = str(row.get("name") or row.get("tool") or "")
        turns.append(Turn(role, _text_of(row.get("content")), name, int(row.get("_line") or n)))
    return turns


def _turns_from_claude(rows: list) -> list:
    turns = []
    for n, row in enumerate(rows, 1):
        kind = str(row.get("type") or "").lower()
        message = row.get("message")
        if not isinstance(message, dict):
            continue
        role = str(message.get("role") or kind).lower()
        content = message.get("content")
        line = int(row.get("_line") or n)
        if isinstance(content, list):
            for block in content:
                if not isinstance(block, dict):
                    continue
                if block.get("type") == "text":
                    turns.append(Turn(role, block.get("text") or "", "", line))
                elif block.get("type") == "tool_result":
                    turns.append(Turn("tool", _text_of(block.get("content")),
                                      str(block.get("tool_use_id") or ""), line))
        else:
            turns.append(Turn(role, _text_of(content), "", line))
    return turns


def _user_turns(turns: list) -> list:
    return [i for i, t in enumerate(turns) if t.role == "user" and t.text.strip()]


def build(shape: str, turns: list, path: str, sha: str, turn: int = 0,
          evidence: list = None) -> Run:
    """Pick one exchange out of a transcript: the `turn`-th user turn, or the last."""
    users = _user_turns(turns)
    if not users:
        raise Unreadable("the transcript has no user turn, so there is no input to freeze")
    if turn:
        if turn > len(users):
            raise Unreadable(f"this transcript has {len(users)} user turn(s), so there is no turn {turn}")
        user_at = users[turn - 1]
    else:
        user_at = users[-1]
    answer_at = None
    for i in range(user_at + 1, len(turns)):
        if turns[i].role == "assistant" and turns[i].text.strip():
            answer_at = i
            break
    if answer_at is None:
        raise Unreadable("the transcript has no assistant turn after that user turn")
    if evidence is None:
        evidence = []
        for t in turns[user_at + 1:answer_at]:
            if t.role == "tool" and t.text.strip():
                evidence.extend(_evidence_from(t.text, t.name, len(evidence)))
    return Run(shape=shape, path=path, sha256=sha, input=turns[user_at].text.strip(),
               answer=turns[answer_at].text.strip(), evidence=evidence,
               line=turns[user_at].line, turn=(users.index(user_at) + 1), turns=len(users))


def read_turns(path: str) -> tuple:
    """(shape, turns, sha, evidence) for a transcript, whatever shape it is in.

    `evidence` is only ever filled by the question/answer shape, which carries its passages
    as a field rather than as tool messages.
    """
    p = Path(path)
    if not p.is_file():
        raise Unreadable(f"{path}: no such file")
    raw = p.read_text(encoding="utf-8", errors="replace")
    sha = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]

    whole = None
    try:
        whole = json.loads(raw)
    except json.JSONDecodeError:
        whole = None

    if isinstance(whole, dict) and "question" in whole and "answer" in whole:
        turns = [Turn("user", str(whole["question"]), "", 1),
                 Turn("assistant", str(whole["answer"]), "", 1)]
        passages = []
        for i, item in enumerate(whole.get("passages") or []):
            if isinstance(item, dict) and item.get("text"):
                passages.append(Evidence(id=str(item.get("id") or f"e{i + 1}"),
                                         text=str(item["text"]),
                                         source=str(item.get("source") or "")))
            elif isinstance(item, str):
                passages.append(Evidence(id=f"e{i + 1}", text=item))
        return "qa", turns, sha, passages

    rows = []
    if isinstance(whole, dict) and isinstance(whole.get("messages"), list):
        rows = whole["messages"]
    else:
        for n, line in enumerate(raw.splitlines(), 1):
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                raise Unreadable(f"{path}:{n}: not JSON. This reads messages JSONL, "
                                 f"Claude Code session JSONL, or one question/answer object.")
            if isinstance(obj, dict):
                obj["_line"] = n
                rows.append(obj)

    if not rows:
        raise Unreadable(f"{path}: no JSON objects in it")

    if any(isinstance(r.get("message"), dict) for r in rows):
        turns = _turns_from_claude(rows)
        if turns:
            return "claude-code", turns, sha, None
    if any(r.get("role") for r in rows):
        turns = _turns_from_messages(rows)
        if turns:
            return "messages", turns, sha, None
    raise Unreadable(f"{path}: read as JSON but matched none of the three shapes "
                     f"(messages JSONL, Claude Code session JSONL, question/answer object)")


def load(path: str, turn: int = 0) -> Run:
    shape, turns, sha, evidence = read_turns(path)
    return build(shape, turns, str(path), sha, turn, evidence)
