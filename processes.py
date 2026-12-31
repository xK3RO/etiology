"""Keep track of everything a program starts, so that all of it can be stopped."""
import ctypes
import os
import pathlib
import signal
import time

PR_SET_CHILD_SUBREAPER = 36  # from linux/prctl.h


def adopt_orphans():
    """Launchers often start a game and exit. Linux then gives the game to us, not to init."""
    ctypes.CDLL(None).prctl(PR_SET_CHILD_SUBREAPER, 1, 0, 0, 0)


def read_stat(process):
    # The name is in brackets and can have spaces in it, so read from the last bracket on.
    return (process / "stat").read_text().rpartition(")")[2].split()


def parent_of(process):
    return int(read_stat(process)[1])


def time_used():
    """The processor time that each process has used so far."""
    used = {}
    for path in started_by_us():
        try:
            used[path.name] = tuple(read_stat(path)[11:13])  # in the program, and in Linux for it
        except (FileNotFoundError, ProcessLookupError):
            pass
    return used


def started_by_us():
    """The /proc folder of every process that this one started, directly or not."""
    children = {}
    for path in pathlib.Path("/proc").glob("[0-9]*"):
        try:
            children.setdefault(parent_of(path), []).append(path)
        except (FileNotFoundError, ProcessLookupError):
            pass  # it ended while we were looking
    found, waiting = [], [os.getpid()]
    while waiting:
        for path in children.get(waiting.pop(), []):
            found.append(path)
            waiting.append(int(path.name))
    return found


def clean_up():
    """Collect the ones that ended, which otherwise stay in the list."""
    try:
        while os.waitpid(-1, os.WNOHANG)[0]:
            pass
    except ChildProcessError:
        pass


def stop_all(patience=5):
    """Ask everything to close, and force what is still there after some seconds."""
    for kind in [signal.SIGTERM, signal.SIGKILL]:
        for path in started_by_us():
            try:
                os.kill(int(path.name), kind)
            except ProcessLookupError:
                pass
        end = time.monotonic() + patience
        while started_by_us() and time.monotonic() < end:
            clean_up()
            time.sleep(0.02)
