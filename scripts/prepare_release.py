"""Collect materials on a clean runner. Only add ZIPs to an unpublished draft."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date
import difflib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import tomllib

from . import draft_release as github
from . import arch_sources, assemble_materials, collect_inputs, materials, source_files, source_plan
from . import trivium_appimage, trivium_licenses
from . import publish_release as release
from . import redistribution as audit


def check_date(tag):
    if not re.fullmatch(r"[0-9]{4}\.[0-9]{2}\.[0-9]{2}", tag):
        raise ValueError("Expected the ISO's UTC date, YYYY.MM.DD")
    return date.fromisoformat(tag.replace(".", "-"))


def reuse(repo, earlier, folder, pins):
    previous = json.loads(github.gh("api", f"repos/{repo}/releases/tags/{earlier}"))
    if previous["draft"] or not previous["published_at"] or previous["tag_name"] != earlier:
        raise ValueError("Reuse requires a published release")
    for asset in previous["assets"]:
        if asset["name"].endswith(".zip"):
            path = folder / "previous.zip"
            release.download(repo, asset, path)
            materials.unpack(path, folder, pins, reuse=True)
            path.unlink()


def acquire(path, method, origin, sha):
    if method != "git":
        return collect_inputs.download(path, origin, sha)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        file = Path(tmp) / "archive"
        subprocess.run(["git", "archive", "--prefix=bureau/", "--format=tar.gz", "-o", file, origin],
                       check=True)
        actual = audit.digest(file)
        if sha is not None and actual != sha:
            raise ValueError(f"SHA-256 mismatch, received {actual}")
        path.hardlink_to(file)


def restore(folder, plan, pins, checkpoint=lambda: None):
    """A missing input must not prevent recovery of independent files."""
    missing = [name for name in plan if not (folder / name).exists()]
    try:
        index = source_plan.arch_index() if any(plan[n][0] == "arch" for n in missing) else set()
    except OSError:
        index = None  # Try each official URL before falling back to its versioned recipe.

    def fetch(name):
        method, origin = plan[name]
        try:
            acquire(folder / name, method, origin, pins[name])
        except subprocess.CalledProcessError as error:
            if method == "arch" and error.returncode == 22:
                return name
            print(f"Download failed for {name}: {error!r}", flush=True)
        except assemble_materials.FAILURES as error:
            print(f"Cannot verify {name} from {origin}: {error!r}", flush=True)

    build, direct = [], []
    for name in missing:
        method = plan[name][0]
        if method == "arch" and index is not None and Path(name).name not in index:
            build.append(name)
        elif method in ("arch", "fetch", "git"):
            direct.append(name)
    with ThreadPoolExecutor(max_workers=5) as workers:
        build.extend(name for name in workers.map(fetch, direct) if name)
    source_files.recover_notices(folder, plan, pins, acquire)
    checkpoint()

    def collect(name):
        try:
            arch_sources.collect(folder, name)
        except assemble_materials.FAILURES as error:
            print(f"Could not package {name} from {source_plan.arch_recipe(name)}: {error!r}", flush=True)

    # Checkpoint completed batches on the draft so a runner timeout is recoverable.
    with ThreadPoolExecutor(max_workers=3) as workers:
        for start in range(0, len(build), 18):
            group = build[start:start+18]
            print(f"Collecting Arch source packages {start+1}-{start+len(group)} of {len(build)}", flush=True)
            list(workers.map(collect, group))
            checkpoint()
    if build:
        source_files.recover_notices(folder, plan, pins, acquire)


def candidate_inputs(draft, digests):
    """Propose the new Bureau archive in memory. Only committed pins authorize publication."""
    policy = tomllib.loads((audit.MANIFESTS / "redistribution.toml").read_text())
    build = draft["target_commitish"]
    if policy["build_commit"] == build:
        return *release.review_inputs(draft), False
    old = f"materials/bureau-{policy['build_commit'][:7]}.tar.gz"
    new = f"materials/bureau-{build[:7]}.tar.gz"
    policy["materials"].pop(old)
    policy["materials"][new] = "0" * 64
    for review in policy["review"].values():
        sources = review.get("sources", {})
        if old in sources:
            sources[new] = sources.pop(old)
    policy["build_commit"] = build
    policy["image_sha256"] = digests[f"sipdep-bureau-xfce-{draft['tag_name']}-x86_64.iso"]
    tools = tomllib.loads((audit.MANIFESTS / audit.TOOLS).read_text())
    plan = source_plan.origins(policy, tools)
    policy["materials"][new] = None
    return policy, plan, True


def proposal(policy, changed, tag):
    """Produce an applicable review diff without editing the checkout or committing new pins."""
    file = "manifests/redistribution.toml"
    original = (audit.MANIFESTS / "redistribution.toml").read_text()
    previous = tomllib.loads(original)
    old, new = previous["build_commit"], policy["build_commit"]
    text = original.replace(f"materials/bureau-{old[:7]}.tar.gz", f"materials/bureau-{new[:7]}.tar.gz")
    if old != new:
        text = text.replace(f'build_commit = "{old}"', f'build_commit = "{new}"')
        text = text.replace(previous["image_sha256"], policy["image_sha256"])
        text = re.sub(r"^# SIPDEP Bureau [0-9.]+,", f"# SIPDEP Bureau {tag},", text)
        text = re.sub(r"^# GitHub Actions build .+$", f"# GitHub Actions draft {tag} at {new}", text, flags=re.M)
    for path, sha in changed.items():
        text = re.sub(rf'^"{re.escape(path)}" = "[a-f0-9]{{64}}"$', f'"{path}" = "{sha}"', text, flags=re.M)
    parsed = tomllib.loads(text)
    if (parsed["materials"] != {**policy["materials"], **changed} or parsed["build_commit"] != new
            or parsed["image_sha256"] != policy["image_sha256"]):
        raise ValueError("Could not prepare the review diff")
    return "".join(difflib.unified_diff(original.splitlines(True), text.splitlines(True),
                                        fromfile="a/" + file, tofile="b/" + file))


def report_candidates(folder, plan, policy, fresh, tag):
    pins = policy["materials"]
    actual = {name: audit.digest(folder / name) for name in pins if (folder / name).is_file()}
    missing = sorted(pins.keys() - actual.keys())
    changed = {name: actual[name] for name in sorted(actual) if actual[name] != pins[name]}
    unexpected = [name for name in changed if plan[name][0] in ("notice", "fetch", "git") and pins[name]]
    if unexpected:
        raise ValueError(f"Draft does not match pinned upstream inputs: {unexpected}")
    lines = ["## Redistribution review", "",
             f"{len(actual) - len(changed)} matching files, {len(changed)} proposed files, {len(missing)} missing.",
             "Only the unpublished draft has the payloads. Check rights, source coverage and notices before tagging."]
    if missing:
        lines += ["", "### Unresolved inputs", ""]
        lines += [f"- `{name}` ({plan[name][0]})" for name in missing]
    if not missing and (fresh or changed):
        lines += ["", "### Proposed review diff", "",
                  "Review these changes and the draft ZIPs. No approval or repository changes were made.", "",
                  "```diff", proposal(policy, changed, tag).rstrip("\n"), "```"]
    print("\n".join(lines))
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        with Path(summary).open("a") as output:
            print("\n".join(lines), file=output)
    if missing:
        raise ValueError(f"{len(missing)} unresolved materials. Re-run preparation after fixing the reported origins.")
    return fresh or bool(changed)


def prepare(repo, revision, tag, earlier, folder):
    target = check_date(tag)
    if earlier and check_date(earlier) >= target:
        raise ValueError("Specify an earlier release for reuse")
    draft = github.find_release(repo, tag)
    if not draft:
        raise ValueError("No draft for this build date")
    build = draft["target_commitish"]
    github.require_draft(draft, tag, build)
    release.check_build(build, revision)
    digests = release.asset_digests(draft)
    policy, plan, fresh = candidate_inputs(draft, digests)
    pins = policy["materials"]

    def recheck():
        head = github.gh("api", f"repos/{repo}/git/ref/heads/main", "--jq", ".object.sha").strip()
        current = json.loads(github.gh("api", f"repos/{repo}/releases/{draft['id']}"))
        github.require_draft(current, tag, build)
        if head != revision or release.asset_digests(current) != digests:
            raise ValueError("Main or the draft assets changed. Check the draft and run again.")

    recheck()
    image = release.download_candidate(repo, draft, folder, policy, preparing=True)
    root = folder / "image"
    report = audit.inventory(image, keep_tools=root)
    release.compare_inventory(report, digests)
    needed = {name for name in pins if not (folder / name).exists()}
    reusable = pins.copy()
    for check in (trivium_licenses, trivium_appimage):
        supplement = "materials/" + check.MATERIAL
        if supplement in pins and supplement not in needed:
            check.verify(root, folder / "materials")
        reusable.pop(supplement, None)
    if needed and earlier:
        # Rebuild Trivium's source map and notice index from this exact ISO.
        reuse(repo, earlier, folder, reusable)

    def checkpoint():
        ready = {name for name in needed if (folder / name).is_file()}
        if not ready:
            return
        output = materials.bundle(folder, ready)
        for path in sorted(output.glob("*.zip")):
            sha = audit.digest(path)
            asset = path.rename(output / f"sources-{sha}.zip")
            recheck()
            github.gh("release", "upload", tag, "--repo", repo, str(asset))
            digests[asset.name] = sha
            asset.unlink()
        output.rmdir()
        needed.difference_update(ready)
        recheck()

    restore(folder, plan, pins, checkpoint)
    assemble_materials.assemble(folder, root, policy, plan, checkpoint)
    checkpoint()
    recheck()
    if report_candidates(folder, plan, policy, fresh, tag):
        print("Draft only. Commit reviewed pins and run preparation again before tagging.")
        return
    audit.check(report, policy, folder / "materials", root)
    print(f"Verified {len(pins)} materials for {tag}. Draft only. Human review is still required.")


if __name__ == "__main__":
    if os.environ["GITHUB_REF"] != "refs/heads/main":
        raise SystemExit("Only main can prepare draft materials")
    with tempfile.TemporaryDirectory() as tmp:
        prepare(os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_SHA"],
                os.environ["DRAFT_DATE"], os.environ.get("REUSE_DATE"), Path(tmp))
