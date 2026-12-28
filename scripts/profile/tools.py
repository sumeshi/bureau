"""Stage the locked Linux releases in a disposable archiso profile."""

from concurrent.futures import ThreadPoolExecutor
import hashlib
from http.client import IncompleteRead
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import tomllib
from urllib.error import HTTPError, URLError
from urllib.request import urlopen
import zipfile

from ..paths import BUILD, MANIFESTS, PROFILE, ROOT
from . import eztools, fastfetch, wallpaper, xfwm

LOCK = MANIFESTS / "tools.lock.toml"
CACHE = BUILD / "cache"


def verify(path, expected):
    with path.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != expected:
        raise ValueError(f"SHA-256 mismatch for {path.name}: {actual}")


def fetch_asset(url, part):
    """Retry transient transport failures. Each attempt starts with an empty file."""
    for attempt in range(4):
        delay = 2 ** (attempt + 1)
        try:
            with urlopen(url, timeout=90) as response, part.open("wb") as out:
                shutil.copyfileobj(response, out)
            return
        except (URLError, ConnectionError, TimeoutError, IncompleteRead) as error:
            if isinstance(error, HTTPError):
                error.close()
                if error.code not in (408, 429, 500, 502, 503, 504):
                    raise
                after = (error.headers or {}).get("Retry-After", "")
                if after.isdecimal():
                    delay = max(delay, int(after))
            elif isinstance(error, URLError) and not isinstance(error.reason, (ConnectionError, TimeoutError)):
                raise
            if attempt == 3 or delay > 90:
                raise
            print(f"Temporary download failure for {url}. Retrying in {delay}s.", flush=True)
            time.sleep(delay)


def asset(spec, download=False):
    # The digest also distinguishes files with common names such as LICENSE.
    if not re.fullmatch(r"[0-9a-f]{64}", spec["sha256"]) or not spec["url"].startswith("https://"):
        raise ValueError("Each asset needs a SHA-256 digest and an HTTPS URL")
    path = CACHE / spec["sha256"]
    if download and not path.exists():
        print(f"Fetching {spec['url']}", flush=True)
        CACHE.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
            part = Path(tmp) / "download"
            fetch_asset(spec["url"], part)
            verify(part, spec["sha256"])
            part.replace(path)
    else:
        verify(path, spec["sha256"])
    return path


def install_imhex(archive, dest, root):
    """Keep the native editor, plugins and patterns in the inventoried tool tree."""
    with tempfile.TemporaryFile() as raw:
        subprocess.run(["zstd", "-dc", archive], check=True, stdout=raw)
        raw.seek(0)
        with tarfile.open(fileobj=raw) as bundle:
            for entry in bundle:
                # These upstream submodules ship without their own license declarations.
                if entry.name.startswith(("usr/share/imhex/patterns/ffx/", "usr/share/imhex/patterns/bastion/")):
                    continue
                if not entry.isfile():
                    continue
                if (entry.name == "usr/bin/imhex" or
                        entry.name.startswith(("usr/lib/", "usr/share/imhex/", "usr/share/licenses/imhex/"))):
                    bundle.extract(entry, dest, filter="data")

    # The editor looks for plugins, resources and its shared library in the system prefix.
    library, = (dest / "usr/lib").glob("libimhex.so.*")
    for target in (library, dest / "usr/lib/imhex", dest / "usr/share/imhex"):
        link = root / target.relative_to(dest)
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(os.path.relpath(target, link.parent))


def install(name, tool, root):
    archive = asset(tool)
    dest = root / "opt/bureau" / name
    dest.mkdir(parents=True)
    if name == "imhex" and tool["url"].endswith(".pkg.tar.zst"):
        install_imhex(archive, dest, root)
    elif "file" in tool:
        shutil.copyfile(archive, dest / tool["file"])
    elif tool["url"].endswith(".zip"):
        with zipfile.ZipFile(archive) as bundle:
            for item in bundle.namelist():
                if Path(item).is_absolute() or ".." in Path(item).parts:
                    raise ValueError(f"Unsafe zip entry: {item}")
            bundle.extractall(dest)
    elif tool["url"].endswith((".tar.gz", ".tar.xz")):
        with tarfile.open(archive) as bundle:
            bundle.extractall(dest, filter="data")
    else:
        raise ValueError(f"Unknown asset format for {name}")

    for filename, spec in tool.get("files", {}).items():
        shutil.copyfile(asset(spec), dest / filename)

    notices = ROOT / "branding/licenses" / name
    if notices.is_dir():
        shutil.copytree(notices, dest, dirs_exist_ok=True)

    bindir = root / "usr/local/bin"
    bindir.mkdir(parents=True, exist_ok=True)
    for command, filename in tool["commands"].items():
        target = dest / filename
        if not target.is_file() or not target.resolve().is_relative_to(dest.resolve()):
            raise ValueError(f"Invalid executable for {command}: {filename}")
        target.chmod(0o755)
        (bindir / command).symlink_to(os.path.relpath(target, bindir))


def copy_profile(profile, *, fast=False):
    shutil.copytree(ROOT / "archiso", profile, symlinks=True)
    if fast:
        # Only the private validation profile gets lower compression levels.
        override = profile / "airootfs/etc/mkinitcpio.conf.d/validation.conf"
        override.write_text('COMPRESSION_OPTIONS=("-T1" "-1")\n')


def stage(tools, *, fast=False):
    BUILD.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=BUILD) as work:
        profile = Path(work) / "profile"
        copy_profile(profile, fast=fast)
        root = profile / "airootfs"
        xfwm.generate(root / "usr/share/themes/Bureau/xfwm4")
        background = root / "usr/share/backgrounds/bureau.png"
        background.parent.mkdir(parents=True)
        shutil.copyfile(ROOT / "branding/wallpaper.png", background)
        logo = root / "usr/share/icons/hicolor/scalable/apps/sipdep-bureau-logo.svg"
        logo.parent.mkdir(parents=True, exist_ok=True)
        logo.write_bytes(wallpaper.wordmark())
        fastfetch.generate(logo, root / "etc/xdg/fastfetch/bureau.txt")
        eztools.install(root, asset)
        for name, tool in tools.items():
            print(f"Staging {name}", flush=True)
            install(name, tool, root)
        # Keep Electron's English UI resources, including the fallback locale.
        for pack in (root / "opt/bureau/vscodium/locales").glob("*.pak"):
            if not pack.name.startswith("en-"):
                pack.unlink()
        extensions = root / "opt/bureau/vscodium/resources/app/extensions"
        shutil.copytree(ROOT / "branding/theme-bureau", extensions / "theme-bureau")
        shutil.copyfile(LOCK, root / "opt/bureau" / LOCK.name)
        # Start each build with just the selected tools, even after removals.
        if PROFILE.exists():
            PROFILE.rename(Path(work) / "previous")
        profile.rename(PROFILE)


def main(action):
    with LOCK.open("rb") as stream:
        tools = tomllib.load(stream)
    if action in ("profile", "profile-fast"):
        stage(tools, fast=action == "profile-fast")
    elif action in ("fetch", "verify"):
        specs = [spec for tool in tools.values()
                 for spec in (tool, *tool.get("files", {}).values(), *tool.get("sources", {}).values())]
        specs.extend(spec for _, spec in eztools.inputs(eztools.read_lock()))
        with ThreadPoolExecutor(max_workers=6) as workers:
            list(workers.map(lambda spec: asset(spec, download=action == "fetch"), specs))
        print(f"Verified {len(specs)} locked inputs")
    elif action == "sources":
        for tool in tools.values():
            for filename, spec in tool.get("sources", {}).items():
                if Path(filename).name != filename:
                    raise ValueError(f"Invalid source filename: {filename}")
                (ROOT / "out").mkdir(exist_ok=True)
                shutil.copyfile(asset(spec), ROOT / "out" / filename)
    else:
        raise SystemExit("Expected fetch, verify, profile, profile-fast or sources")


if __name__ == "__main__":
    try:
        main(sys.argv[1])
    except (OSError, ValueError, tarfile.TarError, zipfile.BadZipFile, subprocess.SubprocessError) as exc:
        raise SystemExit(f"tools: {exc}") from exc
