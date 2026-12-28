"""Stage a tested main build in a GitHub Release draft. Never publish or replace assets."""

import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import date
from pathlib import Path


def gh(*args, payload=None):
    return subprocess.check_output(
        ["gh", *args], text=True, input=json.dumps(payload) if payload else None
    )


def files_for_draft(folder):
    image, = folder.glob("*.iso")
    match = re.fullmatch(r"sipdep-bureau-xfce-(\d{4}\.\d{2}\.\d{2})-x86_64\.iso", image.name)
    if not match:
        raise ValueError("Unexpected ISO filename")
    tag = match[1]
    date.fromisoformat(tag.replace(".", "-"))
    inventory = folder / "inventory.json"
    report = json.loads(inventory.read_text())
    with image.open("rb") as stream:
        sha = hashlib.file_digest(stream, "sha256").hexdigest()
    if not report["components"] or not report["files"] or report["image_sha256"] != sha:
        raise ValueError("The build inventory does not match the ISO")
    checksums = folder / "SHA256SUMS"
    checksums.write_text(f"{sha}  {image.name}\n")
    return tag, {image: sha, inventory: hashlib.sha256(inventory.read_bytes()).hexdigest(),
                 checksums: hashlib.sha256(checksums.read_bytes()).hexdigest()}


def find_release(repo, tag):
    releases = f"repos/{repo}/releases"
    ids = gh("api", f"{releases}?per_page=100", "--paginate", "--jq",
             f'.[] | select(.tag_name == "{tag}") | .id').splitlines()
    if not ids:
        return None
    release_id, = ids
    return json.loads(gh("api", f"{releases}/{release_id}"))


def draft(repo, tag, revision):
    api = f"repos/{repo}"
    if gh("api", f"{api}/git/ref/heads/main", "--jq", ".object.sha").strip() != revision:
        raise ValueError("This run is no longer at the tip of main")
    releases = f"{api}/releases"
    current = find_release(repo, tag)
    payload = {"tag_name": tag, "target_commitish": revision, "draft": True}
    if current:
        release_id = current["id"]
        if not current["draft"] or current["published_at"] or current["assets"]:
            raise ValueError("The dated release is published or already has assets")
        old = current["target_commitish"]
        if current.get("body"):
            payload["body"] = current["body"].replace(f"/blob/{old}/", f"/blob/{revision}/")
        result = gh("api", f"{releases}/{release_id}", "--method", "PATCH", "--input", "-", payload=payload)
    else:
        payload.update(name=f"SIPDEP Bureau {tag}", body=(
            "Boot the x86_64 ISO in a virtual machine. The live session signs you in as `operator`.\n\n"
            "Verify the ISO against `SHA256SUMS`.\n\n"
            f"[Included tools](https://github.com/{repo}/blob/{revision}/README.md#included-tools) · "
            f"[Third-party notices](https://github.com/{repo}/blob/{revision}/THIRD_PARTY_NOTICES.md)"
        ))
        result = gh("api", releases, "--method", "POST", "--input", "-", payload=payload)
    release = json.loads(result)
    require_draft(release, tag, revision)
    if release["assets"]:
        raise ValueError("The draft is no longer empty")
    return release["id"]


def require_draft(release, tag, revision):
    if (not release["draft"] or release["published_at"] or release["tag_name"] != tag
            or release["target_commitish"] != revision):
        raise ValueError("Expected an unpublished draft for this build")


def stage(folder):
    if os.environ["GITHUB_REF"] != "refs/heads/main":
        raise ValueError("Only main can stage a release")
    repo, revision = os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_SHA"]
    tag, assets = files_for_draft(folder)
    release_id = draft(repo, tag, revision)
    gh("release", "upload", tag, "--repo", repo, *map(str, assets))
    release = json.loads(gh("api", f"repos/{repo}/releases/{release_id}"))
    require_draft(release, tag, revision)
    uploaded = {a["name"]: (a["size"], a["digest"]) for a in release["assets"] if a["state"] == "uploaded"}
    for path, sha in assets.items():
        if uploaded.get(path.name) != (path.stat().st_size, f"sha256:{sha}"):
            raise ValueError(f"Upload verification failed for {path.name}")
    if output := os.getenv("GITHUB_OUTPUT"):
        with Path(output).open("a") as stream:
            print(f"date={tag}", file=stream)
    with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a") as summary:
        print(f'[Review the {tag} draft]({release["html_url"]}) for `{revision}`.\n', file=summary)
        image, = (p for p in assets if p.suffix == ".iso")
        print(f"ISO SHA-256 `{assets[image]}`\n", file=summary)
        print("Actions will collect source candidates on this draft. Review the proposed pins and any gaps. "
              "Push the date tag only after sign-off. "
              f"[Release procedure](https://github.com/{repo}/blob/{revision}/docs/release.md)", file=summary)


if __name__ == "__main__":
    stage(Path(sys.argv[1]))
