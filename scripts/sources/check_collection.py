"""Exercise release collection on read-only runners. Never publish or retain the payloads."""

import argparse
from collections import Counter
import hashlib
import os
from pathlib import Path
import tempfile
import tomllib
import zipfile

from ..release import materials
from . import assemble_materials, recovery, source_plan, trivium_appimage, trivium_licenses
from ..release import redistribution as audit


def select(plan, policy, *, shard=None, full=False):
    if shard:
        number, count = shard
        if not 1 <= number <= count:
            raise ValueError("Invalid Arch source partition")
        paths = sorted(p for p, (method, _) in plan.items() if method == "arch")
        return {p: plan[p] for p in paths[number-1::count]}

    packages = {Path(p).parent.name for p, (method, _) in plan.items() if method == "notice"}
    packages.update(("base", "eza"))
    methods = {"notice"}
    if full:
        methods.update(("fetch", "assemble", "retain"))
        for review in policy["review"].values():
            sources = review.get("sources", {})
            if "materials/arch/cargo-sources.tar.gz" in sources:
                packages.update(Path(p).name.rsplit("-", 2)[0] for p in sources if p.endswith(".src.tar.gz"))
    return {p: data for p, data in plan.items() if data[0] in methods or (
        data[0] == "arch" and Path(p).name.rsplit("-", 2)[0] in packages)}


def check_bundles(folder, digests):
    remaining = dict(digests)
    for path in materials.bundle(folder, digests).glob("*.zip"):
        with zipfile.ZipFile(path) as archive:
            for item in archive.infolist():
                with archive.open(item) as stream:
                    if hashlib.file_digest(stream, "sha256").hexdigest() != remaining.pop(item.filename, None):
                        raise ValueError(f"Unexpected ZIP content: {item.filename}")
    if remaining:
        raise ValueError(f"Incomplete ZIPs: {sorted(remaining)}")


def check(folder, *, shard=None, full=False):
    policy = tomllib.loads((audit.MANIFESTS / "redistribution.toml").read_text())
    tools = tomllib.loads((audit.MANIFESTS / audit.TOOLS).read_text())
    plan = source_plan.origins(policy, tools)
    scope = select(plan, policy, shard=shard, full=full)
    pins = policy["materials"]
    if not scope:
        raise ValueError("Empty collection check")
    recovery.restore(folder, scope, pins)
    if full:
        # Exercise the generators against the locked live profile without creating a release.
        policy["build_commit"] = os.environ["GITHUB_SHA"]
        policy["image_sha256"] = "development profile only"
        root = audit.MANIFESTS.parent / "build/profile/airootfs"
        source_plan.check_profile(root, policy)
        assemble_materials.assemble(folder, root, policy, scope, lambda: None)

    counts, missing, outputs = Counter(), [], {}
    for name, (method, _) in scope.items():
        path = folder / name
        if path.is_symlink() or not path.is_file() or not path.stat().st_size:
            missing.append(name)
            continue
        sha = audit.digest(path)
        if method == "arch":
            # The collector verifies the package identity and all source entries on rebuild.
            if sha == pins[name]:
                base = path.name.rsplit("-", 2)[0]
                audit.verify_source(path, {base + "/PKGBUILD"})
                method = "pinned Arch"
            else:
                method = "rebuilt Arch"
        elif method != "assemble" and sha != pins[name]:
            raise ValueError(f"Digest mismatch: {name}")
        if method in ("notice", "assemble"):
            outputs[name] = sha
        counts[method] += 1
        print(f"Checked {method}: {name} ({path.stat().st_size} bytes)", flush=True)

    summary = ", ".join(f"{key} {value}" for key, value in sorted(counts.items()))
    if full and outputs:
        check_bundles(folder, outputs)
        for check in (trivium_licenses, trivium_appimage):
            if "materials/" + check.MATERIAL in outputs:
                check.verify(root, folder / "materials")
        summary += f", verified ZIP entries {len(outputs)}"
    summary += f", missing {len(missing)}"
    print(summary)
    if report := os.environ.get("GITHUB_STEP_SUMMARY"):
        with Path(report).open("a") as stream:
            print(f"### Collection check\n\n{summary}\n", file=stream)
            for name in missing:
                print(f"- Missing `{name}`", file=stream)
    if missing:
        raise SystemExit(f"Could not restore: {missing}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--arch", nargs=2, type=int, metavar=("PART", "COUNT"))
    mode.add_argument("--materials", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        check(Path(tmp), shard=args.arch, full=args.materials)
