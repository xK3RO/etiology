"""Get old Mesa versions from Ubuntu's snapshot archive, without installing them."""
import functools
import hashlib
import json
import lzma
import os
import pathlib
import re
import subprocess
import tempfile
import urllib.error
import urllib.request

ARCHIVE = "https://snapshot.ubuntu.com/ubuntu"
MESA = "mesa-vulkan-drivers"
LIBRARIES = "usr/lib/x86_64-linux-gnu"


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
def index_on(date, pocket):
    """The packages in one part of the archive that matter here, on a date."""
    url = f"{ARCHIVE}/{date:%Y%m%d}T000000Z/dists/{pocket}/main/binary-amd64/Packages.xz"
    try:
        packages = read_index(lzma.decompress(download(url)).decode())
    except urllib.error.HTTPError as error:
        if error.code != 404:
            raise
        return {}
    return {name: about for name, about in packages.items() if name.startswith((MESA, "libllvm"))}


def package_on(name, date, release):
    """Updates come before the first release, which is only read if it is needed."""
    for pocket in [f"{release}-updates", release]:
        if name in index_on(date, pocket):
            return index_on(date, pocket)[name]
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


def point_to_folder(folder):
    """Make each driver's description name the library in this folder, not the system's."""
    for path in (folder / "usr/share/vulkan/icd.d").glob("*.json"):
        about = json.loads(path.read_text())
        name = pathlib.Path(about["ICD"]["library_path"]).name
        about["ICD"]["library_path"] = f"../../../../{LIBRARIES}/{name}"
        path.write_text(json.dumps(about, indent=4) + "\n")


def fetch(date, release, versions):
    """Unpack the Mesa of a date into versions/VERSION and return that folder."""
    mesa = package_on(MESA, date, release)
    folder = pathlib.Path(versions) / mesa["Version"]
    if folder.exists():
        return folder
    folder.parent.mkdir(parents=True, exist_ok=True)
    # Unpacked under another name first, so a stopped download never looks complete.
    with tempfile.TemporaryDirectory(dir=folder.parent) as half_done:
        part = pathlib.Path(half_done) / "mesa"
        for name in filter(None, [MESA, llvm_package(mesa)]):
            unpack(package_on(name, date, release), date, part)
        point_to_folder(part)
        part.rename(folder)
    return folder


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


def fetch_all(start, end, release, versions):
    """Unpack every Mesa that Ubuntu had between two dates."""
    def version_on(date):
        return package_on(MESA, date, release)["Version"]

    for date in updates_between(start, end, version_on).values():
        yield fetch(date, release, versions)


def missing_libraries(folder):
    """Find libraries that neither this folder nor the system has.

    Returns them with the drivers that need them, like {"libLLVM.so.19.1": ["lvp"]}.
    """
    libraries = pathlib.Path(folder).resolve() / LIBRARIES
    missing = {}
    for driver in sorted(libraries.glob("libvulkan_*.so")):
        found = subprocess.run(["ldd", driver], capture_output=True, text=True,
                               env=os.environ | {"LD_LIBRARY_PATH": str(libraries)}).stdout
        for name in re.findall(r"^\s*(\S+) => not found", found, re.M):
            missing.setdefault(name, []).append(driver.stem.removeprefix("libvulkan_"))
    return missing
