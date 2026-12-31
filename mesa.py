"""Get old Mesa versions from Ubuntu's snapshot archive, without installing them."""
import functools
import hashlib
import json
import lzma
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import urllib.error
import urllib.request

ARCHIVE = "https://snapshot.ubuntu.com/ubuntu"
MESA = "mesa-vulkan-drivers"
DRIVERS = "usr/share/vulkan/icd.d"
# Older games are 32-bit programs, which need 32-bit drivers. Those go in a folder of their
# own, because Ubuntu gives some of the files the same name.
KINDS = {"amd64": (".", "usr/lib/x86_64-linux-gnu"), "i386": ("32bit", "usr/lib/i386-linux-gnu")}


def driver_folders(folder):
    return [folder / place / DRIVERS for place, _ in KINDS.values()]


def library_folders(folder):
    return [folder / place / libraries for place, libraries in KINDS.values()]


def release_name():
    text = pathlib.Path("/etc/os-release").read_text()
    match = re.search(r"^UBUNTU_CODENAME=(\w+)", text, re.M)
    if not match:
        raise SystemExit("This is not Ubuntu, so pass --release, such as noble.")
    return match[1]


def download(url):
    with urllib.request.urlopen(url, timeout=60) as reply:
        return reply.read()


def read_index(text):
    """Turn a Packages file into {name: fields}."""
    packages = {}
    for block in text.split("\n\n"):
        fields = dict(re.findall(r"^([\w-]+): (.*)$", block, re.M))
        if "Package" in fields:
            packages[fields["Package"]] = fields
    return packages


@functools.cache
def index_on(date, pocket, kind):
    """The packages in one part of the archive that matter here, on a date."""
    url = f"{ARCHIVE}/{date:%Y%m%d}T000000Z/dists/{pocket}/main/binary-{kind}/Packages.xz"
    try:
        packages = read_index(lzma.decompress(download(url)).decode())
    except urllib.error.HTTPError as error:
        if error.code != 404:
            raise
        return {}
    return {name: about for name, about in packages.items() if name.startswith((MESA, "lib", "zlib"))}


def package_on(name, date, release, kind="amd64"):
    """Updates come before the first release, which is only read if it is needed."""
    for pocket in [f"{release}-updates", release]:
        packages = index_on(date, pocket, kind)
        if name in packages:
            return packages[name]
    raise SystemExit(f"Ubuntu {release} had no {name} on {date}.")


def llvm_package(mesa):
    """Some drivers need one exact LLVM, so it is fetched as well."""
    match = re.search(r"\blibllvm[\w.]+", mesa["Depends"])
    return match and match[0]


def unpack(package, date, folder):
    data = download(f"{ARCHIVE}/{date:%Y%m%d}T000000Z/{package['Filename']}")
    if hashlib.sha256(data).hexdigest() != package["SHA256"]:
        raise SystemExit(f"{package['Filename']} does not match its checksum.")
    with tempfile.NamedTemporaryFile(suffix=".deb") as file:
        file.write(data)
        file.flush()
        subprocess.run(["dpkg-deb", "-x", file.name, folder], check=True)


def point_to_folder(folder, libraries):
    """Make each driver's description name the library in this folder, not the system's."""
    for path in (folder / DRIVERS).glob("*.json"):
        about = json.loads(path.read_text())
        name = pathlib.Path(about["ICD"]["library_path"]).name
        about["ICD"]["library_path"] = f"../../../../{libraries}/{name}"
        path.write_text(json.dumps(about, indent=4) + "\n")


def fetch_kind(date, release, folder, kind):
    """Unpack the 64-bit or the 32-bit drivers of a date into a new folder."""
    mesa = package_on(MESA, date, release, kind)
    folder.parent.mkdir(parents=True, exist_ok=True)
    # Unpacked under another name first, so a stopped download never looks complete.
    with tempfile.TemporaryDirectory(dir=folder.parent, prefix=".part") as half_done:
        part = pathlib.Path(half_done) / "mesa"
        for name in filter(None, [MESA, llvm_package(mesa)]):
            unpack(package_on(name, date, release, kind), date, part)
        point_to_folder(part, KINDS[kind][1])
        part.rename(folder)


def fetch(date, release, versions, kinds=("amd64",)):
    """Unpack the Mesa of a date into versions/VERSION and return that folder."""
    version = package_on(MESA, date, release)["Version"]
    folder = pathlib.Path(versions) / version
    for kind in kinds:
        place = folder / KINDS[kind][0]
        if not place.exists():
            fetch_kind(date, release, place, kind)
            add_missing(folder, date, release, kind)
    return folder


def needed_packages(package):
    """The names in a package's Depends line, without versions. Takes the first of a|b."""
    parts = package.get("Depends", "").split(",")
    return [re.split(r"[ (:|]", part.strip())[0] for part in parts if part.strip()]


def libraries_in(folder):
    return {path.name: path for path in folder.rglob("*.so*") if path.exists()}


def add_missing(folder, date, release, kind):
    """Add libraries from that date that the system doesn't have, or no longer has.

    Only the missing files are copied. Whole packages would also replace libraries of the
    system, and the game should keep using those.
    """
    target = folder / KINDS[kind][0] / KINDS[kind][1]
    mesa = package_on(MESA, date, release, kind)
    names = [name for name in [llvm_package(mesa), *needed_packages(mesa)] if name]
    done = set()
    while names and missing_libraries(folder):
        name = names.pop(0)
        if name in done or not name.startswith(("lib", "zlib")):
            continue
        done.add(name)
        package = package_on(name, date, release, kind)
        with tempfile.TemporaryDirectory() as unpacked:
            unpack(package, date, unpacked)
            found = libraries_in(pathlib.Path(unpacked))
            # One library of a package can need another one from the same package.
            while wanted := missing_libraries(folder).keys() & found.keys():
                for library in wanted:
                    shutil.copy(found.pop(library), target / library)
        names += needed_packages(package)


def updates_between(start, end, version_on):
    """List the first known date of every version from start to end.

    Looks at both ends, and only looks between them when they differ. A version that came
    and went between two dates with the same version is missed, which Ubuntu avoids by
    only ever moving forward.
    """
    found = {version_on(start): start}

    def look(early, late):
        if version_on(early) == version_on(late):
            return
        if (late - early).days == 1:
            found[version_on(late)] = late
            return
        middle = early + (late - early) // 2
        look(early, middle)
        look(middle, late)

    look(start, end)
    return found


def fetch_all(start, end, release, versions, kinds):
    """Unpack every Mesa that Ubuntu had between two dates."""
    def version_on(date):
        return package_on(MESA, date, release)["Version"]

    for date in updates_between(start, end, version_on).values():
        yield fetch(date, release, versions, kinds)


def missing_libraries(folder):
    """Find libraries that neither this folder nor the system has.

    Returns them with the drivers that need them, like {"libLLVM.so.19.1": ["lvp"]}.
    """
    folders = library_folders(pathlib.Path(folder).resolve())
    settings = os.environ | {"LD_LIBRARY_PATH": ":".join(map(str, folders))}
    missing = {}
    for libraries in folders:
        for driver in sorted(libraries.glob("libvulkan_*.so")):
            found = subprocess.run(["ldd", driver], capture_output=True, text=True, env=settings)
            for name in re.findall(r"^\s*(\S+) => not found", found.stdout, re.M):
                missing.setdefault(name, []).append(driver.stem.removeprefix("libvulkan_"))
    return missing
