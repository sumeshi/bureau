"""Build review candidates from locked sources without executing their build scripts."""

from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import io
import os
from pathlib import Path
import re
import subprocess
import tarfile
import tempfile
from threading import Lock
import tomllib
from urllib.parse import urlsplit

from ..release import redistribution as audit
from . import source_files


def download(path, url, sha=None):
    """Download into a temporary file. Unpinned inputs may only enter review candidates."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        file = Path(tmp) / "download"
        env = {k: v for k, v in os.environ.items()
               if k.lower() in ("path", "https_proxy", "no_proxy", "ssl_cert_file")}
        subprocess.run(["curl", "-q", "--proto", "=https", "--proto-redir", "=https", "--fail",
                        "--silent", "--location", "--retry", "2", "--max-time", "900", "--output", file,
                        "--", url], check=True, env=env)
        actual = audit.digest(file)
        if not file.stat().st_size or (sha is not None and actual != sha):
            raise ValueError(f"SHA-256 mismatch for {url}, received {actual}")
        if url.startswith("https://codeload.github.com/"):
            rev = url.rsplit("/", 1)[1]
            if re.fullmatch("[0-9a-f]{40}", rev):
                with tarfile.open(file, "r|gz") as t:
                    if t.pax_headers.get("comment") != rev:
                        raise ValueError(f"Wrong Git revision at {url}")
        path.hardlink_to(file)
    return actual


def tarball(path, entries):
    """Use stable metadata, independent of runner paths, uid and wall clock."""
    with path.open("xb") as stream:
        if path.name.endswith(".gz"):
            stream = gzip.GzipFile(filename="", fileobj=stream, mode="wb", mtime=0)
        with stream, tarfile.open(fileobj=stream, mode="w|") as archive:
            for name, data in sorted(entries.items()):
                if Path(name).is_absolute() or ".." in Path(name).parts:
                    raise ValueError(f"Invalid archive entry: {name}")
                info = tarfile.TarInfo(name)
                info.size = len(data) if isinstance(data, bytes) else data.stat().st_size
                with (io.BytesIO(data) if isinstance(data, bytes) else data.open("rb")) as source:
                    archive.addfile(info, source)


def read_file(path, suffix):
    with tarfile.open(path, "r|*") as archive:
        for item in archive:
            if item.name.partition("/")[2] == suffix and item.isfile() and item.size <= source_files.MAX_TEXT:
                return archive.extractfile(item).read()
    raise ValueError(f"No {suffix} in {path.name}")


def arch_lock(path):
    info = read_file(path, ".SRCINFO").decode()
    tag = re.search(r"^\s*source = git\+https://\S+#tag=([^?\s]+)", info, re.M)
    with path.open("rb") as source:
        locks = [data for name, data in source_files.files(
            source, {"Cargo.lock"}, git_tag=tag[1] if tag else None) if len(Path(name).parts) <= 2]
    lock, = locks
    return lock


def dependencies(locks):
    """Keep the original locks and all sources, including platform-specific entries."""
    inputs = {}
    for key, data in locks.items():
        for p in tomllib.loads(data.decode())["package"]:
            source = p.get("source")
            if not source:
                continue
            name, version = p["name"], p.get("version", "")
            if not re.fullmatch(r"[a-zA-Z0-9_.+-]+", name + version):
                raise ValueError(f"Invalid dependency in {key}")
            if source == "registry+https://github.com/rust-lang/crates.io-index":
                file = f"{name}-{version}.crate"
                path = "cargo/" + file
                url, sha = f"https://static.crates.io/crates/{name}/{file}", p["checksum"]
            elif isinstance(source, str) and source.startswith("git+"):
                git = re.fullmatch(r"git\+https://github.com/([\w.-]+/[\w.-]+)(?:\?[^#]+)?#([0-9a-f]{40})", source)
                if not git:
                    raise ValueError(f"Unsupported Git dependency in {key}: {name}")
                repo = git[1].removesuffix(".git")
                path = f"git/{repo}-{git[2]}.tar.gz"
                url, sha = f"https://codeload.github.com/{repo}/tar.gz/{git[2]}", None
            elif isinstance(source, dict) and source.get("registry") == "https://pypi.org/simple":
                spec = p["sdist"]
                url, sha = spec["url"], spec["hash"].removeprefix("sha256:")
                parts = urlsplit(url)
                if parts.scheme != "https" or parts.netloc != "files.pythonhosted.org":
                    raise ValueError(f"Unexpected Python source: {url}")
                path = "python/" + Path(parts.path).name
            elif isinstance(source, dict) and set(source) & {"editable", "virtual", "directory"}:
                continue
            else:
                raise ValueError(f"Unsupported source in {key}: {name}")
            if sha is not None and not re.fullmatch("[0-9a-f]{64}", sha):
                raise ValueError(f"Missing checksum in {key}: {name}")
            if inputs.setdefault(path, (url, sha)) != (url, sha):
                raise ValueError(f"Conflicting source records for {path}")
    return inputs


# Different bundles often use the same URL. Serialize only the writers of that cache entry.
_download_locks = {}


def gather(work, inputs):
    """Capture a mapping of archive members to their exact origins and digests."""
    def fetch(item):
        name, (url, sha) = item
        path = work / hashlib.sha256(url.encode()).hexdigest()
        with _download_locks.setdefault(path, Lock()):
            if not path.exists():
                download(path, url, sha)
        actual = audit.digest(path)
        if sha is not None and actual != sha:
            raise ValueError(f"Conflicting digest for {url}")
        return name, path, f"{name}\t{actual}\t{url}\n"

    with ThreadPoolExecutor(max_workers=8) as workers:
        results = list(workers.map(fetch, sorted(inputs.items())))
    return ({name: path for name, path, _ in results},
            ("file\tsha256\turl\n" + "".join(line for _, _, line in results)).encode())


def locked_bundle(work, target, prefix, locks, extra=None, documents=None):
    inputs = {"deps/" + p: origin for p, origin in dependencies(locks).items()}
    if extra:
        inputs.update(extra)
    entries, evidence = gather(work, inputs)
    entries.update(documents or {})
    entries["evidence/locked-dependencies.tsv"] = evidence
    entries.update({"locks/" + name: data for name, data in locks.items()})
    tarball(target, {f"{prefix}/{name}": data for name, data in entries.items()})
