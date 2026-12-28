"""Assemble proposed notices and corresponding source for review on the ISO draft."""

from concurrent.futures import ThreadPoolExecutor, as_completed
import gzip
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tarfile
import tempfile

from . import collect_inputs as inputs
from . import desktop_sources, trivium_licenses
from ..release import redistribution as audit

GENERATORS = {
    "NOTICE.txt", "arch/cargo-sources.tar.gz", "notices/base/NOTICE.txt",
    "notices/cli-credits.txt", "notices/desktop-credits.txt", trivium_licenses.MATERIAL,
    "notices/vscodium-credits.txt", "tools/cli-sources.tar", "tools/codium.tar",
    "tools/desktop-cargo.tar", "tools/editor-extensions.tar", "tools/electron-libs.tar",
    "tools/electron-tree.tar", "tools/ntfs.tar", "tools/trivium-libraries.tar",
}
FAILURES = (OSError, ValueError, KeyError, tarfile.TarError, subprocess.SubprocessError, EOFError)


def one(paths):
    result, = paths
    return result


def licenses(path):
    """Pull license files out of vendored dependencies without installing anything."""
    seen = set()
    with tarfile.open(path, "r|*") as bundle:
        for entry in bundle:
            if "/deps/" not in entry.name or not entry.name.endswith((".crate", ".tar.gz")):
                continue
            with tarfile.open(fileobj=bundle.extractfile(entry), mode="r|*") as source:
                for item in source:
                    if (item.isfile() and 0 < item.size <= 4 * 1024**2 and
                            re.match(r"(?i)^(licen[cs]e|copying|copyright|notice)([._-].*)?$", Path(item.name).name)):
                        data = source.extractfile(item).read()
                        key = (entry.name, hashlib.sha256(data).digest())
                        if key not in seen and b"\x00" not in data:
                            seen.add(key)
                            yield f"{entry.name} / {item.name}", data


def credits(root, policy, path, bundle):
    files = {file for name, review in policy["review"].items() if name.startswith("tool/")
             and path in review["notices"] for file in review["notices"] if file.startswith("opt/")}
    if not files:
        raise ValueError(f"No credits for {path}")
    for file in sorted(files):
        source = root / file
        if not source.resolve().is_relative_to(root.resolve()) or source.is_symlink():
            raise ValueError(f"Invalid credit path: {file}")
        if source.suffix == ".gz":
            yield file, gzip.decompress(source.read_bytes())
        else:
            yield file, source.read_bytes()
    if bundle:
        yield from licenses(bundle)


def write_text(target, records):
    with target.open("xb") as output:
        for name, data in records:
            output.write(f"\n===== {name} =====\n\n".encode() + data + b"\n")


def notice(policy):
    return f"""SIPDEP Bureau for x86_64
ISO SHA-256 {policy['image_sha256']}
Build commit {policy['build_commit']}

The Bureau integration is distributed under the MIT license below. Each included
package, tool and asset retains its own terms. See inventory.json, the notices
in materials/notices, /usr/share/licenses, /usr/share/doc and /opt/bureau on the ISO,
and the per-component records in manifests/redistribution.toml at the release tag.

Download all source ZIPs from the same release as the ISO. Check SHA256SUMS with
sha256sum -c SHA256SUMS and extract every ZIP beside the ISO. Unpack the Bureau
archive under materials/. On an Arch Linux x86_64 builder with archiso, make,
Python, Pillow, Inkscape, Git and zstd installed, enter bureau/ and run make test,
make smoke and make iso. See archiso/pacman.conf for the package snapshot and
manifests/tools.lock.toml for binary inputs. The result is in build/private/.

For individual Arch packages, extract the corresponding archive in materials/arch,
inspect PKGBUILD and the patches, then run makepkg -s as an unprivileged user
in the package directory. Install modified packages in a local pacman repository
before rebuilding the profile. Tool sources and dependency records are under
materials/tools and /opt/bureau. Refer to their build scripts and relinking notes.

{(audit.MANIFESTS.parent / 'LICENSE').read_text()}"""


def build(name, target, folder, root, work, policy):
    tools = folder / "materials/tools"
    embedded = root / "opt/bureau"

    def source(tool):
        return one(tools.glob(f"{tool}-*.tar.gz"))

    if name == "NOTICE.txt":
        target.write_text(notice(policy))
    elif name == "notices/base/NOTICE.txt":
        archive = one((folder / "materials/arch").glob("base-*.src.tar.gz"))
        info = inputs.read_file(archive, ".SRCINFO")
        target.write_bytes(b"Arch Linux base metapackage\n\nThe metadata below is from " +
                           archive.name.encode() + b".\nDependencies have separate terms in inventory.json.\n\n" + info)
    elif name == trivium_licenses.MATERIAL:
        trivium_licenses.verify_project(embedded / "trivium", source("trivium"))
        header = trivium_licenses.index((root / trivium_licenses.CREDITS).read_bytes())
        archive = work / "base-files.tar.xz"
        inputs.download(archive, trivium_licenses.SOURCE, trivium_licenses.SOURCE_SHA256)
        target.write_bytes(header + trivium_licenses.texts(archive))
    elif name.startswith("notices/"):
        bundle = {"cli-credits.txt": tools / "cli-sources.tar",
                  "desktop-credits.txt": tools / "desktop-cargo.tar"}.get(target.name)
        write_text(target, credits(root, policy, "materials/" + name, bundle))
    elif name == "arch/cargo-sources.tar.gz":
        locks = {}
        for review in policy["review"].values():
            sources = review.get("sources", {})
            if "materials/" + name in sources:
                archive = one(p for p in sources if p.endswith(".src.tar.gz"))
                locks[Path(sources["materials/" + name]).name] = inputs.arch_lock(folder / archive)
        if not locks:
            raise ValueError("Missing Arch Cargo lock records")
        inputs.locked_bundle(work, target, "cargo", locks)
    elif name == "tools/cli-sources.tar":
        locks = {f"{tool}.uv.lock": inputs.read_file(source(tool), "uv.lock")
                 for tool in ("evtx2es", "mft2es", "reg2es")}
        locks["prefetch2es.uv.lock"] = inputs.read_file(embedded / "prefetch2es/sources/prefetch2es-source.tar.gz",
                                                      "uv.lock")
        locks["langscan.Cargo.lock"] = inputs.read_file(one((embedded / "langscan").glob("*-Sources.tar.gz")),
                                                       "Cargo.lock")
        locks["magika.Cargo.lock"] = inputs.read_file(source("magika"), "rust/cli/Cargo.lock")
        for tool in ("quilt", "yara-x"):
            locks[f"{tool}.Cargo.lock"] = inputs.read_file(source(tool), "Cargo.lock")
        inputs.locked_bundle(work, target, "cli-sources", locks)
    elif name == "tools/ntfs.tar":
        locks, extra = {}, {}
        for tool in ("ntfsdump", "ntfsfind"):
            locks[f"{tool}.uv.lock"] = inputs.read_file(source(tool), "uv.lock")
            for entry in json.loads((embedded / tool / "third-party-licenses/manifest.json").read_bytes()):
                if entry["name"] == "Python" and entry["version"] != "3.13.18":
                    raise ValueError("Update the CPython source pin")
                if "native_component" in entry:
                    spec = entry["native_component"]["source"]
                    extra["sources/" + spec["url"].rsplit("/", 1)[1] + ".tar.gz"] = spec["url"], spec["sha256"]
        extra["sources/Python-3.13.18.tar.xz"] = ("https://www.python.org/ftp/python/3.13.18/Python-3.13.18.tar.xz",
                                                 "abb0102e6d4ae027509bcb82327d9dd85515b44a3ba8ad538cfc5e9847029f68")
        inputs.locked_bundle(work, target, "ntfs", locks, extra,
                             {"RELINK.md": (Path(__file__).parent / "relink/ntfs-relink.md").read_bytes()})
    else:
        desktop_sources.build(name, target, embedded, work, source)


def assemble(folder, root, policy, plan, checkpoint):
    pending = {p for p, (method, _) in plan.items() if method == "assemble" and not (folder / p).exists()}
    credits = {p for p in pending if p.endswith("-credits.txt")}
    # Overlap the slow Chromium checkout and Ubuntu collection with the other bundles.
    large = {"materials/tools/electron-tree.tar", "materials/tools/trivium-libraries.tar"}

    def stage(path):
        print(f"Assembling {path}", flush=True)
        candidate = work / path
        candidate.parent.mkdir(parents=True, exist_ok=True)
        build(path.removeprefix("materials/"), candidate, folder, root, work, policy)
        if not candidate.stat().st_size:
            raise ValueError("Empty candidate")
        members = {r["sources"][path] for r in policy["review"].values() if path in r.get("sources", {})}
        if members:
            audit.verify_source(candidate, members)
        return candidate

    with tempfile.TemporaryDirectory(dir=folder) as tmp, ThreadPoolExecutor(max_workers=2) as workers:
        work = Path(tmp)
        # Credits read licenses from the completed dependency bundles.
        for batch in (pending - credits, credits):
            ordered = sorted(batch, key=lambda path: (path not in large, path))
            jobs = {workers.submit(stage, path): path for path in ordered}
            for job in as_completed(jobs):
                path = jobs[job]
                target = folder / path
                try:
                    candidate = job.result()
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.hardlink_to(candidate)
                except FAILURES as error:
                    print(f"Could not assemble {path}: {error!r}", flush=True)
                    continue
                # Only this thread exposes complete files and updates the draft.
                if target.stat().st_size >= 100 * 1024**2:
                    checkpoint()
