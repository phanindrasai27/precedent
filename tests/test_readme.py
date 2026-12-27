"""The README states the size of the suite once, on the line that shows how to run it.

The number is only worth stating if it is the number that command runs, so both are read from
that one line: the count from its comment, the collection from its arguments. A check that finds
a number anywhere in the file, or counts a set it chose for itself, can pass while the README is
wrong: the number can move to a comment under an unrelated example, and the command beside it can
be changed to one that runs something else. Both were demonstrated here. So the line is the unit:
one command, one number, and the collection that command names.
"""

import pathlib
import re
import shlex
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
README = ROOT / "README.md"

# The line a reader meets the command on: the one that runs the suite.
RUN = re.compile(r"^[ \t]*\$[ \t]+python3?[ \t]+-m[ \t]+unittest\b.*$", re.MULTILINE)
# The count as it is written on that line, in its comment.
COUNT = re.compile(r"#[ \t]*(\d+)[ \t]+tests?\b")
# Any count written anywhere, in a comment or in prose.
ANY_COUNT = re.compile(r"\b(\d+)[ \t]+tests?\b")

# The options of `unittest discover` that decide what is collected, and the field each sets.
DISCOVERY_OPTIONS = {
    "-s": "start", "--start-directory": "start",
    "-p": "pattern", "--pattern": "pattern",
    "-t": "top", "--top-level-directory": "top",
}


def readme():
    return README.read_text(encoding="utf-8")


def run_line(text):
    """The one line that documents the run command."""
    lines = RUN.findall(text)
    if len(lines) != 1:
        raise AssertionError(
            "README.md should document the run command on exactly one line, found "
            f"{len(lines)}: {lines}")
    return lines[0]


def stated_count(text, line):
    """The count the README states, which has to be the one on the documented command line."""
    everywhere = ANY_COUNT.findall(text)
    if len(everywhere) != 1:
        raise AssertionError(
            f"README.md should state the test count exactly once, found {everywhere}")
    on_line = COUNT.search(line)
    if on_line is None:
        raise AssertionError(
            "README.md states the test count, but not on the line that documents the command, so "
            f"a reader meets the number without the command it is true of: {line.strip()}")
    return int(on_line.group(1))


def command(text):
    """The command the documented line prints, as its arguments."""
    body = run_line(text).strip()
    if body.startswith("$"):
        body = body[1:].strip()
    argv = shlex.split(body.split("#", 1)[0].strip())
    if argv[:3] not in (["python3", "-m", "unittest"], ["python", "-m", "unittest"]):
        raise AssertionError(
            f"the documented line is not a unittest command this check can re-run: {body}")
    if "discover" not in argv[3:]:
        raise AssertionError(
            "the documented line runs a command that does not discover tests, so the number "
            f"beside it cannot be checked against what it runs: {body}")
    return argv


def discovery(argv):
    """The start directory, pattern and top level directory the command discovers with."""
    rest = argv[argv.index("discover") + 1:]
    found = {"start": ".", "pattern": "test*.py", "top": None}
    i = 0
    while i < len(rest):
        name, _, inline = rest[i].partition("=")
        if name in DISCOVERY_OPTIONS:
            if inline:
                value = inline
            elif i + 1 < len(rest):
                value = rest[i + 1]
                i += 1
            else:
                raise AssertionError(f"{name} in the README's command has no value")
            found[DISCOVERY_OPTIONS[name]] = value
        i += 1
    return found["start"], found["pattern"], found["top"] or found["start"]


def collection(text):
    """The tests the documented command collects, discovered the way it discovers them."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    start, pattern, top = discovery(command(text))
    loader = unittest.TestLoader()
    return loader.discover(str(ROOT / start), pattern=pattern,
                           top_level_dir=str(ROOT / top))


def ids(suite):
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            yield from ids(test)
        else:
            yield test.id()


class ReadmeCountTest(unittest.TestCase):
    """The test count the README states is the number the suite runs."""

    def test_the_stated_count_is_the_suite(self):
        text = readme()
        count = stated_count(text, run_line(text))
        suite = collection(text)
        collected = suite.countTestCases()
        # A regex that stops matching returns nothing, and a check that treats nothing as success
        # is the vacuous check this repository exists to catch. stated_count() fails on none and on
        # two, so by here the README states one number, on the command line, and this compares it
        # with the number that command collects.
        self.assertEqual(count, collected,
                         f"README.md says {count} tests on the line that runs them, that command "
                         f"collects {collected}")
        # The instrument is part of what it measures. If this file is moved out of the pattern, it
        # stops being collected and stops running, and the count it would have checked goes quiet
        # with it: the suite is one test smaller and still green. So the command the README
        # documents has to collect this check, and say so here.
        mine = f"{pathlib.Path(__file__).stem}.{type(self).__name__}.{self._testMethodName}"
        discovered = sorted(ids(suite))
        here = [i for i in discovered if f".{mine}" in f".{i}"]
        self.assertTrue(here,
                        f"the command the README documents does not collect this check: {mine} is "
                        f"not among the {len(discovered)} ids it collects, so the check runs "
                        "without being part of the set it counts")
