import unittest
from pathlib import Path

import search


class SearchTest(unittest.TestCase):
    def test_finds_every_possible_change(self):
        for size in range(2, 20):
            for bad in range(1, size):
                tried = []

                def works(version):
                    tried.append(version)
                    return version < bad

                self.assertEqual(search.first_failure(range(size), works), (bad - 1, bad))
                self.assertEqual(len(tried), len(set(tried)), "a version was tested twice")
                self.assertLessEqual(len(tried), 2 + (size - 2).bit_length())

    def test_needs_a_change_to_find(self):
        for works in [lambda version: True, lambda version: False]:
            with self.assertRaises(ValueError):
                search.first_failure([1, 2, 3], works)
        with self.assertRaises(ValueError):
            search.first_failure([1], lambda version: True)

    def test_sorts_like_ubuntu(self):
        names = ["25.10.0-1", "25.2.8-0ubuntu0.24.04.5", "25.2.8-0ubuntu0.24.04.10", "25.9.0-1"]
        found = search.oldest_first(map(Path, names))
        self.assertEqual([path.name for path in found], [names[i] for i in (1, 2, 3, 0)])


if __name__ == "__main__":
    unittest.main()
