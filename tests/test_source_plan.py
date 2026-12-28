"""Source tracking must work without a previous working directory."""

from contextlib import chdir
import hashlib
import io
from pathlib import Path
import subprocess
import tempfile
import tomllib
import unittest
from unittest.mock import patch

from scripts.sources import recovery
from scripts.release import redistribution as audit
from scripts.sources import source_plan as sources


class OriginTests(unittest.TestCase):
    def test_tracked_materials_have_origins(self):
        policy = tomllib.loads((audit.MANIFESTS / "redistribution.toml").read_text())
        tools = tomllib.loads((audit.MANIFESTS / audit.TOOLS).read_text())
        plan = sources.origins(policy, tools)
        self.assertEqual(plan.keys(), policy["materials"].keys())
        self.assertEqual(plan[f"materials/bureau-{policy['build_commit'][:7]}.tar.gz"],
                         ("git", policy["build_commit"]))
        self.assertEqual(plan["materials/NOTICE.txt"][0], "assemble")
        self.assertNotIn("retain", {method for method, _ in plan.values()})

    def test_untracked_ambiguous_and_unsafe_origins(self):
        name = "materials/source.tar"
        policy = dict(build_commit="a" * 40, materials={name: "b" * 64}, review={})
        for changes in ({}, {"retain": {name: "TODO"}},
                        {"material_urls": {name: "http://example.org/file"}},
                        {"retain": {name: "Reviewed credits"}, "material_urls": {name: "https://example.org"}},
                        {"materials": {"materials/../outside": "b" * 64}},
                        {"materials": {"materials/bureau-bbbbbbb.tar.gz": "b" * 64}}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                sources.origins({**policy, **changes}, {})

    def test_archive_fallback_requires_matching_package_and_epoch(self):
        path = "materials/arch/foo-bar-1:2.0-3.src.tar.gz"
        self.assertTrue(sources.arch_recipe(path).endswith("/foo-bar/-/tree/1-2.0-3"))
        self.assertIn("/libsigcplusplus/", sources.arch_recipe("materials/arch/libsigc++-2.12.2-1.src.tar.gz"))
        info = b"pkgbase = foo-bar\n\tpkgver = 2.0\n\tpkgrel = 3\n\tepoch = 1\n"
        with patch.object(sources, "urlopen", return_value=io.BytesIO(info)):
            sources.check_recipe(path)
        with patch.object(sources, "urlopen", return_value=io.BytesIO(info.replace(b"epoch = 1", b"epoch = 2"))):
            with self.assertRaisesRegex(ValueError, "metadata mismatch"):
                sources.check_recipe(path)

    def test_profile_requires_nonempty_notices(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            policy = {"review": {"tool/demo": {"notices": ["COPYING", "materials/NOTICE.txt"]}}}
            with self.assertRaises(ValueError):
                sources.check_profile(root, policy)
            (root / "COPYING").write_text("credit")
            self.assertEqual(sources.check_profile(root, policy), (1, 0))

    def test_rebuild_from_git_checks_sha_without_a_cache(self):
        with tempfile.TemporaryDirectory() as tmp, chdir(tmp):
            subprocess.run(["git", "init", "-q"], check=True)
            Path("fixture").write_text("source")
            subprocess.run(["git", "add", "fixture"], check=True)
            subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.org",
                            "commit", "-qm", "Fixture"], check=True)
            path = Path(tmp) / "archive.tar.gz"
            commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
            expected = subprocess.check_output(["git", "archive", "--format=tar.gz", "--prefix=bureau/", commit])
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                recovery.acquire(path, "git", commit, "0" * 64)
            self.assertFalse(path.exists())
            recovery.acquire(path, "git", commit, hashlib.sha256(expected).hexdigest())
            self.assertEqual(path.read_bytes(), expected)

    def test_missing_retained_inputs_do_not_block_downloads(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(recovery, "acquire") as fetch:
            plan = {"materials/NOTICE": ("retain", "Edited notice"),
                    "materials/input": ("fetch", "https://example.org/input")}
            recovery.restore(Path(tmp), plan, {"materials/input": "sha"})
            fetch.assert_called_once_with(Path(tmp) / "materials/input", "fetch", "https://example.org/input", "sha")
