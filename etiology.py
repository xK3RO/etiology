"""Run a program with an older Mesa, without touching the one that is installed."""
import argparse
import datetime
import pathlib
import subprocess

import launch
import mesa
import report
import search as searching
from progress import WORDS, Progress

REPORT = pathlib.Path("report.md")
PROGRESS = pathlib.Path("search.json")
VERSIONS = pathlib.Path("versions")
LOGS = pathlib.Path("logs")  # what the program printed in each run of a search


def fetch(options):
    release = options.release or mesa.release_name()
    until = options.until or options.date
    kinds = ["amd64", "i386"] if options.with_32bit else ["amd64"]
    for folder in mesa.fetch_all(options.date, until, release, VERSIONS, kinds, options.with_opengl):
        print(folder, flush=True)
        warn_missing(folder)


def warn_missing(folder):
    for name, drivers in mesa.missing_libraries(folder).items():
        print(f"  {name} is missing, so these won't work: {', '.join(drivers)}")


def downloaded():
    folders = [path for path in VERSIONS.glob("[0-9]*") if path.is_dir()]
    return searching.oldest_first(folders)


def show(options):
    """List the downloaded versions, and what is wrong with them."""
    for folder in downloaded():
        print(folder)
        warn_missing(folder)


def by_folder(paths):
    """Group driver files, so /a/libvulkan_lvp.so becomes {"/a": ["lvp"]}."""
    folders = {}
    for path in map(pathlib.Path, sorted(paths)):
        folders.setdefault(path.parent, []).append(mesa.driver_name(path))
    return folders


def suggest_opengl(folder, loaded):
    if launch.needs_opengl(folder, loaded):
        print("It uses OpenGL. Add those drivers with fetch and --with-opengl.")


def run(options):
    result = launch.launch(options.command, options.folder, options.seconds, options.driver)
    ending, works = launch.judge(result, options.must_exit, options.may_idle)
    known = launch.used_only(options.folder, result.loaded)
    print(f"{('works' if works else 'FAILS') if known else 'UNKNOWN'}: {ending}")
    for folder, names in by_folder(result.loaded).items():
        print(f"loaded {', '.join(names)} from {folder}")
    if not known:
        print("The program did not use this Mesa, so the result says nothing about it.")
        suggest_opengl(options.folder, result.loaded)
    raise SystemExit(int(not works) if known else 2)


def play(options):
    """Start a program and leave it alone until it ends."""
    # Kept between runs, unlike in a test, so the game doesn't have to warm up every time.
    cache = options.folder.resolve() / "shader-cache"
    cache.mkdir(exist_ok=True)
    settings = launch.environment(options.folder, str(cache), options.driver)
    raise SystemExit(subprocess.run(options.command, env=settings).returncode)


def last_lines(path, count=5):
    return path.read_text(errors="replace").splitlines()[-count:]


def show_log(path):
    for line in last_lines(path):
        print(f"         | {line}", flush=True)


def log_path(folder, number):
    return LOGS / f"{folder.name}-run{number}.txt"


def write_report(options, found):
    good, *untested, bad = [folder.name for folder in found]
    logs = [log_path(found[-1], number) for number in range(1, options.times + 1)]
    logs = [log for log in logs if log.exists()]
    # The last run is the one that failed, since a version isn't run again after that.
    log = last_lines(logs[-1], 20) if logs else []
    report.write(REPORT, options, good, bad, untested, log)
    print(f"{REPORT} has the start of a bug report.")


ANSWERS = {"y": True, "yes": True, "n": False, "no": False, "s": None, "skip": None}


def ask(question):
    """Returns True for yes, False for no and None for someone who can't tell."""
    answer = ""
    while answer not in ANSWERS:
        try:
            answer = input(f"{question} [y = yes, n = no, s = skip this version] ").strip().lower()
        except EOFError:
            raise KeyboardInterrupt  # there is nobody to ask, so stop like with Ctrl+C
    return ANSWERS[answer]


def try_version(folder, options):
    """Run a version a few times, because some crashes only happen now and then.

    Returns None if the program didn't use this version, so the runs say nothing about it.
    """
    LOGS.mkdir(exist_ok=True)
    for number in range(1, options.times + 1):
        log = log_path(folder, number)
        with log.open("w") as file:
            result = launch.launch(options.command, folder, options.seconds, options.driver, file)
        ending, works = launch.judge(result, options.must_exit, options.may_idle)
        if not launch.used_only(folder, result.loaded):
            print(f"SKIP   {folder.name}: {ending}, but the program didn't use this version")
            suggest_opengl(folder, result.loaded)
            show_log(log)
            return None
        if not works:
            print(f"FAILS  {folder.name}: {ending}, run {number} of {options.times}")
            show_log(log)
            return False
    works = ask(f"{folder.name} is done. Did it look right?") if options.ask else True
    note = {True: ending, False: "you said it looked wrong", None: "you skipped it"}[works]
    print(f"{WORDS[works]} {folder.name}: {note}", flush=True)
    return works


def search(options):
    question = [options.command, options.driver, options.seconds, options.must_exit,
                options.may_idle, options.times, options.ask]
    progress = Progress(PROGRESS, question, options.resume)

    def works(folder):
        return progress.test(folder.name, lambda: try_version(folder, options))

    folders = {folder.name: folder for folder in downloaded()}
    try:
        names = searching.between(list(folders), options.good, options.bad)
        found = searching.first_failure([folders[name] for name in names], works)
    except ValueError as error:
        raise SystemExit(f"Nothing to find: {error}.")
    print(f"It broke between {found[0].name} and {found[-1].name}.")
    if len(found) > 2:
        print(f"Between those, {len(found) - 2} could not be tested.")
    write_report(options, found)


def version_name(text):
    """Allow versions/24.0.9 as well as 24.0.9."""
    return pathlib.Path(text).name


def add_run_options(parser):
    parser.add_argument("--seconds", type=float, default=20)
    parser.add_argument("--must-exit", action="store_true",
                        help="the program should end by itself, so running on is a hang")
    parser.add_argument("--may-idle", action="store_true",
                        help="the program may do nothing for a while, so don't call that frozen")
    parser.add_argument("--driver", help="use one Vulkan driver only, such as radeon or lvp")
    parser.add_argument("command", nargs="+", help="the program, after --")


def read_options():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)

    get = commands.add_parser("fetch", help="download the Mesa that Ubuntu had on a date")
    get.add_argument("date", type=datetime.date.fromisoformat, help="such as 2025-03-01")
    get.add_argument("until", type=datetime.date.fromisoformat, nargs="?",
                     help="a later date, to get every version between the two")
    get.add_argument("--release", help="Ubuntu's code name, such as noble")
    get.add_argument("--with-32bit", action="store_true", help="also get the drivers for 32-bit games")
    get.add_argument("--with-opengl", action="store_true", help="also get the drivers for OpenGL games")
    get.set_defaults(action=fetch)

    commands.add_parser("list", help="show the downloaded versions").set_defaults(action=show)

    start = commands.add_parser("run", help="run a program with one Mesa version")
    start.add_argument("folder", type=pathlib.Path)
    add_run_options(start)
    start.set_defaults(action=run)

    keep = commands.add_parser("play", help="run a program with one version for as long as you like")
    keep.add_argument("folder", type=pathlib.Path)
    keep.add_argument("--driver", help="use one Vulkan driver only, such as radeon or lvp")
    keep.add_argument("command", nargs="+", help="the program, after --")
    keep.set_defaults(action=play)

    find = commands.add_parser("search", help="find the first downloaded version that fails")
    find.add_argument("--times", type=int, default=3, help="runs before a version counts as working")
    find.add_argument("--ask", action="store_true",
                      help="ask you if it looked right, for bugs that only show on the screen")
    find.add_argument("--good", type=version_name,
                      help="the newest version you know works, instead of the oldest one")
    find.add_argument("--bad", type=version_name,
                      help="the oldest version you know fails, instead of the newest one")
    find.add_argument("--resume", action="store_true", help="go on with a search that was cut off")
    add_run_options(find)
    find.set_defaults(action=search)
    return parser.parse_args()


if __name__ == "__main__":
    options = read_options()
    try:
        options.action(options)
    except KeyboardInterrupt:
        raise SystemExit("\nStopped.")
