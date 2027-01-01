import unittest
from unittest import mock

import etiology


class AskTest(unittest.TestCase):
    def answer(self, *typed):
        with mock.patch("builtins.input", side_effect=typed):
            return etiology.ask("Did it look right?")

    def test_reads_an_answer(self):
        self.assertIs(self.answer("y"), True)
        self.assertIs(self.answer(" NO "), False)
        self.assertIs(self.answer("s"), None)

    def test_asks_again_until_it_understands(self):
        self.assertIs(self.answer("", "maybe", "yes"), True)

    def test_stops_if_nobody_is_there(self):
        with self.assertRaises(KeyboardInterrupt):
            self.answer(EOFError)
