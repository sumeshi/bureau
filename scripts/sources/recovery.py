"""Restore obtainable inputs, checkpointing verified files in batches."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import tempfile

from ..release import redistribution as audit
from . import arch_sources, assemble_materials, collect_inputs, source_files, source_plan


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
