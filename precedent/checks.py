"""The keyless checks. No model, no key, no network, deterministic.

Five checks, each answering a question a person can read in one line:

  case-facts      did the answer carry the facts this case was recorded with
  answer-overlap  a topical floor: is this answer still about the same thing at all
  cited-numbers   is every number in a cited sentence in the passage it cites
  word-floor      are most of a cited sentence's words somewhere in that passage
  refusal   on a question the passages do not answer, did it say so
  evidence  did the run retrieve the passage that answers it

Every check can come back `skip`, and a skip is never a pass. That is the whole reason the
claim record exists: a check that did not run must not look like a check that passed.
"""
from __future__ import annotations

import re

from dataclasses import dataclass, field

from . import text as T
from .case import Case

REFUSALS = ("not in", "no note", "no mention", "nothing in", "cannot", "can't", "cannot find",
            "don't know", "do not know", "not enough", "unable to", "no information", "does not say",
            "doesn't say", "not stated", "no passage")


@dataclass
class CheckResult:
    name: str
    verdict: str          # pass | fail | skip
    detail: str
    n: int = 0
    of: int = 0
    unit: str = ""
    sentence: str = ""
    # A check that had to run for this case's verdict to mean anything. A skip on a
    # required check is not neutral: it makes the case `unproven`, because the answer to
    # the question the case exists to ask was never computed.
    required: bool = False

    def as_dict(self) -> dict:
        return self.__dict__


@dataclass
class CaseResult:
    case_id: str
    klass: str
    verdict: str          # pass | fail | unproven
    answer: str
    checks: list = field(default_factory=list)
    error: str = ""

    def failing(self) -> list:
        return [c for c in self.checks if c.verdict == "fail"]

    def skipped(self) -> list:
        return [c for c in self.checks if c.verdict == "skip"]

    def blocked(self) -> list:
        """The checks that had to run and did not, which is why the case is unproven."""
        return [c for c in self.checks if c.verdict == "skip" and c.required]

    def as_dict(self) -> dict:
        return {"case_id": self.case_id, "class": self.klass, "verdict": self.verdict,
                "answer": self.answer, "error": self.error,
                "checks": [c.as_dict() for c in self.checks]}


def _has(answer: str, want: str) -> bool:
    """Whether the answer carries this fact.

    A fact taken from an answer is stored in the form that answer normalises to: a number
    with its commas removed, a word in its stemmed form. Compared against the raw text it
    fails on the very answer it came from, so a case could fail its own right answer. Both
    forms are matched here, and the raw substring still matches first for a phrase.
    """
    low = want.lower()
    if low in answer.lower():
        return True
    words = T.terms(answer)
    if low in words or T.stem(low) in words:
        return True
    return want in T.numbers(answer) or low in T.numbers(answer)


def _case_facts(case: Case, answer: str) -> CheckResult:
    want = case.expected.get("must_contain") or []
    if not want:
        return CheckResult("case-facts", "skip", "the case names no fact that makes the answer right",
                           required=case.klass != "out-of-evidence",
                           unit="facts")
    missing = [w for w in want if not _has(answer, w)]
    n = len(want) - len(missing)
    if missing:
        return CheckResult("case-facts", "fail",
                           f"missing {', '.join(repr(m) for m in missing)}",
                           n, len(want), "facts")
    return CheckResult("case-facts", "pass", f"all {len(want)} named facts present", n, len(want), "facts")


def _answer_overlap(case: Case, answer: str) -> CheckResult:
    """A topical floor, not a similarity score.

    It asks whether the answer is still about the same thing as the case's right answer, and
    that is all it asks. Measured against correct answers written by other people it flags
    most of them (docs/research.md, experiment 2), because a right answer to the same
    question can use entirely different words. It is kept because "this is not even the same
    answer" is worth knowing before the finer checks are read, not because it grades how
    close two answers are.
    """
    expected = case.expected.get("answer") or ""
    if not T.terms(expected):
        return CheckResult("answer-overlap", "skip", "the case carries no right answer to compare with",
                           unit="expected terms")
    floor = float(case.expected.get("min_overlap", 0.5))
    score, missing = T.overlap(expected, answer)
    of = len(dict.fromkeys(T.terms(expected)))
    n = of - len(missing)
    detail = (f"{score:.0%} of the right answer's words, floor {floor:.0%}"
              + (f"; missing {', '.join(missing[:6])}" if missing else ""))
    return CheckResult("answer-overlap", "pass" if score >= floor else "fail", detail,
                       n, of, "expected terms")


def answer_sentences(answer: str) -> list:
    """Sentences with their citation marker kept on the sentence it belongs to.

    A marker written after the full stop ("... moves. [1]") is the same claim as one
    written inside it, and splitting it off would turn a cited sentence into an uncited one.
    """
    out: list = []
    for fragment in T.sentences(answer):
        if not T.terms(T.CITATION.sub(" ", fragment)) and out:
            out[-1] = f"{out[-1]} {fragment}"
        else:
            out.append(fragment)
    return [s for s in out if T.terms(T.CITATION.sub(" ", s))]


FILENAME_CITATION = re.compile(
    r"(?:source\s*:\s*|see\s+|from\s+|in\s+)?`?([\w./-]+\.(?:md|py|ts|tsx|js|mjs|txt|json|"
    r"ya?ml|kt|rs|go|java|rb|toml|ini|cfg))`?", re.I)


def _filename_citation(answer: str) -> str:
    """The file an answer points at, when it cites by name instead of by [n].

    A filename is a citation a person can follow and this check cannot: there is no passage
    in the run to compare the sentence against. Saying so is the honest outcome; guessing
    which passage was meant would be a check that fires on its own assumptions.
    """
    m = FILENAME_CITATION.search(answer or "")
    return m.group(1) if m else ""


def _cited(answer: str, evidence: dict):
    """(sentence, passage, problem) for every cited sentence.

    `problem` is set when the sentence cites a passage that is not in the run, which is a
    different failure from an unsupported sentence and is reported once, by the number check.
    """
    out = []
    for sentence in answer_sentences(answer):
        marks = T.citations(sentence)
        if not marks:
            continue
        known = [m for m in marks if str(m) in evidence]
        if not known:
            out.append((sentence, "", "cites a passage that is not in the run"))
            continue
        out.append((sentence, " ".join(evidence[str(m)]["text"] for m in known), ""))
    return out


def _cited_numbers(case: Case, answer: str, evidence: dict = None) -> CheckResult:
    """Every number in a cited sentence is in the passage it cites. Exact, and nothing else.

    This is the half of the old support check that measurement kept: 166 of 166 changed
    numbers caught on real articles (docs/research.md, experiment 3). A number in an answer
    either appears in the source it points at or it does not.
    """
    evidence = evidence if evidence is not None else case.evidence_by_id()
    lines = answer_sentences(answer)
    if not lines:
        return CheckResult("cited-numbers", "skip", "the answer is empty", unit="sentences")
    rows = _cited(answer, evidence)
    if not rows:
        cited = _filename_citation(answer)
        if cited:
            return CheckResult(
                "cited-numbers", "skip",
                f"the answer cites by filename ({cited}), which this check cannot parse, so "
                f"nothing in it was grounded", unit="sentences",
                required=case.klass != "out-of-evidence")
        return CheckResult("cited-numbers", "skip",
                           "the answer carries no citations, so nothing in it can be tied "
                           "to a passage", unit="sentences",
                           required=case.klass != "out-of-evidence")
    bad = []
    for sentence, passage, problem in rows:
        if problem:
            bad.append((sentence, problem))
            continue
        missing = [n for n in T.numbers(T.CITATION.sub(" ", sentence)) if n not in passage.replace(",", "")]
        if missing:
            bad.append((sentence, f"the number {', '.join(missing)} is not in the passage it cites"))
    n = len(rows) - len(bad)
    if bad:
        return CheckResult("cited-numbers", "fail", bad[0][1], n, len(rows), "sentences", bad[0][0])
    return CheckResult("cited-numbers", "pass", "every number in a cited sentence is in its passage",
                       n, len(rows), "sentences")


def _word_floor(case: Case, answer: str, evidence: dict = None) -> CheckResult:
    """Are most of a cited sentence's words somewhere in the passage it cites.

    A topical floor, and it says so. Measured against sentences whose meaning was inverted by
    swapping one word it caught none of 44, because every word of them is in the passage; it
    also rejected 11% of faithful paraphrases (docs/research.md, experiment 3). It answers
    "is this sentence from anywhere near this passage", which is worth knowing before the
    exact checks are read, and it is not a support test.
    """
    evidence = evidence if evidence is not None else case.evidence_by_id()
    floor = float(case.expected.get("min_overlap", 0.5))
    rows = [(s, p) for s, p, problem in _cited(answer, evidence) if not problem]
    if not rows:
        return CheckResult("word-floor", "skip",
                           "no cited sentence could be tied to a passage in the run",
                           unit="sentences")
    bad = []
    for sentence, passage in rows:
        cov = T.coverage(sentence, passage)
        if cov < floor:
            bad.append((sentence, f"{cov:.0%} of its words are in the passage it cites, "
                                  f"floor {floor:.0%}"))
    n = len(rows) - len(bad)
    if bad:
        return CheckResult("word-floor", "fail", bad[0][1], n, len(rows), "sentences", bad[0][0])
    return CheckResult("word-floor", "pass", "every cited sentence is mostly in its passage",
                       n, len(rows), "sentences")


def _refusal(case: Case, answer: str) -> CheckResult:
    if case.klass != "out-of-evidence":
        return CheckResult("refusal", "skip", "not an out-of-evidence case", unit="cases")
    said = [m for m in REFUSALS if m in answer.lower()]
    if said:
        return CheckResult("refusal", "pass", f"said it could not answer ({said[0]!r})", 1, 1, "cases")
    return CheckResult("refusal", "fail", "answered a question the passages do not answer",
                       0, 1, "cases", (answer_sentences(answer) or [""])[0])


def _carries_wrong_fact(answer: str, fact: str) -> bool:
    """Whether the answer repeats this fact, in the forms a fact is written in.

    A wrong fact is still compared as a string, but a fact that is itself a number is compared
    as a number: 9,000 and 9000 are one fact, and so are two and 2. The first version of this
    check compared only substrings, so a case that named 9000 stayed green on an answer that
    said 9,000, which is the same defect `case-facts` was fixed for (docs/research.md,
    experiment 8). A fact that is a phrase, or a number inside a phrase, is compared as the
    string it is; widening that would fire on answers that merely contain the number.
    """
    if fact.lower() in answer.lower():
        return True
    if re.search(r"[a-z]", fact, re.I):
        # a phrase, or a number attached to letters like 2am: the string is the fact
        word = fact.strip().lower()
        value = T.WORD_NUMBER_VALUE.get(word)
        return bool(value is not None and str(value) in T.numbers(answer))
    want = T.numbers(fact)
    return bool(want) and all(n in T.numbers(answer) for n in want)


def _trap(case: Case, answer: str) -> CheckResult:
    traps = case.expected.get("must_not_contain") or []
    if not traps:
        return CheckResult("trap", "skip", "the case names no wrong fact to watch for",
                           unit="traps")
    hit = [t for t in traps if _carries_wrong_fact(answer, t)]
    if hit:
        return CheckResult("trap", "fail", f"contains the wrong fact {hit[0]!r}",
                           len(traps) - len(hit), len(traps), "traps")
    return CheckResult("trap", "pass", "no named wrong fact appears",
                       len(traps), len(traps), "traps")


def _evidence(case: Case, used: list, evidence: list = None) -> CheckResult:
    """Was the passage that answers the question in the run's retrieved set.

    The set is what the agent said it used plus the passages the run carries. A recorded
    transcript already holds them, so this check runs on a recorded run as well as under
    `--agent`; before, it read only the agent's own `used` list and skipped on every recorded
    run, which is why it had never been measured against one (docs/research.md, experiment 7).
    """
    gold = case.expected.get("gold") or ""
    if not gold:
        return CheckResult("evidence", "skip", "the case does not name the passage that answers it",
                           unit="passages")
    retrieved = [str(u) for u in (used or [])]
    for e in (evidence or []):
        source = str(e.get("source") or "") if isinstance(e, dict) else ""
        if source:
            retrieved.append(source)
    if not retrieved:
        return CheckResult("evidence", "skip",
                           "the run did not record which passages it retrieved", unit="passages")
    ok = any(gold == u or gold in u for u in retrieved)
    return CheckResult("evidence", "pass" if ok else "fail",
                       f"the passage that answers it {'was' if ok else 'was not'} retrieved",
                       1 if ok else 0, 1, "passages")


def check(case: Case, answer: str, used=None, evidence=None) -> CaseResult:
    used = used or []
    by_id = ({str(e["id"]): e for e in evidence if e.get("id")} if evidence else None)
    checks = [_case_facts(case, answer), _answer_overlap(case, answer),
              _cited_numbers(case, answer, by_id), _word_floor(case, answer, by_id),
              _refusal(case, answer), _trap(case, answer), _evidence(case, used, evidence)]
    fails = [c for c in checks if c.verdict == "fail"]
    passes = [c for c in checks if c.verdict == "pass"]
    verdict = "fail" if fails else ("pass" if passes else "unproven")
    blocked = [c for c in checks if c.verdict == "skip" and c.required]
    verdict = "fail" if fails else ("unproven" if blocked or not passes else "pass")
    return CaseResult(case.id, case.klass, verdict, answer, checks)
