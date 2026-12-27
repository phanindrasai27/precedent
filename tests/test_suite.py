"""The README's count check is only a check while it is collected.

A test that stops being collected stops failing: rename the file and the suite is one test
smaller, still green, while the number it guards drifts on unchecked. The check cannot assert its
own absence, because a module that is not collected never runs, so something outside it has to.
This is that something: the set the suite actually runs must contain the check.

The command here is written out rather than read from the README, because this guard has to hold
when the README, or the check's parsing of it, is the thing that broke.
"""

import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent

# The command .github/workflows/check.yml runs.
PATTERN = "test_*.py"
# The check this file exists to keep in the set. If the check is ever renamed on purpose, this
# line is what has to change with it.
CHECK = "test_readme.ReadmeCountTest.test_the_stated_count_is_the_suite"


def ids(suite):
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            yield from ids(test)
        else:
            yield test.id()


class SuiteTest(unittest.TestCase):
    """Every check that guards the suite is itself in the set it counts."""

    def test_the_readme_count_check_is_collected(self):
        loader = unittest.TestLoader()
        suite = loader.discover(str(ROOT / "tests"), pattern=PATTERN,
                                top_level_dir=str(ROOT / "tests"))
        discovered = sorted(ids(suite))
        here = [i for i in discovered if i.startswith("test_readme.")]
        self.assertTrue(CHECK in discovered,
                        f"the suite does not collect {CHECK}: it collects {len(discovered)} ids, "
                        f"{len(here)} of them from test_readme. tests/test_readme.py has been "
                        "renamed, moved or deleted, so the README's test count is unchecked. "
                        "Renaming it must fail here rather than shrink the suite quietly.")
