"""Collect missing Arch sources in a disposable, unprivileged Arch container."""

import os
from pathlib import Path
import re
import subprocess
import tarfile
import tempfile
import uuid

from . import source_plan


def validate(archive, path):
    base = Path(path).name.rsplit("-", 2)[0]
    metadata = {}
    entries = set()
    with tarfile.open(archive, "r|gz") as package:
        for item in package:
            parts = item.name.split("/")
            if parts[0] != base or ".." in parts:
                raise ValueError("Unexpected makepkg archive path")
            if item.isfile() and item.size:
                entries.add(parts[1])
                if item.name in (f"{base}/.SRCINFO", f"{base}/PKGBUILD"):
                    if item.name in metadata or item.size > 4 * 1024**2:
                        raise ValueError("Invalid package metadata")
                    metadata[item.name] = package.extractfile(item).read()
    if len(metadata) != 2:
        raise ValueError("Missing PKGBUILD or .SRCINFO")
    info = metadata[f"{base}/.SRCINFO"].decode()
    source_plan.check_version(path, info)
    for source in re.findall(r"^\s*source(?:_\w+)? = (.+)$", info, re.M):
        local, separator, _ = source.partition("::")
        if not separator:
            local = re.split("[?#]", source)[0].rstrip("/").rsplit("/", 1)[-1]
            if source.startswith("git+"):
                local = local.removesuffix(".git")
        if local not in entries:
            raise ValueError(f"Missing source in makepkg archive: {local}")


def collect(folder, path):
    url, tag = source_plan.arch_recipe(path).split("/-/tree/")
    target = folder / path
    target.parent.mkdir(parents=True, exist_ok=True)
    name = f"bureau-source-{uuid.uuid4().hex}"
    # Only stdout crosses the container boundary. No token, host volumes or Docker socket.
    command = ["docker", "run", "--rm", "--name", name, "--cap-drop=ALL",
               "--security-opt=no-new-privileges", "--pids-limit=256", "--memory=5g",
               "--cpus=2", "--log-driver=none", "bureau-archive", url + ".git", tag, target.name]
    env = {k: os.environ[k] for k in ("PATH", "HOME", "DOCKER_HOST") if k in os.environ}
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        archive = Path(tmp) / "package"
        with archive.open("xb") as output, tempfile.TemporaryFile() as log:
            try:
                result = subprocess.run(command, stdout=output, stderr=log, timeout=1200, env=env)
            except subprocess.TimeoutExpired:
                subprocess.run(["docker", "rm", "-f", name], env=env, check=False)
                raise
            if result.returncode:
                log.seek(max(0, log.tell() - 700))
                raise ValueError(f"makepkg failed for {tag}: {log.read()!r}")
        validate(archive, path)
        target.hardlink_to(archive)
