"""Recreate verified materials on a clean runner. Only add ZIPs to an unpublished draft."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from . import draft_release as github
from . import materials, source_plan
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
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        file = Path(tmp) / "download"
        if method == "git":
            command = ["git", "archive", "--prefix=bureau/", "--format=tar.gz", origin]
        else:
            command = ["curl", "--proto", "=https", "--proto-redir", "=https", "--fail", "--silent",
                       "--show-error", "--location", "--retry", "2", "--max-time", "600", origin]
        with file.open("xb") as output:
            subprocess.run(command, stdout=output, check=True,
                           env={k: v for k, v in os.environ.items() if k != "GH_TOKEN"})
        actual = audit.digest(file)
        if actual != sha:
            raise ValueError(f"SHA-256 mismatch, received {actual}")
        path.hardlink_to(file)


def restore(folder, plan, pins):
    missing = [name for name in plan if not (folder / name).exists()]
    manual = [name for name in missing if plan[name][0] == "retain"]
    if manual:
        for name in manual:
            print(f"Required draft ZIP input: {name} ({plan[name][1]})")
        raise ValueError(f"Missing {len(manual)} retained files. Supply them before fetching archives.")

    def fetch(name):
        method, origin = plan[name]
        try:
            acquire(folder / name, method, origin, pins[name])
        except (OSError, ValueError, subprocess.CalledProcessError) as error:
            fallback = f" Recipe: {source_plan.arch_recipe(name)}" if method == "arch" else ""
            print(f"Cannot verify {name} from {origin}: {error}.{fallback}", flush=True)
            return False
        return True

    with ThreadPoolExecutor(max_workers=4) as workers:
        failures = list(workers.map(fetch, missing)).count(False)
    if failures:
        raise ValueError(f"Could not verify {failures} archives. Supply matching files or review new sources.")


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
    policy, plan = release.review_inputs(draft)
    pins = policy["materials"]
    digests = release.asset_digests(draft)

    def recheck():
        head = github.gh("api", f"repos/{repo}/git/ref/heads/main", "--jq", ".object.sha").strip()
        current = json.loads(github.gh("api", f"repos/{repo}/releases/{draft['id']}"))
        github.require_draft(current, tag, build)
        if head != revision or release.asset_digests(current) != digests:
            raise ValueError("Main or the draft assets changed. Check the draft and run again.")

    recheck()
    image = release.download_candidate(repo, draft, folder, policy, preparing=True)
    needed = [name for name in pins if not (folder / name).exists()]
    if needed and earlier:
        reuse(repo, earlier, folder, pins)
    restore(folder, plan, pins)
    release.check_inventory(image, policy, digests)
    if needed:
        output = materials.bundle(folder, needed)
        for path in sorted(output.glob("*.zip")):
            sha = audit.digest(path)
            asset = path.rename(output / f"sources-{sha}.zip")
            recheck()
            github.gh("release", "upload", tag, "--repo", repo, str(asset))
            digests[asset.name] = sha
    recheck()
    print(f"Verified {len(pins)} materials for {tag}. Draft only. Human review is still required.")


if __name__ == "__main__":
    if os.environ["GITHUB_REF"] != "refs/heads/main":
        raise SystemExit("Only main can prepare draft materials")
    with tempfile.TemporaryDirectory() as tmp:
        prepare(os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_SHA"],
                os.environ["DRAFT_DATE"], os.environ.get("REUSE_DATE"), Path(tmp))
