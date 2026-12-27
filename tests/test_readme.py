import pathlib
import re
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
README = ROOT / "README.md"

# The README states the size of the suite in one place, on the line that shows how to run it. One
# number in one place, because a second copy is a second thing to forget.
CLAIM = re.compile(r"(\d+)\s+tests\b")


def stated(text):
    return [int(n) for n in CLAIM.findall(text)]


def collected():
    """The number of tests the documented command collects, counted the same way it runs."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    loader = unittest.TestLoader()
    suite = loader.discover(str(ROOT / "tests"), pattern="test_*.py",
                            top_level_dir=str(ROOT / "tests"))
    return suite.countTestCases()


class ReadmeCountTest(unittest.TestCase):
    """The test count the README states is the number the suite runs."""

    def test_the_stated_count_is_the_suite(self):
        found = stated(README.read_text(encoding="utf-8"))
        # A regex that stops matching returns nothing, and a check that treats nothing as success
        # is the vacuous check this repository exists to catch. So: no number fails, two fail.
        self.assertEqual(len(found), 1,
                         f"README.md should state the test count exactly once, found {found}")
        count = collected()
        self.assertEqual(found[0], count,
                         f"README.md says {found[0]} tests, the suite collects {count}")
