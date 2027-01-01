"""Write down what a search found, as a start for a bug report."""
import pathlib
import platform
import re
import shlex
import shutil
import subprocess

COMPARE = "https://gitlab.freedesktop.org/mesa/mesa/-/compare"


def mesa_version(package):
    """25.0.7-0ubuntu0.24.04.1 is Mesa 25.0.7, packaged by Ubuntu."""
    return package.split("-")[0]


def where_to_look(good, bad):
    old, new = mesa_version(good), mesa_version(bad)
    if old == new:
        return (f"Both are Mesa {old}, so the cause is in what Ubuntu changed in its package. "
                "Report it to Ubuntu, not to Mesa.")
    return f"Changes in Mesa between the two: {COMPARE}/mesa-{old}...mesa-{new}"


def graphics_cards():
    if not shutil.which("lspci"):
        return ["unknown, because lspci is not installed"]
    lines = subprocess.run(["lspci"], capture_output=True, text=True).stdout.splitlines()
    cards = [line.split(": ", 1)[1] for line in lines if re.search(r"VGA|3D|Display", line)]
    return cards or ["none found"]


def system():
    release = dict(re.findall(r'^(\w+)="?([^"\n]*)', pathlib.Path("/etc/os-release").read_text(), re.M))
    return [
        f"System: {release.get('PRETTY_NAME', 'unknown')}",
        f"Kernel: {platform.release()}",
        *[f"Graphics card: {card}" for card in graphics_cards()],
    ]


def write(path, options, good, bad, untested, log):
    """good and bad are package versions, and log is the end of what the bad one printed."""
    lines = [
        "# Stopped working after a Mesa update",
        "",
        f"- Last version that works: {good}",
        f"- First version that fails: {bad}",
        *([f"- Could not be tested: {', '.join(untested)}"] if untested else []),
        *[f"- {line}" for line in system()],
        f"- Command: `{shlex.join(options.command)}`",
        f"- Driver: {options.driver or 'any'}",
        *(["- Judged by looking at the screen"] if options.ask else []),
        f"- Runs before a version counted as working: {options.times}",
        "",
        where_to_look(good, bad),
        "",
        "The end of the output from the version that fails:",
        "",
        *[f"    {line}" for line in log],
        "",
        "Before you post this: add the name of the game and what you saw, check that nobody "
        "reported it already, and try the newest Mesa too.",
    ]
    path.write_text("\n".join(lines) + "\n")
