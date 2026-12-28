"""Derive desktop source candidates from shipped manifests and upstream version pins."""

import json
from pathlib import Path
import re
import subprocess
import tempfile

from . import collect_inputs as inputs
from . import ubuntu_sources
from ..release import redistribution as audit

# Pair the application version with peeled upstream commits. Changes require a new review.
CODE = "e646868227c3e3a9e3f24277c8c7220be42c0be7"
ELECTRON = "ddb762f50fbd70384d0385302697e60ada549024"
NODE = "955266bfdd854cd280dffd47548673914484e4c0"
CHROMIUM = "f916f1b7136907af19d96b95b891533d091d932a"
EXTENSIONS = {
    "vscode-js-debug": ("1.140.0", "bccbbafdcb6bb96ab0706f411a1e66681d5bc4de"),
    "vscode-js-debug-companion": ("1.1.3", "632b79ddc14ed0fcb0f5220b714e3d26858fd2f6"),
    "vscode-js-profile-visualizer": ("1.0.11", "2952f457ec25b654cafb0ab2cef24b53aa4b8151"),
}


def github(project, revision):
    return f"https://codeload.github.com/{project}/tar.gz/{revision}", None


def extensions(app):
    specs = json.loads((app / "product.json").read_bytes())["builtInExtensions"]
    result = {}
    for spec in specs:
        repo = spec["repo"].removeprefix("https://github.com/microsoft/")
        version, rev = EXTENSIONS[repo]
        package = json.loads((app / "extensions" / spec["name"] / "package.json").read_bytes())
        if package["version"] != version or spec["version"] != version:
            raise ValueError(f"Review the extension revision for {repo}")
        result[f"sources/vscodium-extensions/{repo}-{rev}.tar.gz"] = github(f"microsoft/{repo}", rev)
    if len(result) != len(EXTENSIONS):
        raise ValueError("Changed extension set")
    return result


def libraries(deps):
    """Read DEPS as data. Reject unknown syntax instead of running Chromium's Python."""
    values = dict(re.findall(r"^  '([\w_]+)': '([^']+)',", deps, re.M))
    wanted = set(("angle boringssl dav1d dawn ffmpeg flac freetype harfbuzz icu libaom libjpeg_turbo "
                  "libvpx libwebp libyuv openh264 pdfium skia swiftshader v8 webrtc").split())
    sources = {}
    for name, expr in re.findall(r"^  'src/(?:third_party/)?([\w_]+)(?:/[^']+)?':\n    (.+)$", deps, re.M):
        if name not in wanted:
            continue
        expr = re.sub(r"Var\('(\w+)'\)", lambda m: repr(values[m[1]]), expr)
        match = re.fullmatch(r"'(https://[\w.-]+\.googlesource\.com)'\s*\+\s*'(/[\w./+-]+)'\s*"
                             r"\+\s*'@'\s*\+\s*'([0-9a-f]{40})',", expr)
        if not match:
            raise ValueError(f"Unrecognized revision in Chromium DEPS for {name}")
        host, repo, rev = match.groups()
        url = f"{host}{repo.removesuffix('.git')}/+archive/{rev}.tar.gz"
        if repo.startswith("/external/github.com/"):
            url, _ = github(repo.removeprefix("/external/github.com/").removesuffix(".git"), rev)
        sources[f"sources/chromium/{name}-{rev}.tar.gz"] = url, None
        wanted.remove(name)
    if wanted:
        raise ValueError(f"Missing Chromium library revisions: {sorted(wanted)}")
    return sources


def chromium(work):
    # Generating a tarball of this tree via codeload frequently times out.
    url = "https://github.com/chromium/chromium.git"
    archive = work / f"chromium-{CHROMIUM}.tar.gz"
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        git = ["git", "-C", tmp]
        subprocess.run([*git, "init", "--bare", "-q"], check=True)
        subprocess.run([*git, "fetch", "--depth=1", "--no-tags", url, CHROMIUM], check=True, timeout=1800)
        subprocess.run([*git, "archive", "--prefix=chromium/", "--format=tar.gz", "-o", archive, CHROMIUM],
                       check=True, timeout=1200)
    return archive, f"{url}#{CHROMIUM}"


def build(name, target, embedded, work, source):
    if name == "tools/trivium-libraries.tar":
        ubuntu_sources.build(target, embedded / "trivium", work)
        return
    spec = json.loads(inputs.read_file(source("vscodium"), "upstream/stable.json"))
    if spec["commit"] != CODE or "1.143.17232" not in source("vscodium").name:
        raise ValueError("Update desktop source pins for this editor release")
    code = github("microsoft/vscode", CODE)
    electron = github("electron/electron", ELECTRON)
    extra = {}
    if name == "tools/desktop-cargo.tar":
        sources, _ = inputs.gather(work, {"code": code})
        locks = {"trivium.Cargo.lock": inputs.read_file(source("trivium"), "Cargo.lock"),
                 "code-oss.Cargo.lock": inputs.read_file(sources["code"], "cli/Cargo.lock")}
        inputs.locked_bundle(work, target, "desktop-cargo", locks)
        return
    if name == "tools/editor-extensions.tar":
        origins = extensions(embedded / "vscodium/resources/app")
    elif name == "tools/codium.tar":
        origins = {f"sources/code-oss-{CODE}.tar.gz": code,
                   f"sources/electron-43.7.7-{ELECTRON}.tar.gz": electron,
                   f"sources/node-v24.21.0-{NODE}.tar.gz": github("nodejs/node", NODE)}
        extra["RELINK.md"] = (Path(__file__).parent / "relink/editor-relink.md").read_bytes()
    elif name == "tools/electron-tree.tar":
        origins = {f"sources/electron-{ELECTRON}.tar.gz": electron}
        tree, url = chromium(work)
        files, _ = inputs.gather(work, origins)
        extra["sources/chromium/root/DEPS"] = inputs.read_file(tree, "DEPS")
        extra[f"sources/chromium/{tree.name}"] = tree
        deps = inputs.read_file(files[f"sources/electron-{ELECTRON}.tar.gz"], "DEPS")
        if b"150.0.7871.250" not in deps or b"v24.21.0" not in deps:
            raise ValueError("Changed Electron inputs")
    elif name == "tools/electron-libs.tar":
        files, _ = inputs.gather(work, {"DEPS": (f"https://raw.githubusercontent.com/chromium/chromium/{CHROMIUM}/DEPS", None)})
        origins = libraries(files["DEPS"].read_text())
        extra["evidence/DEPS"] = files["DEPS"]
    else:
        raise ValueError(f"Unknown desktop archive: {name}")
    files, evidence = inputs.gather(work, origins)
    if name == "tools/electron-tree.tar":
        evidence += f"sources/chromium/{tree.name}\t{audit.digest(tree)}\t{url}\n".encode()
    files.update(extra)
    files["evidence/downloads.tsv"] = evidence
    inputs.tarball(target, {f"{target.stem}/{key}": file for key, file in files.items()})
