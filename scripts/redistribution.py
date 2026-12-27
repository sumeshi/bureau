"""Inventory an actual Bureau image and verify its redistribution review offline."""

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tarfile
import tempfile
import tomllib
from pathlib import Path

MANIFESTS = Path(__file__).resolve().parents[1] / "manifests"
ASSETS = (
    "usr/share/backgrounds/bureau.png",
    "usr/share/icons/Bureau",
    "usr/share/icons/hicolor/scalable/apps/sipdep-bureau-logo.svg",
    "usr/share/themes/Bureau",
    "etc/xdg/fastfetch",
    "opt/bureau/vscodium/resources/app/extensions/theme-bureau",
)
TOOLS = "tools.lock.toml"
EZTOOLS = "eztools.lock.toml"
# Bureau requires source for these families even if an alternative might be available.
SOURCE_TERMS = re.compile(r"GPL|GFDL|MPL|EPL|CDDL|CPL|EUPL|OSL|IPL|GNU |Mozilla Public", re.I)


def digest(path, algorithm="sha256"):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, algorithm).hexdigest()


def packages(root, pkglist):
    """Include dependencies from the installed database, even when omitted from the profile."""
    result = {}
    for desc in (root / "var/lib/pacman/local").glob("*/desc"):
        fields = {}
        for block in desc.read_text().strip().split("\n\n"):
            key, *values = block.splitlines()
            fields[key] = values
        name, = fields["%NAME%"]
        version, = fields["%VERSION%"]
        if name in result:
            raise ValueError(f"Duplicate installed package {name}")
        result[name] = {
            "version": version,
            "base": fields.get("%BASE%", [name])[0],
            "url": fields.get("%URL%", [""])[0],
            "declared": fields.get("%LICENSE%", []),
        }
    installed = sorted(f"{name} {info['version']}" for name, info in result.items())
    if not installed or installed != sorted(pkglist.splitlines()):
        raise ValueError("ISO package list and installed pacman database disagree or are empty")
    return {f"arch/{name}": info for name, info in result.items()}


def components(root, pkglist):
    entries = packages(root, pkglist)
    entries["image"] = {"scope": "Boot media, profile, integration and all remaining files"}
    for asset in ASSETS:
        if not (root / asset).exists():
            raise ValueError(f"Missing asset {asset}")
        entries[f"asset/{asset}"] = {"path": asset}

    bureau = root / "opt/bureau"
    tools = tomllib.loads((bureau / TOOLS).read_text())
    ez = tomllib.loads((bureau / EZTOOLS).read_text())
    if {p.name for p in bureau.iterdir()} != {*tools, "eztools", TOOLS, EZTOOLS}:
        raise ValueError("Unaccounted or missing tool in /opt/bureau")
    for name, spec in tools.items():
        if not (bureau / name).is_dir() or (bureau / name).is_symlink():
            raise ValueError(f"Missing tool directory {name}")
        entries[f"tool/{name}"] = spec
    for app in (bureau / "eztools").iterdir():
        entries[f"eztools/app/{app.name}"] = {"path": app.relative_to(root).as_posix()}
    for plugin in (bureau / "eztools/RECmd/Plugins").glob("*.dll"):
        entries[f"eztools/plugin/{plugin.name}"] = {"path": plugin.relative_to(root).as_posix()}
    for name, source in ez["source"].items():
        entries[f"eztools/source/{name}"] = source
    installed = (root / "usr/share/licenses/eztools/packages.tsv").read_text().splitlines()[1:]
    if sorted(line.replace("\t", "/") for line in installed) != sorted(ez["runtime"]):
        raise ValueError("Installed EZ Tools dependencies disagree with their lock")
    for name, sha in ez["runtime"].items():
        entries[f"nuget/{name}"] = {"sha256": sha}
    return entries


def inventory(iso, policy=None):
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        sfs, root = work / "root.sfs", work / "root"
        subprocess.run([
            "xorriso", "-osirrox", "on", "-indev", iso,
            "-extract", "/bureau/x86_64/airootfs.sfs", sfs,
            "-extract", "/bureau/x86_64/airootfs.sha512", work / "sha512",
            "-extract", "/bureau/pkglist.x86_64.txt", work / "packages",
        ], check=True, stdout=sys.stderr)
        if digest(sfs, "sha512") != (work / "sha512").read_text().partition(" ")[0]:
            raise ValueError("Invalid root filesystem checksum")
        subprocess.run([
            "unsquashfs", "-no-progress", "-processors", "3", "-d", root, sfs,
            "var/lib/pacman/local", "usr/share/licenses", "usr/share/doc", "opt/bureau", "usr/local",
            *(asset for asset in ASSETS if not asset.startswith("opt/bureau/")),
        ], check=True, stdout=sys.stderr)
        entries = components(root, (work / "packages").read_text())
        files = {}
        for path in root.rglob("*"):
            name = path.relative_to(root).as_posix()
            if not name.startswith("var/") and not path.is_symlink() and path.is_file() and path.stat().st_size:
                files[name] = digest(path)
        report = {"image_sha256": digest(iso), "components": entries, "files": files}
        if policy is not None:
            check(report, policy, iso.parent / "materials", root)
        return report


def review_text(value):
    return isinstance(value, str) and value.strip().lower() not in (
        "", "unknown", "none", "noassertion", "tbd", "todo", "n/a"
    ) and not value.startswith("<")


def verify_source(path, members):
    # Scan each shared archive once, without extracting files or following links.
    found = set()
    with tarfile.open(path, "r|*") as archive:
        for item in archive:
            if item.name in members:
                if item.name in found or not item.isfile() or not item.size:
                    raise ValueError(f"Invalid or ambiguous source member {item.name} in {path}")
                found.add(item.name)
    if found != members:
        raise ValueError(f"Missing source members in {path}")


def check(report, policy, materials, root):
    entries, reviews = report["components"], policy["review"]
    missing = entries.keys() - reviews.keys()
    if missing:
        raise ValueError(f"{len(missing)} unreviewed components including {', '.join(sorted(missing)[:5])}")
    if not entries or entries.keys() != reviews.keys() or policy["image_sha256"] != report["image_sha256"]:
        raise ValueError("Review does not match this exact ISO and component set")
    for lock in (TOOLS, EZTOOLS):
        if report["files"][f"opt/bureau/{lock}"] != digest(MANIFESTS / lock):
            raise ValueError(f"Stale {lock} in ISO")

    # Sidecars are part of the distribution. Reject extras, links and stale or empty files.
    sidecars = {}
    if materials.is_symlink() or (materials.exists() and not materials.is_dir()):
        raise ValueError("Invalid materials directory")
    for path in materials.rglob("*"):
        if path.is_symlink():
            raise ValueError(f"Materials cannot include symlinks at {path}")
        if path.is_dir():
            continue
        if not path.is_file() or not path.stat().st_size:
            raise ValueError(f"Invalid material {path}")
        sidecars["materials/" + path.relative_to(materials).as_posix()] = digest(path)
    if sidecars != policy["materials"]:
        raise ValueError("Missing, unlisted or changed redistribution materials")

    notices, sources = set(), {}
    for name, entry in entries.items():
        review = reviews[name]
        for key in ("license", "basis"):
            if not review_text(review.get(key)):
                raise ValueError(f"Missing {key} for {name}")
        paths, archives = review.get("notices"), review.get("sources", {})
        if not isinstance(paths, list) or not paths or not isinstance(archives, dict):
            raise ValueError(f"Invalid notice or source records for {name}")
        for file in [*paths, *archives]:
            if file not in sidecars and file not in report["files"]:
                raise ValueError(f"Missing material {file} for {name}")
        notices.update(paths)
        terms = " ".join([review["license"], *entry.get("declared", [])])
        if "sources" in review and "source_exemption" in review:
            raise ValueError(f"Conflicting source records for {name}")
        if not archives and (SOURCE_TERMS.search(terms) or not review_text(review.get("source_exemption"))):
            raise ValueError(f"Missing corresponding source for {name}")
        for file, member in archives.items():
            if not review_text(member) or Path(member).is_absolute() or ".." in Path(member).parts:
                raise ValueError(f"Invalid source member in {file}")
            sources.setdefault(file, set()).add(member)
    if notices & sources.keys() or sidecars.keys() - notices - sources.keys():
        raise ValueError("Ambiguous or unreferenced distribution materials")
    for file, members in sources.items():
        verify_source((materials.parent if file in sidecars else root) / file, members)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["inventory", "release-check"])
    parser.add_argument("iso", type=Path)
    args = parser.parse_args()
    if not args.iso.is_file():
        parser.error("Set ISO to a private Bureau image")
    if args.action == "inventory":
        report = inventory(args.iso.resolve())
        print(json.dumps(report, sort_keys=True, indent=2))
    else:
        policy = tomllib.loads((MANIFESTS / "redistribution.toml").read_text())
        inventory(args.iso.resolve(), policy)
        print("Review records and file digests match. Human verification is required. Nothing was published.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, tarfile.TarError, subprocess.CalledProcessError) as error:
        sys.exit(f"Redistribution check failed: {error}")
