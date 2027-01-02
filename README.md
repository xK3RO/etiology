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

Many older games are 32-bit programs, also when they run through Proton. Add
`--with-32bit` to `fetch` for those. It also works for versions you already have.

That is enough for games that use Vulkan, which Proton does for most Windows games. Games
that use OpenGL need more drivers, so add `--with-opengl` to `fetch` for those. It also works
for versions you already have. If you forget it, `run` says so. `--driver` only chooses a
Vulkan driver, and OpenGL always picks the one for your card.

A run works if the program is still going after 20 seconds (change it with
`--seconds`) or ends normally. It fails if the program crashes or ends with an
error. For a program that should end by itself, add `--must-exit`, and running too
long counts as a hang. If the program used some other driver, Etiology says so
instead of giving a result. It can't tell whether the picture
looks right, but a search can ask you, see below.

A game that is still running but used no processor time in the last 5 seconds counts as
frozen. Add `--may-idle` for a program that is allowed to do nothing for a while.

## Finding the update that broke it

First download every version Ubuntu had between a date when the game worked and one
when it didn't. May 2024 to December 2026 on Ubuntu 24.04 is 12 versions,
2.4 GB on disk, and takes a few minutes:

```
python3 etiology.py fetch 2024-05-01 2026-12-01
```

Then search. With 5 versions downloaded:

```
$ python3 etiology.py search --driver lvp --must-exit -- sh -c 'vulkaninfo --summary | grep "apiVersion.*1\.3"'
works  24.0.5-1ubuntu1: finished
FAILS  25.2.8-0ubuntu0.24.04.5: stopped with exit code 1, run 1 of 3
works  24.2.8-1ubuntu1~24.04.1: finished
FAILS  25.0.7-0ubuntu0.24.04.2: stopped with exit code 1, run 1 of 3
It broke between 24.2.8-1ubuntu1~24.04.1 and 25.0.7-0ubuntu0.24.04.2.
report.md has the start of a bug report.
```

What the program printed in each run is saved in `logs/`, and the end of it is shown
when a version fails.

`report.md` lists both versions, your system and card, and a link to the changes in Mesa
between the two. If both are the same Mesa, it says that Ubuntu's package is the cause.
Read it before you post it anywhere, since it also has your command and its output.

A bad driver can freeze the whole computer. If that happens, restart it and give the
same command again with `--resume`. The version that was running counts as failed, and
the ones before it don't run again.

On a newer Ubuntu you can also test the Mesa of an older one, such as with
`--release noble` for 24.04. If your system no longer has a library which that Mesa
needs, `fetch` adds it to the version's folder. If something is still missing it says so,
and `python3 etiology.py list` shows it again for every version you have.

Some bugs don't crash anything, but make the picture wrong. Add `--ask`, and the search
asks you after each version if it looked right. Look for the same thing every time, and use
`--times 1` so you only have to watch each version once.

If you already know more, search only a part, such as
`--good 24.2.8-1ubuntu1~24.04.1 --bad 25.2.8-0ubuntu0.24.04.5`. Both are tested again, to be sure.

If the program can't use a version, the search skips it and tries one next to it.

This example isn't a bug. It finds where Mesa's software driver moved from Vulkan 1.3
to 1.4. The search tests the oldest and the newest version, then keeps testing the
one in the middle. Each version runs 3 times (change it with `--times`), because some
crashes only happen now and then. A crash that is rarer than that can still be missed.

## Playing with a version that works

Until the bug is fixed, `play` runs the game with an older version, without a time limit.
The rest of your system keeps using the newest one:

```
python3 etiology.py play versions/24.2.8-1ubuntu1~24.04.1 -- vkcube
```

For a game in Steam, the same command should work as its launch option, with full paths
and `%command%` at the end. That hasn't been tried yet:

```
python3 /home/me/etiology/etiology.py play /home/me/etiology/versions/24.2.8-1ubuntu1~24.04.1 -- %command%
```

An old driver also misses newer security fixes, so go back when there is a fix.

## What it was tested on

It has only been tested on Ubuntu 24.04 and 26.04 with `vkcube`, `vulkaninfo`, `glxgears`, `glxinfo`, a small
program (`tests/devices.c`, also as 32-bit on 24.04) and Mesa's software driver, which
draws on the CPU. On 26.04, that was in a container. It hasn't been tested on a real
graphics card, with a 32-bit OpenGL program, with a real game, or with Proton yet.

## How it works

1. `mesa.py` reads the package list from
   [Ubuntu's snapshot archive](https://snapshot.ubuntu.com), checks each download
   against its checksum, and unpacks it without installing it.
2. `launch.py` sets `VK_DRIVER_FILES`, which tells Vulkan which driver to use, only
   for the program being tested. Each run gets a new, empty shader cache.
   For OpenGL it sets `LIBGL_DRIVERS_PATH` and `LD_LIBRARY_PATH` to the version's folder.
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
