"""Describe release inputs from the repository alone, without a cache or network."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
import sys
import time
import tomllib
from urllib.parse import quote, unquote, urlsplit
from urllib.request import urlopen

from ..release import redistribution as audit
from . import trivium_licenses
from .assemble_materials import GENERATORS


def arch_recipe(path):
    base, version, release = path.split("/")[-1].removesuffix(".src.tar.gz").rsplit("-", 2)
    # Arch package tags replace the epoch separator with a dash.
    base = base.replace("+", "plus")
    tag = version.replace(":", "-") + "-" + release
    return f"https://gitlab.archlinux.org/archlinux/packaging/packages/{base}/-/tree/{tag}"


def check_recipe(path):
    """Match the package base and epoch as well as the package version and release."""
    url = arch_recipe(path).replace("/-/tree/", "/-/raw/") + "/.SRCINFO"
    with urlopen(url, timeout=30) as response:
        info = response.read().decode()
    check_version(path, info)


def check_version(path, info):
    fields = dict(re.findall(r"^\s*(pkgbase|pkgver|pkgrel|epoch) = (.*)$", info, re.M))
    version = (fields["epoch"] + ":" if "epoch" in fields else "") + fields["pkgver"]
    if Path(path).name != f"{fields['pkgbase']}-{version}-{fields['pkgrel']}.src.tar.gz":
        raise ValueError(f"Package metadata mismatch for {path}")


def arch_index():
    with urlopen("https://sources.archlinux.org/sources/packages/", timeout=30) as response:
        return {unquote(p) for p in re.findall(r'<a href="([^"]+)"', response.read().decode())}


def check_arch(plan):
    """Advisory availability check. Never execute an upstream PKGBUILD."""
    index = arch_index()
    arch = [p for p, (method, _) in plan.items() if method == "arch"]
    missing = [p for p in arch if Path(p).name not in index]
    print(f"Arch archive names listed: {len(arch) - len(missing)}/{len(arch)}. "
          "An available recipe alone is insufficient for redistribution.")

    def inspect(path):
        time.sleep(0.6)
        try:
            check_recipe(path)
        except (OSError, KeyError, ValueError) as error:
            print(f"Unresolved: {path} ({error})")
            return False
        print(f"Recipe only: {path} {arch_recipe(path)}")
        return True

    with ThreadPoolExecutor(max_workers=2) as workers:
        failures = list(workers.map(inspect, missing)).count(False)
    if failures:
        raise ValueError(f"Could not confirm {failures} Arch source origins")


def origins(policy, tools):
    """A recorded retrieval method does not imply availability or permission."""
    pins = policy["materials"]
    commit = policy["build_commit"]
    if not re.fullmatch("[0-9a-f]{40}", commit):
        raise ValueError("Pin the full draft build commit")
    urls = dict(policy.get("material_urls", {}))
    retain = policy.get("retain", {})
    for key, tool in tools.items():
        if f"tool/{key}" not in policy["review"]:
            continue
        for file, spec in tool.get("sources", {}).items():
            name = f"materials/tools/{file}"
            if pins.get(name) != spec["sha256"] or name in urls:
                raise ValueError(f"Missing, stale or duplicate tool source: {name}")
            urls[name] = spec["url"]
    if (urls.keys() | retain.keys()) - pins.keys() or urls.keys() & retain.keys():
        raise ValueError("Stale or ambiguous material origins")

    plan = {}
    for path, sha in sorted(pins.items()):
        if (not path.startswith("materials/") or not re.fullmatch(r"[a-zA-Z0-9_+.:/-]+", path)
                or any(p in ("", ".", "..") for p in path.split("/"))
                or not re.fullmatch("[0-9a-f]{64}", sha)):
            raise ValueError(f"Invalid material pin: {path}")
        notice = re.fullmatch(r"materials/notices/([^/]+)/([0-9a-f]{12})-(.+)", path)
        if path.startswith("materials/bureau-"):
            if path != f"materials/bureau-{commit[:7]}.tar.gz" or path in urls or path in retain:
                raise ValueError(f"Bureau source does not match the build commit: {path}")
            plan[path] = ("git", commit)
        elif path in urls:
            url = urlsplit(urls[path])
            if url.scheme != "https" or not url.hostname or url.username is not None or url.fragment:
                raise ValueError(f"Expected a public HTTPS source for {path}")
            plan[path] = ("fetch", urls[path])
        elif path in retain and audit.review_text(retain[path]):
            method = "assemble" if path.removeprefix("materials/") in GENERATORS else "retain"
            plan[path] = (method, retain[path])
        elif re.fullmatch(r"materials/arch/[^/]+-[^-]+-[^-]+\.src\.tar\.gz", path):
            filename = quote(path.split("/")[-1], safe=":+")
            plan[path] = ("arch", "https://sources.archlinux.org/sources/packages/" + filename)
        elif notice and sha.startswith(notice[2]):
            plan[path] = ("notice", f"{notice[1]} upstream notice {notice[3]} from the reviewed package sources")
        else:
            raise ValueError(f"Record a material_urls or retain entry for {path}")
    return plan


def check_profile(root, policy):
    """Check the supplemental files that should already be present before pacstrap."""
    notices, sources = set(), {}
    for name, review in policy["review"].items():
        if name.startswith("arch/"):
            continue
        notices.update(p for p in review["notices"] if not p.startswith("materials/"))
        for path, member in review.get("sources", {}).items():
            if not path.startswith("materials/"):
                sources.setdefault(path, set()).add(member)
    for path in sorted(notices | sources.keys()):
        file = root / path
        if (not file.resolve().is_relative_to(root.resolve()) or file.is_symlink()
                or not file.is_file() or not file.stat().st_size):
            raise ValueError(f"Missing or invalid profile material: {path}")
    for path, members in sources.items():
        audit.verify_source(root / path, members)
    if "tool/trivium" in policy["review"]:
        if not trivium_licenses.REQUIRED.issubset(policy["review"]["tool/trivium"]["notices"]):
            raise ValueError("Missing Trivium notice records")
        trivium_licenses.index((root / trivium_licenses.CREDITS).read_bytes())
    return len(notices), len(sources)


def main():
    policy = tomllib.loads((audit.MANIFESTS / "redistribution.toml").read_text())
    tools = tomllib.loads((audit.MANIFESTS / audit.TOOLS).read_text())
    plan = origins(policy, tools)
    if sys.argv[1:] == ["--check-arch"]:
        check_arch(plan)
    elif sys.argv[1:] == ["--profile"]:
        count, archives = check_profile(audit.MANIFESTS.parent / "build/profile/airootfs", policy)
        print(f"Found {count} supplemental notices and checked {archives} embedded source archives.")
    elif not sys.argv[1:]:
        print("method\tpath\tsha256\torigin or required draft input")
        for path, (method, origin) in plan.items():
            if method == "arch":
                origin += " | recipe: " + arch_recipe(path)
            print(method, path, policy["materials"][path], origin, sep="\t")
    else:
        sys.exit("Usage: python3 -m scripts.sources.source_plan [--profile | --check-arch]")
    print("Planned inputs (availability unverified):", dict(Counter(m for m, _ in plan.values())), file=sys.stderr)


if __name__ == "__main__":
    main()
