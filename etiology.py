"""Run a program with an older Mesa, without touching the one that is installed."""
import argparse
import datetime
import pathlib

import launch
import mesa


def fetch(options):
    folder = mesa.fetch(options.date, options.release or mesa.release_name(), "versions")
    print(folder)


def by_folder(paths):
    """Group driver files, so /a/libvulkan_lvp.so becomes {"/a": ["lvp"]}."""
    folders = {}
    for path in map(pathlib.Path, sorted(paths)):
        folders.setdefault(path.parent, []).append(path.stem.removeprefix("libvulkan_"))
    return folders


def run(options):
    code, loaded = launch.launch(options.command, options.folder, options.seconds, options.driver)
    ending, works = launch.judge(code, options.must_exit)
    known = launch.used_only(options.folder, loaded)
    print(f"{('works' if works else 'FAILS') if known else 'UNKNOWN'}: {ending}")
    for folder, names in by_folder(loaded).items():
        print(f"loaded {', '.join(names)} from {folder}")
    if not known:
        print("The program did not use this Mesa, so the result says nothing about it.")
    raise SystemExit(int(not works) if known else 2)


def read_options():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)

    get = commands.add_parser("fetch", help="download the Mesa that Ubuntu had on a date")
    get.add_argument("date", type=datetime.date.fromisoformat, help="such as 2025-03-01")
    get.add_argument("--release", help="Ubuntu's code name, such as noble")
    get.set_defaults(action=fetch)

    start = commands.add_parser("run", help="run a program with one Mesa version")
    start.add_argument("folder", type=pathlib.Path)
    start.add_argument("--seconds", type=float, default=20)
    start.add_argument("--must-exit", action="store_true",
                       help="the program should end by itself, so running on is a hang")
    start.add_argument("--driver", help="use one driver only, such as radeon or lvp")
    start.add_argument("command", nargs="+", help="the program, after --")
    start.set_defaults(action=run)
    return parser.parse_args()


if __name__ == "__main__":
    options = read_options()
    options.action(options)
