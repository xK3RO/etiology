"""Find the first version that fails."""
import functools
import subprocess


def compare(first, second):
    """Order two version numbers the way Ubuntu does, so 25.10 comes after 25.9."""
    if first == second:
        return 0
    older = subprocess.run(["dpkg", "--compare-versions", first, "lt", second]).returncode == 0
    return -1 if older else 1


def oldest_first(folders):
    return sorted(folders, key=functools.cmp_to_key(lambda a, b: compare(a.name, b.name)))


def between(names, good=None, bad=None):
    """Keep only the versions from the good one to the bad one. The names go from old to new."""
    for name in (good, bad):
        if name and name not in names:
            raise ValueError(f"{name} isn't downloaded")
    first = names.index(good) if good else 0
    last = names.index(bad) if bad else len(names) - 1
    if first >= last:
        raise ValueError("the good version must be older than the bad one")
    return names[first : last + 1]


def closest(numbers, middle):
    return min(numbers, key=lambda number: abs(number - middle))


def first_failure(versions, works):
    """Find the last version that works and the first that fails, by halving.

    The versions go from old to new. The oldest has to work and the newest has to fail,
    otherwise there is no change to find. works(version) can also return None, for a
    version that can't be tested. Returns all versions from the last good one to the first
    bad one, so the ones in between are those that couldn't be tested.
    """
    if len(versions) < 2:
        raise ValueError("there must be at least two versions")
    if works(versions[0]) is not True:
        raise ValueError(f"the oldest version, {versions[0]}, doesn't work either")
    if works(versions[-1]) is not False:
        raise ValueError(f"the newest version, {versions[-1]}, doesn't fail")
    good, bad = 0, len(versions) - 1
    untested = set(range(1, bad))
    while left := [number for number in untested if good < number < bad]:
        number = closest(left, (good + bad) // 2)
        untested.remove(number)
        result = works(versions[number])
        if result is True:
            good = number
        elif result is False:
            bad = number
    return versions[good : bad + 1]
