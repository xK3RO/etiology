# Etiology

Finds which update broke a game on Linux.

Games on Linux depend on parts that update on their own, such as the graphics
driver (Mesa). When a game stops working after an update, Etiology is meant to
test older versions for you and name the one that did it. Your installed driver is
never changed.

## What works today

This is an early version. It downloads the Mesa that Ubuntu had on any date,
unpacks it into a folder, and runs a program with it. It also shows which driver
file the program really loaded, so you know the test used the right one.

You need Ubuntu on a normal 64-bit PC, and Python 3.10 or newer. There is nothing
else to install.

```
$ python3 etiology.py fetch 2024-10-01
versions/24.0.9-0ubuntu0.1

$ python3 etiology.py run versions/24.0.9-0ubuntu0.1 --driver lvp -- vkcube
Selected GPU 0: llvmpipe (LLVM 17.0.6, 256 bits), type: Cpu
works: still running
loaded lvp from /home/user/etiology/versions/24.0.9-0ubuntu0.1/usr/lib/x86_64-linux-gnu
```

A run works if the program is still going after 20 seconds (change it with
`--seconds`) or ends normally. It fails if the program crashes or ends with an
error. For a program that should end by itself, add `--must-exit`, and running too
long counts as a hang. If the program used some other driver, Etiology says so
instead of giving a result. It can't tell yet whether the picture looks right, or
whether a game that is still running has frozen.

It has only been tested on Ubuntu 24.04 with `vkcube`, `vulkaninfo` and Mesa's
software driver, which draws on the CPU. It hasn't been tested on a real graphics
card, with a real game, or with Proton yet.

## How it works

1. `mesa.py` reads the package list from
   [Ubuntu's snapshot archive](https://snapshot.ubuntu.com), checks each download
   against its checksum, and unpacks it without installing it.
2. `launch.py` sets `VK_DRIVER_FILES`, which tells Vulkan which driver to use, only
   for the program being tested. Each run gets a new, empty shader cache.
3. While the program runs, it reads `/proc/PID/maps` to see which driver files are
   in memory. Vulkan loads the drivers for every kind of card, so name yours to test
   only that one, such as `--driver radeon` for AMD.

Vulkan ignores `VK_DRIVER_FILES` for programs that run as root through `sudo` or
similar, so don't start games that way.

## Staying safe

- Back up a game's saves first. An older version can damage them.
- Only test games you play alone or offline. Stay away from games with anti-cheat.

## Earlier work

[Mesa's documentation](https://docs.mesa3d.org) explains how to search for a bad
change by hand with `git bisect`. Etiology uses finished packages instead, so
nothing has to be compiled.

## License

[Apache 2.0](LICENSE)
