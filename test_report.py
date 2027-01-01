import tempfile
import unittest
from argparse import Namespace
from pathlib import Path

import report


class ReportTest(unittest.TestCase):
    def test_links_to_the_changes_in_mesa(self):
        text = report.where_to_look("24.2.8-1ubuntu1~24.04.1", "25.0.7-0ubuntu0.24.04.1")
        self.assertIn("/mesa-24.2.8...mesa-25.0.7", text)

    def test_the_same_mesa_means_ubuntu_changed_something(self):
        text = report.where_to_look("25.2.8-0ubuntu0.24.04.4", "25.2.8-0ubuntu0.24.04.5")
        self.assertIn("Report it to Ubuntu", text)

    def test_has_what_a_reader_needs(self):
        options = Namespace(command=["game", "--save", "my save"], driver="radeon", times=3, ask=True)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "report.md"
            report.write(path, options, "1.0-1", "3.0-1", ["2.0-1"], ["it broke"])
            text = path.read_text()
        for part in ["works: 1.0-1", "fails: 3.0-1", "tested: 2.0-1", "game --save 'my save'",
                     "    it broke", "Kernel: ", "Graphics card: "]:
            self.assertIn(part, text)


if __name__ == "__main__":
    unittest.main()
