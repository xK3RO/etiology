import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from progress import Progress


class ProgressTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "search.json"
        output = contextlib.redirect_stdout(io.StringIO())
        output.__enter__()
        self.addCleanup(output.__exit__, None, None, None)

    def test_does_not_run_a_version_twice(self):
        first = Progress(self.path, ["game"], resume=False)
        for name, result in [("a", True), ("b", False), ("c", None)]:
            self.assertIs(first.test(name, lambda: result), result)
        second = Progress(self.path, ["game"], resume=True)
        for name, result in [("a", True), ("b", False), ("c", None)]:
            self.assertIs(second.test(name, self.fail), result)

    def test_a_frozen_computer_counts_as_a_failure(self):
        first = Progress(self.path, ["game"], resume=False)
        with self.assertRaises(MemoryError):  # stands for the power going off
            first.test("a", self.raise_error(MemoryError))
        self.assertIs(Progress(self.path, ["game"], resume=True).test("a", self.fail), False)

    def test_stopping_on_purpose_does_not(self):
        first = Progress(self.path, ["game"], resume=False)
        with self.assertRaises(KeyboardInterrupt):
            first.test("a", self.raise_error(KeyboardInterrupt))
        self.assertIs(Progress(self.path, ["game"], resume=True).test("a", lambda: True), True)

    def test_other_options_need_a_new_search(self):
        with self.assertRaises(SystemExit):
            Progress(self.path, ["game"], resume=True)
        Progress(self.path, ["game"], resume=False).test("a", lambda: True)
        with self.assertRaises(SystemExit):
            Progress(self.path, ["other game"], resume=True)

    @staticmethod
    def raise_error(error):
        def run():
            raise error
        return run


if __name__ == "__main__":
    unittest.main()
