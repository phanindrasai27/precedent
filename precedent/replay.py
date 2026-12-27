"""Run a case against the agent the user already has.

The agent is a command. It gets the case input on stdin, the passages on disk, and one
contract: print JSON {"answer": ..., "used": ["e1", ...]} or plain text. Nothing is
installed, imported or wrapped, so any CLI that answers a question works, including one
that has never heard of this tool.

Exit status of the agent is reported, never swallowed: a command that crashes is a case
that could not be checked, which is not the same as a case that passed.
"""
from __future__ import annotations

import json
import os
import subprocess
import tempfile

from .case import Case


def run(case: Case, command: str, timeout: int = 120) -> tuple:
    """Return (answer, used, error, evidence).

    A replayed run's own passages come back with it when the agent prints them, because a
    sentence has to be checked against the passage that run read, not the one captured the
    day the failure happened.
    """
    with tempfile.TemporaryDirectory(prefix="precedent-") as tmp:
        evidence_path = os.path.join(tmp, "evidence.json")
        case_path = os.path.join(tmp, "case.json")
        with open(evidence_path, "w", encoding="utf-8") as fh:
            json.dump(case.evidence, fh, indent=1)
        with open(case_path, "w", encoding="utf-8") as fh:
            json.dump(case.as_dict(), fh, indent=1)
        env = os.environ.copy()
        env["PRECEDENT_EVIDENCE"] = evidence_path
        env["PRECEDENT_CASE"] = case_path
        try:
            proc = subprocess.run(command, shell=True, input=case.input, text=True,
                                  capture_output=True, timeout=timeout, env=env)
        except subprocess.TimeoutExpired:
            return "", [], f"the agent did not finish in {timeout}s", []
    if proc.returncode != 0:
        tail = (proc.stderr or proc.stdout or "").strip().splitlines()[-1:] or [""]
        return "", [], f"the agent exited {proc.returncode}: {tail[0][:200]}", []
    out = (proc.stdout or "").strip()
    if not out:
        return "", [], "the agent printed nothing", []
    if out[:1] in "{[":
        try:
            parsed = json.loads(out)
        except json.JSONDecodeError:
            parsed = None
        if isinstance(parsed, dict):
            answer = parsed.get("answer")
            if isinstance(answer, str):
                used = [str(u) for u in (parsed.get("used") or [])]
                evidence = [e for e in (parsed.get("evidence") or []) if isinstance(e, dict) and e.get("text")]
                return answer, used, "", evidence
    return out, [], "", []
