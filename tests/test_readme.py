"""Every document that states the size of the suite states it where the command is printed.

The reference is the tree, not any document: the suite is the tests directory discovered with
test_*.py, which is also the command CI runs. That set of ids is computed here from the tree. A
document that states the size of the suite is then held to two things: the number on its command
line equals the size of that set, and the command on that line collects exactly that set. The
second is what stops a narrowed command passing: the documented command is compared with the tree,
so a pattern that collects fewer tests differs from the reference instead of agreeing with itself.
A command can be the suite's own python invocation or a make target, which is resolved through the
Makefile's recipe for it, so a number beside `make test` is checked against what `make test` runs.

Three ways this check was passing while the thing it claims to check was broken, all demonstrated
on 5b06f75: the count could sit anywhere in the file, because the regex scanned the whole file; the
documented command could be changed to one that collects far fewer tests while the number stayed,
because the check discovered with a pattern of its own; and the check could leave the set it
measures by being renamed, because nothing asserted it was collected. The first two are closed
here, per document; the third by the assertion at the end and by tests/test_suite.py.
"""

import pathlib
import re
import shlex
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
CONTRIBUTING = ROOT / "CONTRIBUTING.md"
DOCUMENTS = (README, CONTRIBUTING)
MAKEFILE = ROOT / "Makefile"

# The suite, as the tree defines it and as .github/workflows/check.yml runs it. Written here and
# read from no document, so a number a document states is compared with the tree and not with the
# document's own account of itself.
CANONICAL_START = "tests"
CANONICAL_PATTERN = "test_*.py"

# A line that invokes unittest, with or without a `$` prompt, and a line that runs a make target
# whose recipe is read from the Makefile. Both are candidates; a document may document one command.
PYTHON_RUN = re.compile(r"^[^\n]*\bpython3?[ \t]+-m[ \t]+unittest\b[^\n]*$", re.MULTILINE)
MAKE_RUN = re.compile(r"^[ \t]*\$?[ \t]*make[ \t]+([A-Za-z0-9_.-]+)[ \t]*(?:#.*)?$", re.MULTILINE)
# The count as it is written on that line, in its comment.
COUNT = re.compile(r"#[ \t]*(\d+)[ \t]+tests?\b")
# Any count written anywhere, in a comment or in prose.
ANY_COUNT = re.compile(r"\b(\d+)[ \t]+tests?\b")
# A Makefile variable assignment, with `?=` and `=` read the same way.
MAKE_VARIABLE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)[ \t]*[?:]?=[ \t]*(.*)$")
# The options of `unittest discover` that decide what is collected, and the field each sets.
DISCOVERY_OPTIONS = {
    "-s": "start", "--start-directory": "start",
    "-p": "pattern", "--pattern": "pattern",
    "-t": "top", "--top-level-directory": "top",
}
UNITTEST = (["python3", "-m", "unittest"], ["python", "-m", "unittest"])


def discovered(start, pattern, top):
    """The ids the tree's tests collect, discovered the way unittest discovers them."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    loader = unittest.TestLoader()
    suite = loader.discover(str(ROOT / start), pattern=pattern,
                            top_level_dir=str(ROOT / (top or start)))
    return suite_ids(suite)


def suite_ids(suite):
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            yield from suite_ids(test)
        else:
            yield test.id()


def canonical_ids():
    """The suite as the tree defines it: the reference every document is held to."""
    return sorted(discovered(CANONICAL_START, CANONICAL_PATTERN, None))


def make_variables():
    variables = {}
    for line in MAKEFILE.read_text(encoding="utf-8").splitlines():
        found = MAKE_VARIABLE.match(line)
        if found:
            variables.setdefault(found.group(1), found.group(2).strip())
    return variables


def expand(text, variables):
    """$(NAME) replaced by the value the Makefile gives it, until nothing is left to replace."""
    for _ in range(10):
        found = re.search(r"\$\(([A-Za-z_][A-Za-z0-9_]*)\)", text)
        if found is None:
            return text
        name = found.group(1)
        if name not in variables:
            raise AssertionError(f"the Makefile uses $({name}) without defining it")
        text = text[:found.start()] + variables[name] + text[found.end():]
    raise AssertionError(f"the Makefile's $() expansion does not settle: {text}")


def make_recipe(target):
    """The commands the Makefile runs for a target. A target with no recipe is not a command, and
    reading it as one would leave the number beside it unchecked."""
    recipe = []
    inside = False
    for line in MAKEFILE.read_text(encoding="utf-8").splitlines():
        if re.match(rf"^{re.escape(target)}[ \t]*:", line):
            inside = True
            continue
        if not inside:
            continue
        if line.startswith("\t") and line.strip():
            recipe.append(line.strip())
        elif line.strip():
            break
    if not recipe:
        raise AssertionError(f"the Makefile has no recipe for `make {target}`")
    return recipe


def make_command(body):
    """The command a documented `make <target>` line runs, when that recipe runs the tests."""
    targets = [word for word in shlex.split(body)[1:] if not word.startswith("-")]
    if len(targets) != 1:
        raise AssertionError(f"the documented line does not name one make target: {body}")
    recipe = make_recipe(targets[0])
    variables = make_variables()
    for step in recipe:
        words = shlex.split(expand(step, variables))
        while words and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", words[0]):
            words.pop(0)  # an environment assignment in front of the command, not the command
        if words[:3] in UNITTEST and "discover" in words[3:]:
            return words
    raise AssertionError(
        f"`make {targets[0]}` does not run a unittest discovery command this check can re-run: "
        f"{recipe}")


def command(line):
    """The command a documented line prints, as its arguments."""
    body = line.strip()
    if body.startswith("$"):
        body = body[1:].strip()
    body = body.split("#", 1)[0].strip()
    if body.split()[0] == "make":
        return make_command(body)
    argv = shlex.split(body)
    if argv[:3] not in UNITTEST:
        raise AssertionError(
            f"the documented line is not a unittest command this check can re-run: {body}")
    if "discover" not in argv[3:]:
        raise AssertionError(
            "the documented line runs a command that does not discover tests, so the number "
            f"beside it cannot be checked against what it runs: {body}")
    return argv


def resolves(line):
    try:
        command(line)
    except AssertionError:
        return False
    return True


def run_line(text, name):
    """The one line in the document that documents a command which runs the tests. Every line that
    invokes unittest counts, prompted or not, so a second documented command cannot hide."""
    lines = [found.group(0) for found in PYTHON_RUN.finditer(text)]
    # A make target is a candidate only when its recipe really runs the tests; `make demo` is not.
    lines += [found.group(0) for found in MAKE_RUN.finditer(text) if resolves(found.group(0))]
    if len(lines) != 1:
        raise AssertionError(
            f"{name} should document one command that runs the tests, found {len(lines)}: {lines}")
    return lines[0]


def stated_count(text, line, name):
    """The count the document states, which has to be the one on its documented command line."""
    everywhere = ANY_COUNT.findall(text)
    if len(everywhere) != 1:
        raise AssertionError(
            f"{name} should state the test count exactly once, found {everywhere}")
    on_line = COUNT.search(line)
    if on_line is None:
        raise AssertionError(
            f"{name} states the test count, but not on the line that documents the command, so a "
            f"reader meets the number without the command it is true of: {line.strip()}")
    return int(on_line.group(1))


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
                raise AssertionError(f"{name} in the documented command has no value")
            found[DISCOVERY_OPTIONS[name]] = value
        i += 1
    return found["start"], found["pattern"], found["top"]


def documented_ids(line):
    """The ids the documented command collects, discovered the way that command discovers them."""
    return sorted(discovered(*discovery(command(line))))


class ReadmeCountTest(unittest.TestCase):
    """Every document that states the suite's size states the tree's number, and its command."""

    def test_the_stated_count_is_the_suite(self):
        reference = canonical_ids()
        for document in DOCUMENTS:
            with self.subTest(document=document.name):
                # A file that is gone must fail here rather than drop out of the loop: a check
                # that covers less as the documents change is the vacuous check, one file over.
                self.assertTrue(document.exists(), f"{document.name} is gone")
                text = document.read_text(encoding="utf-8")
                line = run_line(text, document.name)
                # A regex that stops matching returns nothing, and a check that treats nothing as
                # success is the vacuous check this repository exists to catch. stated_count()
                # fails on none and on two, so by here the document states one number, on its
                # command line, and this compares it with the size of the tree's suite.
                count = stated_count(text, line, document.name)
                self.assertEqual(count, len(reference),
                                 f"{document.name} says {count} tests on the line that runs them, "
                                 f"the tree's suite is {len(reference)}")
                # The number is the claim; the command is the claim's evidence. Compared as sets
                # of ids against the tree, not counts against counts, so a command that collects a
                # different set of the same size fails too.
                collected = documented_ids(line)
                known = set(reference)
                missing = [i for i in reference if i not in set(collected)]
                extra = [i for i in collected if i not in known]
                if missing or extra:
                    self.fail(
                        f"the command {document.name} documents does not collect the suite: it "
                        f"collects {len(collected)} ids, the tree has {len(reference)}"
                        + (f", {len(missing)} missing here, first {missing[:2]}"
                           if missing else "")
                        + (f", {len(extra)} here and not in the tree" if extra else ""))
        # The instrument is part of what it measures. If this file is moved out of the pattern, it
        # stops being collected and stops running, and the counts it would have checked go quiet
        # with it: the suite is one test smaller and still green. So the tree's suite has to
        # contain this check, and say so here; tests/test_suite.py holds the same line for a
        # renamed module, which cannot assert its own absence.
        mine = f"{pathlib.Path(__file__).stem}.{type(self).__name__}.{self._testMethodName}"
        here = [i for i in reference if f".{mine}" in f".{i}"]
        self.assertTrue(here,
                        f"the tree's suite does not collect this check: {mine} is not among the "
                        f"{len(reference)} ids it collects, so the check runs without being part "
                        "of the set it counts")
