"""Get old Mesa versions from Ubuntu's snapshot archive, without installing them."""
import hashlib
import json
import lzma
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


def packages_on(date, release):
    """The packages Ubuntu offered on a date. Updates win over the first release."""
    packages = {}
    for pocket in [release, f"{release}-updates"]:
        url = f"{ARCHIVE}/{date:%Y%m%d}T000000Z/dists/{pocket}/main/binary-amd64/Packages.xz"
        try:
            packages |= read_index(lzma.decompress(download(url)).decode())
        except urllib.error.HTTPError as error:
            if error.code != 404:
                raise
    if MESA not in packages:
        raise SystemExit(f"Ubuntu {release} had no {MESA} on {date}.")
    return packages


def llvm_package(mesa):
    """Mesa's software driver needs one exact LLVM, so it is fetched as well."""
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
    packages = packages_on(date, release)
    mesa = packages[MESA]
    folder = pathlib.Path(versions) / mesa["Version"]
    if folder.exists():
        return folder
    folder.parent.mkdir(parents=True, exist_ok=True)
    # Unpacked under another name first, so a stopped download never looks complete.
    with tempfile.TemporaryDirectory(dir=folder.parent) as half_done:
        part = pathlib.Path(half_done) / "mesa"
        for name in filter(None, [MESA, llvm_package(mesa)]):
            unpack(packages[name], date, part)
        point_to_folder(part)
        part.rename(folder)
    return folder
