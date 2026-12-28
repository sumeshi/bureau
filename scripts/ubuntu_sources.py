"""Match the actual Trivium AppImage to Ubuntu source versions without mounting it."""

from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import gzip
import re
import subprocess
from urllib.parse import unquote

from . import collect_inputs as inputs
from . import redistribution as audit

CONTENTS = "https://archive.ubuntu.com/ubuntu/dists/jammy/Contents-amd64.gz"


def libraries(image):
    # AppImage runtimes can themselves contain the magic. Check the SquashFS version.
    with image.open("rb") as file:
        header = file.read(4 * 1024**2)
    offset, = (m.start() for m in re.finditer(b"hsqs", header)
               if header[m.start()+28:m.start()+32] == b"\x04\x00\x00\x00")
    listing = subprocess.check_output(["unsquashfs", "-lln", "-o", str(offset), image], text=True)
    # The two WebKit helper executables are Ubuntu ELF inputs too.
    return re.findall(r"^-.*?squashfs-root/(usr/lib/.*?(?:\.so(?:\.[0-9.]+)?|WebKit(?:Network|Web)Process))$",
                      listing, re.M)


def mapping(paths, credits, contents):
    # Contents identifies the binary package, the shipped credit identifies the source version.
    packages = {}
    for binary, package, version in re.findall(
            r"^([\w.+-]+)(?::amd64)? [^ ]+: https://launchpad.net/ubuntu/\+source/([^/\s]+)/(\S+)$",
            credits, re.M):
        packages[binary] = unquote(package), unquote(version)
    names = {path.rsplit("/", 1)[-1] for path in paths}
    names.update(re.sub(r"(\.so\.\d+)\.\d+\.\d+$", r"\1", name) for name in names.copy())
    matches = defaultdict(set)
    for line in contents:
        if ".so" not in line and "WebKit" not in line:
            continue
        file, owners = line.rstrip().rsplit(None, 1)
        key = file.rsplit("/", 1)[-1]
        if key in names:
            matches[key].update(b for entry in owners.split(",")
                                if (b := entry.rsplit("/", 1)[-1]) in packages)
    for path in sorted(paths):
        name = path.rsplit("/", 1)[-1]
        # Patch-level SONAME filenames change in jammy-updates. Use the packaged ABI link.
        candidates = matches[name] or matches[re.sub(r"(\.so\.\d+)\.\d+\.\d+$", r"\1", name)]
        if len(candidates) != 1:
            raise ValueError(f"Ambiguous Ubuntu library mapping for {path}: {sorted(candidates)}")
        binary, = candidates
        yield (path, binary, *packages[binary])


def source_index(work, package, version):
    if not re.fullmatch("[A-Za-z0-9.+~-]+", package) or not re.fullmatch("[A-Za-z0-9.+:~-]+", version):
        raise ValueError(f"Invalid Ubuntu package name or version: {package}")
    basename = f"{package}_{version.split(':')[-1]}.dsc"
    base = f"https://launchpad.net/ubuntu/+archive/primary/+sourcefiles/{package}/{version}/"
    spec = work / basename
    inputs.download(spec, base + basename)
    text = spec.read_text()
    if f"Source: {package}\n" not in text or f"Version: {version}\n" not in text:
        raise ValueError(f"Mismatched Ubuntu source description for {package}")
    sums = text.split("Checksums-Sha256:\n", 1)[-1]
    rows = re.findall(r"^ ([a-f0-9]{64}) \d+ ([A-Za-z0-9.+_~-]+)$", sums, re.M)
    if not rows or "Checksums-Sha256:\n" not in text:
        raise ValueError(f"No source checksums in {basename}")
    return {f"{package}/{file}": (base + file, sha) for sha, file in rows + [(audit.digest(spec), basename)]}


def build(target, trivium, work):
    image, = trivium.glob("*.AppImage")
    paths = libraries(image)
    if not paths:
        raise ValueError("Empty Trivium library inventory")
    index = work / "Contents.gz"
    inputs.download(index, CONTENTS)
    with gzip.open(index, "rt", errors="replace") as contents:
        rows = list(mapping(paths, (trivium / "THIRD_PARTY_LICENSES.txt").read_text(), contents))
    packages = sorted({(pkg, version) for _, _, pkg, version in rows})
    origins = {}
    with ThreadPoolExecutor(max_workers=5) as workers:
        for group in workers.map(lambda pair: source_index(work, *pair), packages):
            origins.update(group)
    files, evidence = inputs.gather(work, origins)
    prefix = "trivium-libraries"
    entries = {f"{prefix}/sources/ubuntu/{key}": path for key, path in files.items()}
    entries[f"{prefix}/evidence/ubuntu/downloads.tsv"] = evidence
    entries[f"{prefix}/evidence/ubuntu/libraries.tsv"] = (
        f"# {CONTENTS} sha256={audit.digest(index)}\n"
        "appimage_file\tbinary\tsource\tversion\n" + "".join("\t".join(row) + "\n" for row in rows)).encode()
    inputs.tarball(target, entries)
