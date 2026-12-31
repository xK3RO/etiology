"""Run a program with an older Mesa, without touching the one that is installed."""
import argparse
import datetime
import pathlib

import launch
import mesa


def fetch(options):
    folder = mesa.fetch(options.date, options.release or mesa.release_name(), "versions")
    print(folder)


def run(options):
    code, loaded = launch.launch(options.command, options.folder, options.seconds, options.driver)
    print("still running, stopped" if code is None else f"exit code {code}")
    for path in sorted(loaded):
        print(f"driver used: {path}")
    if not loaded:
        print("no Vulkan driver was seen")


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
    start.add_argument("--driver", help="use one driver only, such as radeon or lvp")
    start.add_argument("command", nargs="+", help="the program, after --")
    start.set_defaults(action=run)
    return parser.parse_args()


if __name__ == "__main__":
    options = read_options()
    options.action(options)
