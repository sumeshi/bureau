"""Remove automatic crash submission from the pinned EZ Tools before NuGet restore."""

from pathlib import Path
import re


PROJECTS = ("EvtxECmd", "MFTECmd", "RECmd", "PECmd", "LECmd", "JLECmd", "RBCmd", "AmcacheParser")


def _remove(path, *patterns):
    data = path.read_bytes()
    for pattern in patterns:
        data, count = re.subn(rb"^[ \t]*" + pattern + rb"[ \t]*\r?\n", b"", data, flags=re.MULTILINE)
        if count != 1:
            raise ValueError(f"Expected one matching Exceptionless line in {path}, found {count}")
    if b"exceptionless" in data.lower():
        raise ValueError(f"Unexpected Exceptionless reference in {path}")
    return data


def prepare(src: Path):
    """Check every edit before writing any files. Keep the original local error handling."""
    edits = {}
    for name in PROJECTS:
        repo = "evtx" if name == "EvtxECmd" else name
        directory = src / repo / name
        project = directory / f"{name}.csproj"
        program = directory / "Program.cs"
        edits[project] = _remove(
            project, rb'<PackageReference Include="Exceptionless" Version="6\.[12]\.0" ?/>'
        )
        edits[program] = _remove(
            program,
            rb"using Exceptionless;",
            rb'ExceptionlessClient\.Default\.Startup\("[A-Za-z0-9]{40}"\);',
        )
    for path, data in edits.items():
        path.write_bytes(data)
