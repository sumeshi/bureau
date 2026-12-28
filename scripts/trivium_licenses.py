"""Resolve Trivium's Ubuntu notices and check the result offline against the ISO."""

from hashlib import sha256
import re
import tarfile

CREDITS = "opt/bureau/trivium/THIRD_PARTY_LICENSES.txt"
MATERIAL = "notices/trivium-common-licenses.txt"
REQUIRED = {CREDITS, "materials/" + MATERIAL}
VERSION = "12ubuntu4.7"
SOURCE = f"https://launchpad.net/ubuntu/+archive/primary/+sourcefiles/base-files/{VERSION}/base-files_{VERSION}.tar.xz"
# Checksums-Sha256 in Ubuntu's base-files_12ubuntu4.7.dsc.
SOURCE_SHA256 = "000a3d5f46f1e1cc5379a8cb1b6461cff55f150b4847576d4f1f6e4ad628fdce"
PREFIX = "/usr/share/common-licenses/"
# Debian's base-files.links supplies the three unversioned names.
LINKS = {"GFDL": "GFDL-1.3", "GPL": "GPL-3", "LGPL": "LGPL-3"}
NAMES = {"Apache-2.0", "Artistic", "CC0-1.0", "GFDL-1.2", "GFDL-1.3", "GPL-1", "GPL-2",
         "GPL-3", "LGPL-2", "LGPL-2.1", "LGPL-3", "MPL-1.1", "MPL-2.0", *LINKS}
# Digest of the sorted, labelled texts from the source above, excluding the ISO-specific index.
TEXTS_SHA256 = "5c28f320e84cf172e73f63ea3eafe36a1d64bc9d48c543be291b4fbd029b1768"

# Corrections to file references only, scoped to the upstream and its License paragraph.
# In particular, both paragraphs referring to GPL-2.1 explicitly name the Lesser GPL.
REFERENCES = {
    ("pango", "GPL-2+", "GPL-2.0"): ("GPL-2",),
    ("pango", "GPL-3.0+", "GPL-3.0"): ("GPL-3",),
    ("GNU Gzip", "GFDL-1.3+-no-invariant", "GFDL-3"): ("GFDL-1.3",),
    ("kbd", "GPL-any", "GPL-*"): ("GPL-1", "GPL-2", "GPL-3"),
    ("gcab", "LGPL-2.0+", "LGPL-2.0"): ("LGPL-2",),
    ("qdbm", "LGPL-2.1+", "GPL-2.1"): ("LGPL-2.1",),
    ("open-vm-tools", "LGPL-2.1", "GPL-2.1"): ("LGPL-2.1",),
}


def verify_project(trivium, source):
    """Check the license and dependency inputs recorded by Trivium's own notice generator."""
    credits = (trivium / "THIRD_PARTY_LICENSES.txt").read_bytes()
    header, _, rest = credits.partition(b"\nBody SHA256: ")
    expected, _, body = rest.partition(b"\n")
    if not body or sha256(body).hexdigest().encode() != expected:
        raise ValueError("Trivium notice body checksum mismatch")
    pins = dict(re.findall(r"^([\w./-]+) SHA256: ([a-f0-9]{64})$", header.decode(), re.M))
    if not {"Cargo.lock", "package-lock.json", "scripts/third_party_licenses.py"} <= pins.keys():
        raise ValueError("Incomplete Trivium notice header")
    pins["LICENSE"] = sha256((trivium / "LICENSE").read_bytes()).hexdigest()
    with tarfile.open(source, "r|gz") as archive:
        for item in archive:
            name = item.name.partition("/")[2]
            if name in pins:
                if not item.isfile() or sha256(archive.extractfile(item).read()).hexdigest() != pins[name]:
                    raise ValueError(f"Trivium notice and source disagree for {name}")
                del pins[name]
    if pins:
        raise ValueError(f"Missing Trivium notice inputs: {sorted(pins)}")
    print("Trivium: verified original license, notice body and dependency inputs against project sources")


def index(credits):
    """Keep the original credits intact. Explain each exceptional path in the supplement."""
    lines = credits.decode().splitlines()
    versions = [s for s in lines if s.startswith("base-files ")]
    if versions != [f"base-files {VERSION}: https://launchpad.net/ubuntu/+source/base-files/{VERSION}"]:
        raise ValueError("Check the Ubuntu base-files version in Trivium credits")
    upstream = license_id = ""
    count, used, rows = 0, set(), []
    for number, line in enumerate(lines, 1):
        if line.startswith("--- "):
            upstream = license_id = ""
        elif line.startswith("Upstream-Name:"):
            upstream = line.partition(":")[2].strip()
            license_id = ""
        elif line.startswith("License:"):
            license_id = line.partition(":")[2].strip()
        elif not line.strip():
            license_id = ""
        if PREFIX not in line:
            continue
        for token in re.findall(PREFIX + r"(\S+)", line):
            name = token.rstrip(".,;'\"”’`)")
            count += 1
            if name in NAMES:
                used.add(name)
                continue
            targets = REFERENCES.get((upstream, license_id, name))
            if not targets:
                raise ValueError(f"Unresolved Trivium reference {name!r} at {CREDITS}:{number} "
                                 f"({upstream}, {license_id})")
            used.update(targets)
            rows.append(f"{number}\t{upstream}\t{license_id}\t{name}\t{', '.join(targets)}")
    if used != NAMES:
        raise ValueError(f"Unexpected Trivium license coverage: {sorted(used ^ NAMES)}")
    print(f"Trivium: {count} file references, {len(rows)} contextual mappings, {len(used)} license paths")
    return "\n".join([
        "Trivium common license texts", f"Original notices: /{CREDITS}", f"SHA-256: {sha256(credits).hexdigest()}",
        f"Ubuntu source: {SOURCE}", f"SHA-256: {SOURCE_SHA256}", "",
        f"File references under {PREFIX} resolved from the original license declarations.",
        "Line\tUpstream\tLicense\tOriginal reference\tIncluded texts", *rows, "",
    ]).encode()


def texts(source):
    """Read the pinned source tarball without installing it or using the runner's licenses."""
    with tarfile.open(source, "r:*") as archive:
        body = bytearray()
        for name in sorted(NAMES):
            item = archive.getmember(f"base-files-{VERSION}/licenses/{LINKS.get(name, name)}")
            if not item.isfile() or not item.size:
                raise ValueError(f"Missing Ubuntu license text for {name}")
            body.extend(f"\n===== {PREFIX}{name} =====\n\n".encode() + archive.extractfile(item).read() + b"\n")
    if sha256(body).hexdigest() != TEXTS_SHA256:
        raise ValueError("Trivium license texts do not match the Ubuntu source")
    return body


def verify(root, materials):
    """Reject stale or incomplete draft files, including those reused from old ZIPs."""
    header = index((root / CREDITS).read_bytes())
    bundle = (materials / MATERIAL).read_bytes()
    if not bundle.startswith(header) or sha256(bundle[len(header):]).hexdigest() != TEXTS_SHA256:
        raise ValueError(f"Stale or incomplete Trivium supplement: {MATERIAL}")
