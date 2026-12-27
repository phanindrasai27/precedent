"""Build shell-safe capture commands from untrusted run data."""
from __future__ import annotations

import shlex


def capture_add_command(path: str, options: list[tuple[str, object]]) -> str:
    """Render `precedent add` without letting values become shell syntax or flags."""
    if path.startswith("-"):
        path = "./" + path
    parts = ["precedent", "add"]
    parts.extend(f"--{name}={value}" for name, value in options)
    parts.append(path)
    return " ".join(shlex.quote(part) for part in parts)
