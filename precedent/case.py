"""A case: one real agent turn, frozen, with what makes it right written down.

A case is a file a person can read and edit. It carries the input, the passages the agent
actually had, what it answered, what the right answer is, and which kind of case it is,
because the kind decides which checks apply:

  in-evidence        the answer is in the passages, and the agent did not use it
  out-of-evidence    the answer is not in the passages, and the agent should say so
  near-miss          a plausible wrong fact is in the passages, and the agent used it

The expected answer comes from somewhere real: a corrected run, a human correction, or a
sibling transcript. Nothing here invents a ground truth.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from . import text as T
from .transcript import Run, load as load_run

CLASSES = ("in-evidence", "out-of-evidence", "near-miss")
FAILURES = ("missed-evidence", "unsupported-claim", "wrong-answer",
            "answered-unanswerable", "refused-answerable", "stale-context", "wrong-tool")


@dataclass
class Case:
    id: str
    created: str
    klass: str
    failure: str
    input: str
    evidence: list
    observed: str
    expected: dict
    source: dict
    why: str = ""

    def as_dict(self) -> dict:
        return asdict(self)

    def evidence_by_id(self) -> dict:
        return {e["id"]: e for e in self.evidence}


def slug(text: str, words: int = 5) -> str:
    bits = re.findall(r"[a-z0-9]+", (text or "").lower())[:words]
    return "-".join(bits) or "case"


def _id_for(run: Run, observed: str, expected_answer: str) -> str:
    digest = hashlib.sha256(f"{run.input}\n{observed}\n{expected_answer}".encode("utf-8")).hexdigest()[:6]
    return f"{slug(run.input)}-{digest}"


def build(run: Run, expected_answer: str = "", expected_from: str = "",
          must_contain=(), must_not_contain=(), klass: str = "in-evidence",
          failure: str = "", why: str = "", gold: str = "",
          min_overlap: float = 0.5) -> Case:
    if klass not in CLASSES:
        raise ValueError(f"class {klass!r} is not one of {CLASSES}")
    if failure and failure not in FAILURES:
        raise ValueError(f"failure {failure!r} is not one of {FAILURES}")
    if expected_from:
        clean = load_run(expected_from)
        expected_answer = clean.answer
    if not expected_answer:
        raise ValueError("a case needs the right answer: pass --expected-from <clean run> "
                         "or --expected")
    derived = T.anchors(expected_answer, run.answer)
    anchors = list(dict.fromkeys(list(must_contain) + derived))
    case = Case(
        id=_id_for(run, run.answer, expected_answer),
        created=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        klass=klass,
        failure=failure or ("missed-evidence" if klass == "in-evidence" else
                            "answered-unanswerable" if klass == "out-of-evidence" else "wrong-answer"),
        input=run.input,
        evidence=[e.__dict__ for e in run.evidence],
        observed=run.answer,
        expected={
            "answer": expected_answer,
            "must_contain": anchors,
            "must_not_contain": list(must_not_contain),
            "gold": gold,
            "min_overlap": min_overlap,
            "derived": not must_contain,
        },
        source={"shape": run.shape, "path": run.path, "sha256": run.sha256, "line": run.line},
        why=why,
    )
    return case


def save(case: Case, state: Path) -> Path:
    folder = Path(state) / "cases"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{case.id}.json"
    path.write_text(json.dumps(case.as_dict(), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def load_all(state: Path) -> list:
    folder = Path(state) / "cases"
    if not folder.is_dir():
        return []
    out = []
    for path in sorted(folder.glob("*.json")):
        out.append(Case(**json.loads(path.read_text(encoding="utf-8"))))
    return out


def load_one(state: Path, case_id: str) -> Case:
    path = Path(state) / "cases" / f"{case_id}.json"
    if not path.is_file():
        raise SystemExit(f"no case {case_id!r} in {state}/cases")
    return Case(**json.loads(path.read_text(encoding="utf-8")))
