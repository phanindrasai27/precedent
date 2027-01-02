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

An entry may also declare a **setup**: an argv that runs before the argv, for a command that
cannot pass on a fresh clone until something is installed. `npm test` in a clone with no
`node_modules` exits 1, and that is the dependency not being there rather than the tests failing,
so the two are kept apart: a setup that does not run is `SetupFailed`, and it says the command
was never run. Declaring the setup is what makes the entry runnable by the same runner that runs
everything else; narrowing the entry to whatever happens to pass bare would hide the gap.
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


class SetupFailed(Unresolved):
    """An entry's declared setup did not run, so its argv never did.

    Kept apart from the argv's own exit code because they are different facts about different
    people's work. A dependency that is not installed on the runner is not the repository failing
    its tests, and a runner that reported them the same way would send a maintainer looking for a
    defect that is not there.
    """


_RUNS = {}


class Registry:
    """The runner. One object, every tool, no shell.

    A command runs at most once per process, whatever number of cells name it. Several cells share
    one command on purpose - the same demo demonstrates two properties - and re-running it for each
    cell made the grid slower the more honest it got, which is the wrong direction for the first
    check a stranger runs.
    """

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
        if entry.get("setup") is not None:
            if not isinstance(entry["setup"], list):
                raise Unresolved(f"{command_id}'s setup is not a list; a shell string is not an argv")
            if not entry["setup"]:
                entry["setup"] = None
        return tool, entry

    def run(self, command_id: str, timeout=None) -> tuple:
        """(output, exit code, entry). Raises Unresolved when the id cannot be run here."""
        key = (str(self.root.resolve()), command_id)
        if key in _RUNS:
            return _RUNS[key]
        tool, entry = self.entry(command_id)
        cwd = self.root / tool / entry["cwd"]
        if not cwd.is_dir():
            raise Unresolved(f"{command_id} runs in {cwd}, which is not here")
        setup = entry.get("setup")
        if setup:
            try:
                prepared = subprocess.run(setup, cwd=str(cwd), capture_output=True, text=True,
                                          timeout=entry.get("setup_timeout", 900))
            except FileNotFoundError as exc:
                raise Unresolved(f"{command_id}'s setup will not run: {exc.filename} is not here")
            except subprocess.TimeoutExpired:
                raise SetupFailed(f"{command_id}'s setup did not finish in "
                                  f"{entry.get('setup_timeout', 900)}s, so the command never ran")
            except OSError as exc:
                raise Unresolved(f"{command_id}'s setup will not run: {exc}")
            if prepared.returncode != 0:
                text = (prepared.stdout or "") + (prepared.stderr or "")
                last = next((l for l in reversed(text.splitlines()) if l.strip()), "")[:120]
                raise SetupFailed(f"{command_id}: its declared setup exits "
                                  f"{prepared.returncode}, so the command never ran: {last}")
        try:
            done = subprocess.run(entry["argv"], cwd=str(cwd), capture_output=True, text=True,
                                  timeout=entry.get("timeout", timeout or 180))
        except FileNotFoundError as exc:
            raise Unresolved(f"{command_id} will not run: {exc.filename} is not here")
        except subprocess.TimeoutExpired:
            raise Unresolved(f"{command_id} did not finish in {entry.get('timeout', timeout or 180)}s")
        except OSError as exc:
            raise Unresolved(f"{command_id} will not run: {exc}")
        result = ((done.stdout or "") + (done.stderr or ""), done.returncode, entry)
        _RUNS[key] = result
        return result

    def measure(self, command_id: str, timeout=None) -> dict:
        """The state of this id and why, without flattening the reason a command did not run.

        `check` answers "is this evidence"; this answers "and if not, whose fault is it". A setup
        that did not run and an argv that exited wrong are both not-evidence, and they are not the
        same finding.
        """
        try:
            out, code, entry = self.run(command_id, timeout)
        except SetupFailed as exc:
            return {"state": "setup failed", "why": [str(exc)]}
        except Unresolved as exc:
            return {"state": "failed", "why": [str(exc)]}
        why = []
        if code != entry["exit"]:
            first = next((l for l in out.splitlines() if l.strip()), "")
            why.append(f"{command_id} exits {code}, the registry says exit {entry['exit']}: "
                       f"{first[:120]}")
        needle = entry.get("contains")
        if needle and needle not in out:
            why.append(f"{command_id} does not print {needle!r}")
        return {"state": "failed" if why else "ok", "why": why}

    def check(self, command_id: str, timeout=None) -> list:
        """Every reason this id is not evidence, or an empty list. This is what a build runs."""
        return self.measure(command_id, timeout)["why"]
