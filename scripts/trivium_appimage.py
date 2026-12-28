"""Inspect Trivium's bundled Ubuntu inputs without mounting or running the AppImage."""

import hashlib
import re
import subprocess
import tarfile
from urllib.parse import unquote

MATERIAL = "tools/trivium-libraries.tar"
PREFIX = "trivium-libraries"
# These are covered by the Trivium source, AppRun and linuxdeploy records.
APPLICATION = {
    "AppRun", "AppRun.wrapped", "apprun-hooks/linuxdeploy-plugin-gtk.sh", "Trivium.png",
    "usr/bin/trivium-desktop", "usr/lib/Trivium/LICENSE", "usr/lib/Trivium/THIRD_PARTY_LICENSES.txt",
    "usr/share/applications/Trivium.desktop", "usr/share/icons/hicolor/512x512/apps/trivium-desktop.png",
}
# The generators and their inputs are included in the mapped Ubuntu sources.
GENERATED = {
    "usr/lib/gdk-pixbuf-2.0/2.10.0/loaders.cache": "gdk-pixbuf",
    "usr/lib/gio/modules/giomodule.cache": "glib2.0",
    "usr/lib/gtk-3.0/3.0.0/immodules.cache": "gtk+3.0",
    "usr/share/glib-2.0/schemas/gschemas.compiled": "glib2.0",
}


def inputs(trivium):
    image, = trivium.glob("*.AppImage")
    # The runtime can contain the SquashFS magic too. Check the version.
    with image.open("rb") as file:
        header = file.read(4 * 1024**2)
    offset, = (m.start() for m in re.finditer(b"hsqs", header)
               if header[m.start()+28:m.start()+32] == b"\x04\x00\x00\x00")
    for name in ("LICENSE", "THIRD_PARTY_LICENSES.txt"):
        data = subprocess.check_output(["unsquashfs", "-o", str(offset), "-cat", image, f"usr/lib/Trivium/{name}"])
        if data != (trivium / name).read_bytes():
            raise ValueError(f"Trivium AppImage and external {name} differ")
    listing = subprocess.check_output(["unsquashfs", "-lln", "-o", str(offset), image], text=True)
    files = set(re.findall(r"^-.*?squashfs-root/(.+)$", listing, re.M))
    # Include static libraries, introspection data and schemas as well as ELF files.
    paths = files - APPLICATION - GENERATED.keys()
    paths = {p for p in paths if not re.fullmatch(r"usr/share/doc/[^/]+/copyright", p)}
    if not paths or not APPLICATION <= files or not GENERATED.keys() <= files:
        raise ValueError("Unexpected Trivium AppImage layout")
    return paths


def packages(credits):
    result = {}
    for binary, package, version in re.findall(
            r"^([\w.+-]+)(?::amd64)? [^ ]+: https://launchpad.net/ubuntu/\+source/([^/\s]+)/(\S+)$",
            credits, re.M):
        pair = unquote(package), unquote(version)
        if result.setdefault(binary, pair) != pair:
            raise ValueError(f"Conflicting Ubuntu source versions for {binary}")
    return result


def verify(root, materials):
    """Recheck the inventory even for previously uploaded ZIPs."""
    trivium = root / "opt/bureau/trivium"
    remaining = inputs(trivium)
    credits = packages((trivium / "THIRD_PARTY_LICENSES.txt").read_text())
    sources = set()
    with tarfile.open(materials / MATERIAL, "r:") as archive:
        files = {m.name for m in archive if m.isfile() and m.size}
        table = f"{PREFIX}/evidence/ubuntu/libraries.tsv"
        if not {table, f"{PREFIX}/RELINK.md"} <= files:
            raise ValueError("Trivium requires the Ubuntu file map and replacement instructions")
        lines = archive.extractfile(table).read().decode().splitlines()
        if len(lines) < 3 or lines[1] != "appimage_file\tbinary\tsource\tversion":
            raise ValueError("Invalid Trivium Ubuntu map")
        for line in lines[2:]:
            path, binary, source, version = line.split("\t")
            if path not in remaining or credits.get(binary) != (source, version):
                raise ValueError(f"Unexpected Trivium Ubuntu record for {path}")
            remaining.remove(path)
            sources.add((source, version))
        if remaining:
            raise ValueError(f"Unmapped Trivium inputs: {sorted(remaining)[:5]}")
        if not set(GENERATED.values()) <= {source for source, _ in sources}:
            raise ValueError("Missing sources for Trivium cache generators")
        for source, version in sources:
            folder = f"{PREFIX}/sources/ubuntu/{source}/"
            dsc = folder + f"{source}_{version.split(':')[-1]}.dsc"
            if dsc not in files:
                raise ValueError(f"Missing Ubuntu source description {dsc}")
            spec = archive.extractfile(dsc).read().decode()
            sums = spec.partition("Checksums-Sha256:\n")[2]
            members = re.findall(r"^ ([a-f0-9]{64}) \d+ (\S+)$", sums, re.M)
            if not members or f"Source: {source}\n" not in spec or f"Version: {version}\n" not in spec:
                raise ValueError(f"Invalid Ubuntu source description {dsc}")
            for expected, name in members:
                if folder + name not in files:
                    raise ValueError(f"Missing Trivium dependency source: {name}")
                with archive.extractfile(folder + name) as stream:
                    if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                        raise ValueError(f"Changed Trivium dependency source: {name}")
    print(f"Trivium: verified {len(sources)} Ubuntu sources against the AppImage and its credits")
