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

                self.assertEqual(search.first_failure(range(size), works), range(bad - 1, bad + 1))
                self.assertEqual(len(tried), len(set(tried)), "a version was tested twice")
                self.assertLessEqual(len(tried), 2 + (size - 2).bit_length())

    def test_searches_only_a_part(self):
        names = ["1", "2", "3", "4"]
        self.assertEqual(search.between(names), names)
        self.assertEqual(search.between(names, good="2"), ["2", "3", "4"])
        self.assertEqual(search.between(names, "2", "3"), ["2", "3"])
        for good, bad in [("3", "2"), ("2", "2"), ("5", None), (None, "1")]:
            with self.assertRaises(ValueError):
                search.between(names, good, bad)

    def test_skips_what_cannot_be_tested(self):
        for size in range(3, 9):
            for bad in range(1, size):
                for unknown in range(2 ** (size - 2)):
                    skipped = {i + 1 for i in range(size - 2) if unknown >> i & 1}

                    def works(version):
                        return None if version in skipped else version < bad

                    known = [version for version in range(size) if version not in skipped]
                    first = max(version for version in known if version < bad)
                    last = min(version for version in known if version >= bad)
                    found = search.first_failure(range(size), works)
                    self.assertEqual((found[0], found[-1]), (first, last))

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
