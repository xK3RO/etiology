"""Start a program with one Mesa version and see which driver it really loaded."""
import os
import pathlib
import signal
import subprocess
import tempfile
import time

from mesa import LIBRARIES
from processes import adopt_orphans, clean_up, started_by_us, stop_all


def driver_files(folder, driver=None):
    files = sorted((folder / "usr/share/vulkan/icd.d").glob(f"{driver or ''}*.json"))
    if not files:
        raise SystemExit(f"{folder} has no Vulkan driver named {driver or 'anything'}.")
    return files


def environment(folder, cache, driver=None):
    """The system's own settings, plus the ones that point to this Mesa."""
    folder = pathlib.Path(folder).resolve()
    libraries = [str(folder / LIBRARIES), os.environ.get("LD_LIBRARY_PATH")]
    return os.environ | {
        "VK_DRIVER_FILES": ":".join(map(str, driver_files(folder, driver))),
        "LD_LIBRARY_PATH": ":".join(filter(None, libraries)),
        "MESA_SHADER_CACHE_DIR": cache,
    }


def loaded_drivers():
    """The Vulkan driver files that are in the memory of the program right now."""
    found = set()
    for process in started_by_us():
        try:
            lines = (process / "maps").read_text().splitlines()
        except (FileNotFoundError, ProcessLookupError, PermissionError):
            continue
        for line in lines:
            path = line.split(maxsplit=5)[-1]
            if "/libvulkan_" in path:
                found.add(path)
    return found


def still_running(process):
    """A launcher can close normally while the game it started goes on."""
    if process.poll() is None:
        return True
    clean_up()
    return process.returncode == 0 and bool(started_by_us())


def launch(command, folder, seconds, driver=None, output=None):
    """Run the command. Returns its exit code, or None if it still ran at the end,
    and every driver file it loaded. Vulkan loads all the drivers it may use, also the
    ones for other graphics cards.
    """
    loaded = set()
    # A new shader cache each time, so nothing is left over from another version.
    with tempfile.TemporaryDirectory() as cache:
        adopt_orphans()
        process = subprocess.Popen(command, env=environment(folder, cache, driver),
                                   start_new_session=True, stdout=output, stderr=output)
        end = time.monotonic() + seconds
        try:
            while still_running(process) and time.monotonic() < end:
                loaded |= loaded_drivers()
                time.sleep(0.01)
            code = None if still_running(process) else process.returncode
        finally:  # also after Ctrl+C
            stop_all()
    return code, loaded


def judge(code, must_exit=False):
    """Say in words how a run ended, and whether that counts as working."""
    if code is None:
        return ("hung", False) if must_exit else ("still running", True)
    # Shells and wrappers such as xvfb-run report a signal as 128 plus its number.
    number = -code if code < 0 else code - 128
    if number in {kind.value for kind in signal.Signals}:
        return f"crashed ({signal.Signals(number).name})", False
    return (f"stopped with exit code {code}", False) if code else ("finished", True)


def used_only(folder, loaded):
    """Did every driver come from this folder? If not, the run says nothing about it."""
    folder = pathlib.Path(folder).resolve()
    return bool(loaded) and all(pathlib.Path(path).is_relative_to(folder) for path in loaded)
