"""Find pinned notices inside upstream tarballs and makepkg bare Git mirrors."""

from collections import defaultdict
import hashlib
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile

# The upstream archive specified by opencore-amr 0.1.6-2, mirrored by Debian.
OPENCORE = ("https://deb.debian.org/debian/pool/main/o/opencore-amr/opencore-amr_0.1.6.orig.tar.gz",
            "483eb4061088e2b34b358e47540b5d495a96cd468e361050fae615b1809dc4a1")
MAX_TEXT = 4 * 1024**2


def git_files(repo, revisions, names):
    """Read blobs from a clean object store. Never import a config, checkout or run hooks."""
    git = ["git", "--git-dir", str(repo)]
    subprocess.run([*git, "init", "-q", "--bare"], check=True)
    objects = subprocess.check_output([*git, "rev-list", "--objects", "--stdin"],
                                      input=revisions, timeout=120).decode(errors="replace")
    for line in objects.splitlines():
        oid, _, path = line.partition(" ")
        if Path(path).name in names and re.fullmatch("[0-9a-f]{40}", oid):
            size = int(subprocess.check_output([*git, "cat-file", "-s", oid]))
            if 0 < size <= MAX_TEXT:
                yield path, subprocess.check_output([*git, "cat-file", "blob", oid])


def files(stream, names, nested=True, *, git_tag=None):
    """Read regular files only, using no archive paths as extraction destinations."""
    with tempfile.TemporaryDirectory() as tmp, tarfile.open(fileobj=stream, mode="r|*") as archive:
        mirrors = {}
        revisions = {}
        for item in archive:
            if not item.isfile() or not item.size:
                continue
            name = Path(item.name).name
            if name in names and item.size <= MAX_TEXT:
                yield item.name, archive.extractfile(item).read()
            elif nested and name.endswith((".tar.gz", ".tar.xz", ".tar.bz2", ".tgz")):
                yield from files(archive.extractfile(item), names, False)
            elif nested and name == "packed-refs" and item.size <= MAX_TEXT:
                refs = re.findall(rb"^([0-9a-f]{40}) refs/(.+)$", archive.extractfile(item).read(), re.M)
                revisions[item.name.rsplit("/", 1)[0]] = b"".join(
                    oid + b"\n" for oid, ref in refs if not git_tag or ref == f"tags/{git_tag}".encode())
            elif nested and re.fullmatch(r".+/objects/pack/pack-[0-9a-f]{40}\.(pack|idx)", item.name):
                key = item.name.rsplit("/objects/", 1)[0]
                repo = mirrors.setdefault(key, Path(tmp) / str(len(mirrors)))
                dest = repo / "objects/pack" / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                with dest.open("xb") as output:
                    shutil.copyfileobj(archive.extractfile(item), output)
        for key, repo in mirrors.items():
            if not revisions.get(key):
                continue
            if git_tag:
                subprocess.run(["git", "init", "--bare", "-q", repo], check=True)
                rev = revisions[key].decode().strip()
                for name in names:
                    yield name, subprocess.check_output(["git", "--git-dir", repo, "show", f"{rev}:{name}"])
            else:
                yield from git_files(repo, revisions[key], names)


def recover_notices(folder, plan, pins, acquire):
    """A matching filename is just a hint. Accept only the entire reviewed SHA-256."""
    wanted = defaultdict(list)
    packages, names = set(), set()
    for path, (method, _) in plan.items():
        if method == "notice" and not (folder / path).exists():
            wanted[pins[path]].append(path)
            packages.add(Path(path).parent.name)
            names.add(Path(path).name[13:])
    archives = {Path(p).name.rsplit("-", 2)[0]: folder / p for p, (method, _) in plan.items()
                if method == "arch" and (folder / p).is_file()}
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        for package in sorted(packages):
            try:
                if package == "opencore-amr" and package not in archives:
                    archives[package] = Path(tmp) / "opencore.tar.gz"
                    acquire(archives[package], "fetch", *OPENCORE)
                if package not in archives:
                    continue
                with archives[package].open("rb") as source:
                    for _, data in files(source, names):
                        for name in wanted.pop(hashlib.sha256(data).hexdigest(), []):
                            path = folder / name
                            path.parent.mkdir(parents=True, exist_ok=True)
                            with path.open("xb") as out:
                                out.write(data)
            except (OSError, ValueError, tarfile.TarError, subprocess.SubprocessError) as error:
                print(f"Notice lookup failed for {package}: {error}", flush=True)
