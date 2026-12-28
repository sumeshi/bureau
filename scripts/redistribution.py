"""Inventory an actual Bureau image and verify its redistribution review offline."""

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import zipfile
from collections import defaultdict
from pathlib import Path

if __package__:
    from . import materials as zips
    from . import trivium_appimage, trivium_licenses
else:
    import materials as zips
    import trivium_appimage
    import trivium_licenses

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
SOURCE_TERMS = re.compile(r"GPL|GFDL|MPL|EPL|CDDL|CPL|EUPL|OSL|IPL|GNU |Mozilla Public|Sleepycat", re.I)
# Arch ships package-specific texts for these licenses instead of one common text.
PACKAGE_TERMS = {
    "0BSD", "BSD-2-Clause", "BSD-3-Clause", "HPND-sell-variant", "ISC", "MIT",
    "MIT-open-group", "X11", "X11-distribute-modifications-variant", "Zlib",
}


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
        mtree = desc.with_name("mtree")
        if mtree.is_file() and not mtree.is_symlink() and mtree.stat().st_size:
            result[name]["mtree_sha256"] = digest(mtree)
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


def inventory(iso, policy=None, *, keep_tools=None):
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
        report["arch_candidates"] = arch_candidates(report)
        if policy is not None:
            check(report, policy, iso.parent / "materials", root)
        if keep_tools is not None:
            (keep_tools / "opt").mkdir(parents=True)
            shutil.move(root / "opt/bureau", keep_tools / "opt/bureau")
        return report


def review_text(value):
    return isinstance(value, str) and value.strip().lower() not in (
        "", "unknown", "none", "noassertion", "tbd", "todo", "n/a"
    ) and not value.lstrip().startswith("<")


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


def arch_candidates(report):
    """Pin the package manifest, metadata and installed credits for reuse."""
    credits = defaultdict(dict)
    for path, sha in report["files"].items():
        match = re.match(r"usr/share/(licenses(?:/bureau)?|doc)/([^/]+)/", path)
        if not match:
            continue
        if match[1] == "doc" and not re.match(
            r"^(COPYING|LICEN[CS]E|NOTICE|COPYRIGHT)([._-]|$)", Path(path).name, re.I
        ):
            continue
        credits[match[2].lower()][path] = sha

    candidates = {}
    for name, entry in report["components"].items():
        terms = entry.get("declared", [])
        if not name.startswith("arch/") or not entry.get("mtree_sha256") or len(terms) != 1:
            continue
        term = terms[0]
        if term.startswith("LicenseRef-") or not re.fullmatch(r"[A-Za-z0-9.+-]+", term):
            continue
        files = credits[name.removeprefix("arch/").lower()].copy()
        common = f"usr/share/licenses/spdx/{term}.txt"
        if common in report["files"]:
            files[common] = report["files"][common]
        elif term not in PACKAGE_TERMS or not files:
            continue
        # Split packages can share additional notices under the source package name.
        files.update(credits[entry["base"].lower()])
        record = json.dumps([name, entry, files], sort_keys=True).encode()
        candidates[name] = {"pin": hashlib.sha256(record).hexdigest(), "notices": sorted(files)}
    return candidates


def arch_review_plan(report, policy):
    """Print only new or changed pins. Never generate a review decision."""
    existing = {name: pin for group in policy.get("arch_group", [])
                for name, pin in group["packages"].items()}
    groups = defaultdict(list)
    for name, candidate in sorted(report["arch_candidates"].items()):
        if name in policy["review"] or existing.get(name) == candidate["pin"]:
            continue
        entry = report["components"][name]
        groups[entry["declared"][0]].append((name, candidate["pin"], entry["version"]))
    yield "# Draft only. Review each group and replace stale pins before merging."
    for term, packages in sorted(groups.items()):
        yield ""
        yield "[[arch_group]]"
        yield f'license = {json.dumps(term)}'
        yield 'basis = "<review the packages, credits and redistribution terms>"'
        if not SOURCE_TERMS.search(term):
            yield 'source_exemption = "<document the exemption or remove this line and supply source>"'
        yield "[arch_group.packages]"
        for name, pin, version in packages:
            yield f'{json.dumps(name)} = "{pin}"  # {json.dumps(version)}'


def review_plan(report, previous, policy, folder):
    """Prioritize changes, including individually reviewed dependencies and notices."""
    yield f"Candidate SHA-256: {report['image_sha256']}"
    if report["image_sha256"] != policy["image_sha256"]:
        yield "The policy identifies a different ISO."
    entries = report["components"]
    groups = {k: v for g in policy.get("arch_group", []) for k, v in g["packages"].items()}
    candidates = arch_candidates(report)
    for name in sorted(entries.keys() | groups.keys() | policy["review"].keys()):
        if name not in entries:
            yield f"Remove stale review: {name}"
        elif name in groups and candidates.get(name, {}).get("pin") != groups[name]:
            yield f"Review changed Arch package: {name}"
        elif name not in groups and name not in policy["review"]:
            yield f"Review new component: {name}"

    if previous:
        for section in ("components", "files"):
            old, new = previous[section], report[section]
            for key in sorted(old.keys() | new.keys()):
                if old.get(key) != new.get(key):
                    change = "added" if key not in old else "removed" if key not in new else "changed"
                    yield f"{section} {change}: {key}"
    else:
        yield "No previous inventory supplied. Check all individual reviews."

    for name, sha in sorted(policy["materials"].items()):
        path = folder / name
        if not path.is_file() or path.is_symlink():
            yield f"Missing material: {name}"
        elif digest(path) != sha:
            yield f"Changed material: {name}"
    yield "Check the boot media, licenses, notices and source completeness before signing off."


def expand_reviews(report, policy, candidates):
    """Only previously reviewed package identities can use a shared decision."""
    reviews = dict(policy["review"])
    groups = policy.get("arch_group", [])
    if not isinstance(groups, list):
        raise ValueError("Arch review groups must be an array")
    fields = {"license", "basis", "notices", "source_exemption", "packages"}
    for group in groups:
        if (not isinstance(group, dict) or not isinstance(group.get("packages"), dict)
                or not group["packages"] or group.keys() - fields):
            raise ValueError("Invalid Arch review group")
        if not isinstance(group.get("notices", []), list):
            raise ValueError("Invalid Arch group notices")
        for name, pin in group["packages"].items():
            if name in reviews:
                raise ValueError(f"Duplicate review for {name}")
            candidate = candidates.get(name)
            if not candidate or candidate["pin"] != pin:
                raise ValueError(f"Stale or ineligible Arch review for {name}")
            entry = report["components"][name]
            if entry["declared"] != [group.get("license")]:
                raise ValueError(f"License mismatch for {name}")
            review = {"basis": group.get("basis"), "license": group["license"],
                      "notices": candidate["notices"] + group.get("notices", [])}
            if "source_exemption" in group:
                review["source_exemption"] = group["source_exemption"]
            else:
                base, version = entry["base"], entry["version"]
                archive = f"materials/arch/{base}-{version}.src.tar.gz"
                review["sources"] = {archive: f"{base}/PKGBUILD"}
            reviews[name] = review
    return reviews


def check(report, policy, materials, root):
    candidates = arch_candidates(report)
    entries, reviews = report["components"], expand_reviews(report, policy, candidates)
    missing = entries.keys() - reviews.keys()
    if missing:
        grouped = missing.intersection(candidates)
        terms = {entries[name]["declared"][0] for name in grouped}
        individual = sum(name.startswith("arch/") for name in missing - grouped)
        other = len(missing) - len(grouped) - individual
        raise ValueError(
            f"Still unreviewed: {len(grouped)} Arch packages eligible for {len(terms)} license groups, "
            f"{individual} other Arch packages, {other} non-Arch entries. "
            f"Run make arch-review ISO=... for draft groups. Examples: {', '.join(sorted(missing)[:5])}"
        )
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
    expected = policy["materials"]
    if sidecars != expected:
        problems = []
        for label, paths in (
            ("missing", expected.keys() - sidecars.keys()),
            ("unlisted", sidecars.keys() - expected.keys()),
            ("changed", {p for p in expected.keys() & sidecars.keys() if sidecars[p] != expected[p]}),
        ):
            if paths:
                problems.append(f"{len(paths)} {label} ({', '.join(sorted(paths)[:3])})")
        raise ValueError("Missing, unlisted or changed redistribution materials: " + "; ".join(problems))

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
    if "tool/trivium" in entries:
        if not trivium_licenses.REQUIRED.issubset(reviews["tool/trivium"]["notices"]):
            raise ValueError("Missing Trivium notice records")
        trivium_licenses.verify(root, materials)
        project, = (materials / "tools").glob("trivium-*.tar.gz")
        trivium_licenses.verify_project(root / "opt/bureau/trivium", project)
        if "materials/" + trivium_appimage.MATERIAL not in reviews["tool/trivium"].get("sources", {}):
            raise ValueError("Missing Trivium AppImage source record")
        trivium_appimage.verify(root, materials)
    for file, members in sources.items():
        verify_source((materials.parent if file in sidecars else root) / file, members)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["inventory", "arch-review", "review-plan", "reuse-materials",
                                           "release-check", "release-bundle"])
    parser.add_argument("--zips", type=Path, help="Directory of source ZIPs for reuse-materials")
    parser.add_argument("iso", type=Path)
    parser.add_argument("--previous", type=Path, help="Previous inventory.json for review-plan")
    args = parser.parse_args()
    if not args.iso.is_file():
        parser.error("Set ISO to a private Bureau image")
    if args.action == "inventory":
        report = inventory(args.iso.resolve())
        print(json.dumps(report, sort_keys=True, indent=2))
        return
    policy = tomllib.loads((MANIFESTS / "redistribution.toml").read_text())
    if args.action == "reuse-materials":
        if not args.zips or not (archives := sorted(args.zips.glob("*.zip"))):
            parser.error("Set ZIPS to a directory containing source ZIPs")
        for path in archives:
            zips.unpack(path, args.iso.resolve().parent, policy["materials"], reuse=True)
        print("Restored matching materials only. Run make review-plan to see what is missing.")
    elif args.action == "review-plan":
        previous = json.loads(args.previous.read_text()) if args.previous else None
        for line in review_plan(inventory(args.iso.resolve()), previous, policy, args.iso.resolve().parent):
            print(line)
    elif args.action == "arch-review":
        for line in arch_review_plan(inventory(args.iso.resolve()), policy):
            print(line)
    else:
        inventory(args.iso.resolve(), policy)
        if args.action == "release-bundle":
            print(zips.bundle(args.iso.resolve().parent, policy["materials"]))
        print("Review records and file digests match. Human verification is required. Nothing was published.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, tarfile.TarError, zipfile.BadZipFile, subprocess.CalledProcessError) as error:
        sys.exit(f"Redistribution check failed: {error}")
