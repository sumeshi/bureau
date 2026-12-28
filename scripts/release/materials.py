"""Handle the source and notice ZIPs that travel with a Bureau ISO."""

import hashlib
from pathlib import Path
import shutil
import stat
import tempfile
import zipfile


def bundle(folder, materials, limit=2**31):
    """Store precompressed inputs in independent ZIPs below GitHub's asset limit."""
    output = folder / "sources"
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite {output}")
    pending = sorted(materials, reverse=True)
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        number = 0
        while pending:
            number += 1
            path = Path(temp) / f"sources-{number:02d}.zip"
            with zipfile.ZipFile(path, "x", strict_timestamps=False) as archive:
                # Reserve space for the end record, both headers and both filenames.
                size = 22
                while pending:
                    name = pending[-1]
                    file = folder / name
                    cost = file.stat().st_size + 76 + 2 * len(name.encode())
                    if size + cost >= limit:
                        if not archive.filelist:
                            raise ValueError(f"Material too large for one GitHub asset: {name}")
                        break
                    archive.write(file, name)
                    size += cost
                    pending.pop()
            if path.stat().st_size >= limit:
                raise ValueError(f"ZIP exceeds the GitHub asset limit: {path}")
        Path(temp).rename(output)
    return output


def unpack(path, folder, expected, *, reuse=False):
    """Publication checks every entry. Reuse copies only matching files that are missing."""
    with zipfile.ZipFile(path) as archive:
        if not any(not item.is_dir() for item in archive.infolist()):
            raise ValueError(f"Empty source ZIP: {path}")
        for item in archive.infolist():
            name = item.filename
            parts = name.rstrip("/").split("/")
            kind = stat.S_IFMT(item.external_attr >> 16)
            if (parts[0] != "materials" or any(p in ("", ".", "..") for p in parts)
                    or "\\" in name or name != item.orig_filename):
                raise ValueError(f"Invalid ZIP path: {name}")
            if item.is_dir() and kind in (0, stat.S_IFDIR) and (reuse or any(p.startswith(name) for p in expected)):
                continue
            if reuse and name not in expected:
                continue
            if name not in expected or kind not in (0, stat.S_IFREG) or not item.file_size:
                raise ValueError(f"Unexpected ZIP entry: {name}")
            target = folder / name
            if target.resolve() != target.absolute():
                raise ValueError(f"Symlink in destination: {name}")
            if reuse and target.exists():
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(item) as source, tempfile.TemporaryDirectory(dir=target.parent) as tmp:
                part = Path(tmp) / "part"
                with part.open("wb") as dest:
                    shutil.copyfileobj(source, dest)
                if reuse:
                    with part.open("rb") as stream:
                        if hashlib.file_digest(stream, "sha256").hexdigest() != expected[name]:
                            continue
                target.hardlink_to(part)
