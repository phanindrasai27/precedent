"""commands: one runner, one registry per tool, and no way to name a command that is not there.

A claim used to carry its evidence as a sentence - `basis: "python3 -m unittest ...; exit 0"` -
and the only check on it was a regular expression for the word "exit" followed by a digit. A
sentence that mentions an exit code is not evidence; it is a sentence about evidence, and nothing
in this family could tell the two apart. That is the hole this module closes.

Now a claim carries a **command id**, `tool.name`, and the id resolves in that tool's own
registry: `<repo>/claims/commands.json`. The registry holds the argv, the exit code the command
is expected to produce, and the text it is expected to print. One runner executes it. An id that
does not resolve, a tool with no registry, an entry with no argv: all three are refusals, and the
refusal names what is missing.

The registry lives in the tool it describes, not here. A tool that changes its own CLI changes
its own registry in the same commit, and the grid that runs the ids goes red if it does not.
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

FORMAT = "commands/1"
ID = re.compile(r"^[a-z0-9][a-z0-9-]*\.[a-z0-9][a-z0-9._-]*$")


class Unresolved(ValueError):
    """A command id that cannot be turned into a run: the claim has nothing behind it."""


class Registry:
    """The runner. One object, every tool, no shell."""

    def __init__(self, family_root):
        self.root = Path(family_root)
        self._cache = {}

    def registry(self, tool: str) -> dict:
        if tool not in self._cache:
            path = self.root / tool / "claims" / "commands.json"
            if not path.is_file():
                raise Unresolved(f"{tool} carries no claims/commands.json, so no id of its can "
                                 f"resolve")
            doc = json.loads(path.read_text(encoding="utf-8"))
            if doc.get("format") != FORMAT:
                raise Unresolved(f"{path} is {doc.get('format')!r}, not {FORMAT}")
            commands = doc.get("commands")
            if not isinstance(commands, dict) or not commands:
                raise Unresolved(f"{path} names no commands")
            self._cache[tool] = commands
        return self._cache[tool]

    def entry(self, command_id: str) -> tuple:
        if not isinstance(command_id, str) or not ID.match(command_id):
            raise Unresolved(f"{command_id!r} is not a command id: an id is `tool.name`, lowercase, "
                             f"and a sentence naming a command is not one")
        tool, name = command_id.split(".", 1)
        commands = self.registry(tool)
        if name not in commands:
            raise Unresolved(f"{command_id} is not in {tool}/claims/commands.json")
        entry = dict(commands[name])
        entry.setdefault("exit", 0)
        entry.setdefault("cwd", ".")
        if not entry.get("argv"):
            raise Unresolved(f"{command_id} names no argv, so there is nothing to run")
        if not isinstance(entry["argv"], list):
            raise Unresolved(f"{command_id}'s argv is not a list; a shell string is not an argv")
        return tool, entry

    def run(self, command_id: str, timeout=None) -> tuple:
        """(output, exit code, entry). Raises Unresolved when the id cannot be run here."""
        tool, entry = self.entry(command_id)
        cwd = self.root / tool / entry["cwd"]
        if not cwd.is_dir():
            raise Unresolved(f"{command_id} runs in {cwd}, which is not here")
        try:
            done = subprocess.run(entry["argv"], cwd=str(cwd), capture_output=True, text=True,
                                  timeout=entry.get("timeout", timeout or 180))
        except FileNotFoundError as exc:
            raise Unresolved(f"{command_id} will not run: {exc.filename} is not here")
        except subprocess.TimeoutExpired:
            raise Unresolved(f"{command_id} did not finish in {entry.get('timeout', timeout or 180)}s")
        except OSError as exc:
            raise Unresolved(f"{command_id} will not run: {exc}")
        return (done.stdout or "") + (done.stderr or ""), done.returncode, entry

    def check(self, command_id: str, timeout=None) -> list:
        """Every reason this id is not evidence, or an empty list. This is what a build runs."""
        try:
            out, code, entry = self.run(command_id, timeout)
        except Unresolved as exc:
            return [str(exc)]
        why = []
        if code != entry["exit"]:
            first = next((l for l in out.splitlines() if l.strip()), "")
            why.append(f"{command_id} exits {code}, the registry says exit {entry['exit']}: "
                       f"{first[:120]}")
        needle = entry.get("contains")
        if needle and needle not in out:
            why.append(f"{command_id} does not print {needle!r}")
        return why
