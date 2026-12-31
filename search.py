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


def first_failure(versions, works):
    """Return the last version that works and the first that fails, by halving.

    The versions go from old to new. The oldest has to work and the newest has to fail,
    otherwise there is no change to find.
    """
    if len(versions) < 2:
        raise ValueError("there must be at least two versions")
    if not works(versions[0]):
        raise ValueError(f"the oldest version, {versions[0]}, fails too")
    if works(versions[-1]):
        raise ValueError(f"the newest version, {versions[-1]}, works too")
    good, bad = 0, len(versions) - 1
    while bad - good > 1:
        middle = (good + bad) // 2
        if works(versions[middle]):
            good = middle
        else:
            bad = middle
    return versions[good], versions[bad]
