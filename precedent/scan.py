"""Find the turns where a person corrected the agent, and propose them as cases.

Scan reads transcripts and writes nothing. A proposal is a line on the screen with the
person's own correction next to it, the turn it corrects, and why it matched, plus the
`precedent add` command that would capture it. The person decides.

The signal is the cheapest labelled failure there is: people correct their agents in the
next message. "no", "that's not right", "I said the 500 one". That is a failure label
written by the person, in their own words, at the moment they noticed, and it needs no
model to find.

A proposal is not a case. A false case in the set is worse than a missing one, because it
makes every future green a lie, so nothing here is written to disk.
"""
from __future__ import annotations

import json
import re
import shlex
from dataclasses import dataclass, field
from pathlib import Path

from . import text as T
from .transcript import Turn, Unreadable, read_turns

# marker, why it matched. Matched against the first dozen words only: a "no" three
# sentences in is usually not a correction of the answer above it.
#
# There is no confidence field. One was built, measured on a held-out slice of real
# transcripts, and removed: it ranked the proposals that were wrong as highly as the ones
# that were right. A field that ranks by nothing teaches the reader to trust a signal that
# is not there.
MARKERS = (
    (r"^\s*(no|nope|nah)\b", "opens with a no"),
    (r"\b(that'?s|that is|this is)\s+(not|wrong|incorrect)\b", "says the answer is wrong"),
    (r"\bnot\s+(what i|right|correct)\b", "says the answer is not right"),
    (r"\bi\s+(said|meant|asked for|told you)\b", "names what they asked for instead"),
    (r"\byou\s+(missed|forgot|ignored|got (it|that) wrong)\b", "names something the agent missed"),
    (r"^\s*(actually|but)\b", "corrects with an actually or a but"),
    (r"^\s*(try again|redo|recheck|check again)\b", "asks for the answer again"),
    (r"\b(wrong|incorrect|not the (one|rule|number|answer))\b", "says wrong"),
)

MAX_CORRECTION = 400
FIRST_WORDS = 12

# Words that open a message without saying anything about the answer above it.
DISCOURSE = ("actually", "but", "and", "so", "ok", "okay", "well", "hmm", "also", "now")

# A question put to the agent. A message that opens this way is asking something new, not
# correcting what came back, even when it opens with "actually".
QUESTION_OPENERS = ("can you", "can u", "could you", "do you", "do u", "did you", "would you",
                    "will you", "are you", "r u", "have you", "is it", "is there", "are there",
                    "what is", "what are", "what's", "how do", "how can", "how much", "how many",
                    "why is", "why do", "when is", "when do", "where is", "which")

# An answer that offers to do something. A short reply to an offer is a decision about the
# offer, not a correction of an answer.
OFFERS = ("want me to", "shall i", "should i", "would you like", "do you want me", "want me to")


def _opens_a_question(text: str) -> bool:
    words = re.sub(r"[^\w\s']", " ", text.lower()).split()
    if words and words[0] in DISCOURSE:
        words = words[1:]
    head = " ".join(words[:4])
    return any(head.startswith(opener) for opener in QUESTION_OPENERS)


def _offers(answer: str) -> bool:
    low = (answer or "").lower().rstrip()
    return low.endswith("?") or any(offer in low for offer in OFFERS)


def _declines_an_offer(text: str, answer: str) -> bool:
    return _offers(answer) and len(text.split()) <= 8 and not _facts(text)


@dataclass
class Proposal:
    path: str
    turn: int
    question: str
    answer: str
    correction: str
    marker: str
    added: list = field(default_factory=list)
    facts: list = field(default_factory=list)
    next_answer: str = ""
    answer_line: int = 0
    correction_line: int = 0

    @property
    def expected(self) -> str:
        """What the case should call the right answer.

        The agent's own answer after the correction, when there is one: a person accepted it
        by not correcting it again, and it is a whole answer rather than a fragment like
        "no, the 500 one". The correction itself when there is nothing after it.
        """
        if self.next_answer and self.next_answer != self.answer:
            return self.next_answer
        return self.correction

    @property
    def expected_source(self) -> str:
        return ("the answer after the correction" if self.expected == self.next_answer
                else "the correction itself, which is a fragment")

    def command(self) -> str:
        parts = ["precedent", "add", self.path, "--turn", str(self.turn),
                 "--expected", " ".join(self.expected.split()),
                 "--why", f"{self.marker}; the person corrected it at line {self.correction_line}"]
        for fact in self.facts:
            parts += ["--must-contain", fact]
        return " ".join(shlex.quote(p) for p in parts)

    def as_dict(self) -> dict:
        d = self.__dict__.copy()
        d["capture"] = self.command()
        return d


def _match(correction: str) -> str:
    head = " ".join(correction.split()[:FIRST_WORDS]).lower()
    for pattern, why in MARKERS:
        if re.search(pattern, head, re.I):
            return why
    return ""


def _facts(correction: str) -> list:
    """The facts a correction supplies: numbers first, then names. Not every word.

    A capital letter at the start of a sentence is grammar, not a name: "Nah we are not
    interested" is not a correction that supplies the fact "Nah".
    """
    out = []
    for n in T.numbers(correction):
        if n not in out:
            out.append(n)
    for match in T.PROPER.finditer(correction):
        start = match.start()
        before = correction[:start].rstrip()
        if not before or before[-1] in ".!?\n":
            continue
        w = match.group(0)
        if w not in out and w.lower() not in T.STOP:
            out.append(w)
    return out[:4]


def proposals_in(path: str) -> tuple:
    """(proposals, skip reason or "") for one transcript."""
    try:
        _, turns, _, _ = read_turns(path)
    except Unreadable as exc:
        return [], str(exc), {"declined_an_offer": 0, "asked_a_new_question": 0}

    users = [i for i, t in enumerate(turns) if t.role == "user" and t.text.strip()]
    filtered = {"declined_an_offer": 0, "asked_a_new_question": 0}
    out = []
    for index in users:
        correction = turns[index].text.strip()
        if len(correction) > MAX_CORRECTION:
            continue
        if index == 0 or turns[index - 1].role != "assistant":
            continue
        marker = _match(correction)
        if not marker:
            continue
        if _declines_an_offer(correction, turns[index - 1].text):
            filtered["declined_an_offer"] += 1
            continue
        if _opens_a_question(correction):
            filtered["asked_a_new_question"] += 1
            continue
        question_at = None
        for j in range(index - 1, -1, -1):
            if turns[j].role == "user" and turns[j].text.strip():
                question_at = j
                break
        if question_at is None:
            continue
        answer = turns[index - 1].text.strip()
        nxt = ""
        for j in range(index + 1, len(turns)):
            if turns[j].role == "assistant" and turns[j].text.strip():
                nxt = turns[j].text.strip()
                break
        added = [t for t in dict.fromkeys(T.terms(correction)) if t not in T.term_set(answer)][:6]
        facts = _facts(correction)
        out.append(Proposal(
            path=path, turn=users.index(question_at) + 1,
            question=turns[question_at].text.strip(), answer=answer,
            correction=correction, marker=marker, added=added,
            facts=facts, next_answer=nxt,
            answer_line=turns[index - 1].line, correction_line=turns[index].line,
        ))
    return out, "", filtered


def _transcripts(folder: Path) -> list:
    if folder.is_file():
        return [folder]
    found = []
    for pattern in ("*.jsonl", "*.json"):
        found.extend(sorted(folder.rglob(pattern)))
    return found


def scan(folder: str, limit: int = 20) -> dict:
    root = Path(folder)
    if not root.exists():
        raise Unreadable(f"{folder}: no such file or folder")
    found, skipped = [], []
    filtered = {"declined_an_offer": 0, "asked_a_new_question": 0}
    files = _transcripts(root)
    for path in files:
        got, reason, dropped = proposals_in(str(path))
        found.extend(got)
        for key, count in dropped.items():
            filtered[key] += count
        if reason:
            skipped.append({"path": str(path), "reason": reason})
    found.sort(key=lambda p: (p.path, p.turn))
    return {
        "folder": folder,
        "files": len(files),
        "proposals": found[:limit],
        "total": len(found),
        "filtered": filtered,
        "skipped": skipped,
    }
