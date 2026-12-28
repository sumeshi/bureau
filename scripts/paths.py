"""Repository paths shared by the profile, source and release commands."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFESTS = ROOT / "manifests"
BUILD = ROOT / "build"
PROFILE = BUILD / "profile"
