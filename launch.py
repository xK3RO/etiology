"""Start a program with one Mesa version and see which driver it really loaded."""
import os
import pathlib
import re
import signal
import subprocess
import tempfile
import time
from typing import NamedTuple

from mesa import driver_folders, library_folders, opengl_folders
from processes import adopt_orphans, clean_up, started_by_us, stop_all, time_used


# The files of Mesa that OpenGL programs load. Newer versions have all drivers in one.
OPENGL = re.compile(r"/(libGLX_mesa|libEGL_mesa|libgallium-)[^/]*$|_dri\.so$")


def driver_files(folder, driver=None):
    pattern = f"{driver or ''}*.json"
    files = [file for place in driver_folders(folder) for file in sorted(place.glob(pattern))]
    if not files:
        raise SystemExit(f"{folder} has no Vulkan driver named {driver or 'anything'}.")
    return files


def environment(folder, cache, driver=None):
    """The system's own settings, plus the ones that point to this Mesa."""
    folder = pathlib.Path(folder).resolve()
    libraries = [*map(str, library_folders(folder)), os.environ.get("LD_LIBRARY_PATH")]
    opengl = opengl_folders(folder)
    settings = {
        "LIBGL_DRIVERS_PATH": ":".join(map(str, opengl)),
        "GBM_BACKENDS_PATH": ":".join(str(place.parent / "gbm") for place in opengl),
    }
    return os.environ | (settings if opengl else {}) | {
        "VK_DRIVER_FILES": ":".join(map(str, driver_files(folder, driver))),
        "LD_LIBRARY_PATH": ":".join(filter(None, libraries)),
        "MESA_SHADER_CACHE_DIR": cache,
    }


def loaded_drivers():
    """The driver files that are in the memory of the program right now."""
    found = set()
    for process in started_by_us():
        try:
            lines = (process / "maps").read_text().splitlines()
        except (FileNotFoundError, ProcessLookupError, PermissionError):
            continue
        for line in lines:
            path = line.split(maxsplit=5)[-1]
            if "/libvulkan_" in path or OPENGL.search(path):
                found.add(path)
    return found


def still_running(process):
    """A launcher can close normally while the game it started goes on."""
    if process.poll() is None:
        return True
    clean_up()
    return process.returncode == 0 and bool(started_by_us())


class Run(NamedTuple):
    code: int | None  # None if it still ran at the end
    # Every driver file it loaded. Vulkan loads all the drivers it may use, also the ones
    # for other graphics cards.
    loaded: set
    frozen: bool = False


def launch(command, folder, seconds, driver=None, output=None):
    """Run the command for some seconds and watch it. Returns a Run."""
    loaded = set()
    # A game that draws always needs some processor time. One that waits for a graphics
    # card that hangs doesn't.
    quiet_time = min(5, seconds / 2)
    # A new shader cache each time, so nothing is left over from another version.
    with tempfile.TemporaryDirectory() as cache:
        adopt_orphans()
        process = subprocess.Popen(command, env=environment(folder, cache, driver),
                                   start_new_session=True, stdout=output, stderr=output)
        end = time.monotonic() + seconds
        used = None
        try:
            while still_running(process) and time.monotonic() < end:
                loaded |= loaded_drivers()
                if used is None and time.monotonic() > end - quiet_time:
                    used = time_used()
                time.sleep(0.01)
            running = still_running(process)
            frozen = running and time_used() == used
        finally:  # also after Ctrl+C
            stop_all()
    return Run(None if running else process.returncode, loaded, frozen)


def judge(run, must_exit=False, may_idle=False):
    """Say in words how a run ended, and whether that counts as working."""
    code = run.code
    if code is None and run.frozen and not (must_exit or may_idle):
        return "frozen, it stopped using the processor", False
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
    if not opengl_folders(folder):
        # A Vulkan game can have a window or a launcher that uses the system's OpenGL.
        loaded = {path for path in loaded if not OPENGL.search(path)}
    return bool(loaded) and all(pathlib.Path(path).is_relative_to(folder) for path in loaded)


def needs_opengl(folder, loaded):
    """Did it only use OpenGL, while this version has no drivers for that?"""
    return bool(loaded) and all(map(OPENGL.search, loaded)) and not opengl_folders(pathlib.Path(folder))
