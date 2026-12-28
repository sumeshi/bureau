"""Publish an existing, reviewed draft when its UTC date tag is pushed on main."""

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import tomllib
from datetime import date

from . import draft_release as github
from ..sources import source_plan
from . import materials
from . import redistribution as audit


def check_refs(repo, tag, revision):
    # The commits endpoint peels annotated tags as well as lightweight ones.
    for ref in ("heads/main", f"tags/{tag}"):
        sha = github.gh("api", f"repos/{repo}/commits/refs/{ref}", "--jq", ".sha").strip()
        if sha != revision:
            raise ValueError(f"{ref} no longer identifies the tagged main commit")


def check_build(build, revision):
    # The review is committed *after* the candidate is built on main.
    if not re.fullmatch("[0-9a-f]{40}", build):
        raise ValueError("Expected a draft pinned to a build commit")
    subprocess.run(["git", "merge-base", "--is-ancestor", build, revision], check=True)
    subprocess.run([
        "git", "diff", "--quiet", build, revision, "--", ".",
        ":(exclude)manifests/redistribution.toml", ":(exclude,top,glob)*.md", ":(exclude)docs/",
    ], check=True)


def asset_digests(release):
    result = {}
    for asset in release["assets"]:
        name = asset["name"]
        if (name in result or asset["state"] != "uploaded" or asset["size"] <= 0
                or not re.fullmatch("sha256:[0-9a-f]{64}", asset.get("digest") or "")):
            raise ValueError(f"Incomplete or duplicate asset: {name}")
        result[name] = asset["digest"].removeprefix("sha256:")
    return result


def download(repo, asset, path):
    with path.open("xb") as dest:
        subprocess.run(["gh", "api", f"repos/{repo}/releases/assets/{asset['id']}",
                        "-H", "Accept: application/octet-stream"], stdout=dest, check=True)
    if path.stat().st_size != asset["size"] or "sha256:" + audit.digest(path) != asset["digest"]:
        raise ValueError(f"Download verification failed for {path.name}")


def review_inputs(release):
    policy = tomllib.loads((audit.MANIFESTS / "redistribution.toml").read_text())
    if policy["build_commit"] != release["target_commitish"]:
        raise ValueError("Record this draft's exact build_commit in the review")
    tools = tomllib.loads((audit.MANIFESTS / audit.TOOLS).read_text())
    return policy, source_plan.origins(policy, tools)


def download_candidate(repo, release, folder, policy, *, preparing=False):
    tag = release["tag_name"]
    image = f"sipdep-bureau-xfce-{tag}-x86_64.iso"
    digests = asset_digests(release)
    if digests.get(image) != policy["image_sha256"] or "inventory.json" not in digests:
        raise ValueError("Missing inventory or ISO does not match the date and reviewed SHA-256")
    bundles = digests.keys() - {image, "inventory.json", "SHA256SUMS"}
    if not bundles and not preparing:
        raise ValueError("Missing source ZIPs")
    if not all(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*\.zip", f) for f in bundles):
        raise ValueError("Expected source ZIPs and no other assets")

    assets = {a["name"]: a for a in release["assets"]}
    download(repo, assets[image], folder / image)
    for name in sorted(bundles):
        path = folder / name
        download(repo, assets[name], path)
        materials.unpack(path, folder, policy["materials"])
        path.unlink()  # Keep only one ZIP on the runner at a time.

    initial = f"{digests[image]}  {image}\n"
    full = initial + "".join(f"{digests[f]}  {f}\n" for f in sorted(bundles | {"inventory.json"}))
    if digests.get("SHA256SUMS") not in (hashlib.sha256(initial.encode()).hexdigest(),
                                        hashlib.sha256(full.encode()).hexdigest()):
        raise ValueError("Refusing to replace unexpected SHA256SUMS")
    (folder / "SHA256SUMS").write_text(full)
    return folder / image


def check_inventory(image, policy, digests):
    # Run the same offline checks as make release-check on the exact GitHub bytes.
    report = audit.inventory(image, policy)
    compare_inventory(report, digests)


def compare_inventory(report, digests):
    inventory = json.dumps(report, sort_keys=True, indent=2) + "\n"
    if hashlib.sha256(inventory.encode()).hexdigest() != digests["inventory.json"]:
        raise ValueError("Uploaded inventory does not match the image")


def verify(repo, release, folder, policy):
    image = download_candidate(repo, release, folder, policy)
    digests = asset_digests(release)
    check_inventory(image, policy, digests)
    return folder / "SHA256SUMS"


def publish(repo, ref, revision, folder):
    match = re.fullmatch(r"refs/tags/([0-9]{4}\.[0-9]{2}\.[0-9]{2})", ref)
    if not match:
        raise ValueError("Expected a YYYY.MM.DD tag")
    tag = match[1]
    date.fromisoformat(tag.replace(".", "-"))
    check_refs(repo, tag, revision)
    release = github.find_release(repo, tag)
    if not release:
        raise ValueError("No dated draft. Prepare and review the main build before tagging.")
    build = release["target_commitish"]
    github.require_draft(release, tag, build)
    check_build(build, revision)
    policy, _ = review_inputs(release)
    sums = verify(repo, release, folder, policy)
    expected = asset_digests(release)
    endpoint = f"repos/{repo}/releases/{release['id']}"

    def recheck():
        current = json.loads(github.gh("api", endpoint))
        github.require_draft(current, tag, build)
        if asset_digests(current) != expected:
            raise ValueError("The draft assets changed during verification")
        check_refs(repo, tag, revision)
        return current

    current = recheck()
    if expected[sums.name] != audit.digest(sums):
        # Only the original ISO-only checksum may be replaced, never a payload.
        github.gh("release", "upload", tag, "--repo", repo, str(sums), "--clobber")
        expected[sums.name] = audit.digest(sums)
        current = recheck()

    body = (current.get("body") or "").rstrip() + (
        "\n\nDownload all source ZIPs and extract them together beside the ISO. "
        "See `materials/NOTICE.txt` for rebuild instructions. "
        f"[Redistribution records](https://github.com/{repo}/blob/{revision}/manifests/redistribution.toml)"
    )
    result = json.loads(github.gh("api", endpoint, "--method", "PATCH", "--input", "-",
                                  payload={"draft": False, "body": body}))
    if result["draft"] or not result["published_at"] or result["tag_name"] != tag:
        raise ValueError("Publication was not confirmed")
    print(result["html_url"])


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        publish(os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_REF"], os.environ["GITHUB_SHA"], Path(tmp))
