"""Exercise both sides of the publication decision without a GitHub token."""

from contextlib import chdir
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from scripts.release import prepare_release as prepare
from scripts.release import publish_release as publish
from scripts.release import redistribution as audit


def sha(data):
    return hashlib.sha256(data).hexdigest()


class Publication(unittest.TestCase):
    tag = "2026.12.27"
    ref = "refs/tags/" + tag
    revision = "a" * 40
    image = f"sipdep-bureau-xfce-{tag}-x86_64.iso"

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.folder = self.root / "runner"
        self.folder.mkdir()
        self.report = {"image_sha256": sha(b"ISO"), "components": {"image": {}}, "arch_candidates": {},
                       "files": {f"opt/bureau/{n}": audit.digest(audit.MANIFESTS / n)
                                 for n in (audit.TOOLS, audit.EZTOOLS)}}
        for lock in (audit.TOOLS, audit.EZTOOLS):
            (self.root / lock).write_bytes((audit.MANIFESTS / lock).read_bytes())
        (self.root / "redistribution.toml").write_text(f"""
image_sha256 = "{sha(b'ISO')}"
build_commit = "{'b' * 40}"
[retain]
"materials/NOTICE.txt" = "Reviewed fixture notice"
[materials]
"materials/NOTICE.txt" = "{sha(b'notice')}"
[review.image]
license = "MIT"
basis = "Fixture"
notices = ["materials/NOTICE.txt"]
source_exemption = "MIT"
""")
        self.assets = {
            self.image: b"ISO",
            "inventory.json": (json.dumps(self.report, sort_keys=True, indent=2) + "\n").encode(),
            "SHA256SUMS": f"{sha(b'ISO')}  {self.image}\n".encode(),
        }
        self.bundle()
        self.release = dict(tag_name=self.tag, id=42, draft=True, published_at=None,
                            target_commitish="b" * 40, body="Highlights", html_url="fixture")
        self.writes = []

    def bundle(self, name="materials/NOTICE.txt", data=b"notice"):
        with zipfile.ZipFile(self.root / "source.zip", "w") as bundle:
            bundle.writestr(name, data)
        self.assets["source.zip"] = (self.root / "source.zip").read_bytes()

    def snapshot(self):
        return dict(self.release, assets=[
            dict(id=name, name=name, size=len(data), digest="sha256:" + sha(data), state="uploaded")
            for name, data in self.assets.items()
        ])

    def gh(self, *args, payload=None):
        if args[0] == "release":
            self.assertEqual(args[:3], ("release", "upload", self.tag))
            sums = Path(args[5])
            self.assertEqual(sums.name, "SHA256SUMS")
            self.assets[sums.name] = sums.read_bytes()
            self.writes.append("sums")
            return ""
        if "/commits/" in args[1]:
            return self.revision
        if "--paginate" in args:
            return "42"
        if payload:
            self.assertEqual(args[1], "repos/owner/repo/releases/42")
            self.assertIs(payload["draft"], False)
            self.assertIn("Highlights", payload["body"])
            self.release.update(payload, published_at="now")
            self.writes.append("publish")
        return json.dumps(self.snapshot())

    def run_release(self, ref=None):
        def download(repo, asset, path):
            path.write_bytes(self.assets[asset["id"]])

        def inventory(iso, policy):
            self.assertEqual(audit.digest(iso), self.report["image_sha256"])
            audit.check(self.report, policy, iso.parent / "materials", iso.parent)
            return self.report

        with patch.object(publish.github, "gh", self.gh), patch.object(publish, "check_build"), \
                patch.object(publish, "download", download), patch.object(audit, "inventory", inventory), \
                patch.object(audit, "MANIFESTS", self.root):
            publish.publish("owner/repo", ref or self.ref, self.revision, self.folder)

    def test_publishes_only_after_hashing_all_assets(self):
        self.run_release()
        self.assertEqual(self.writes, ["sums", "publish"])
        self.assertCountEqual(self.assets["SHA256SUMS"].decode().splitlines(),
                              [f"{sha(data)}  {name}" for name, data in self.assets.items()
                               if name != "SHA256SUMS"])

    def test_review_must_identify_the_build_commit(self):
        self.release["target_commitish"] = "c" * 40
        with self.assertRaisesRegex(ValueError, "build_commit"):
            self.run_release()
        self.assertFalse(self.writes)

    def test_prepare_adds_missing_sources_and_reruns_without_publishing(self):
        del self.assets["source.zip"]

        def gh(*args, payload=None):
            if "/git/ref/heads/main" in args[1]:
                return self.revision
            if args[0] == "release":
                self.assertEqual(args[:3], ("release", "upload", self.tag))
                self.assertNotIn("--clobber", args)
                asset = Path(args[5])
                self.assets[asset.name] = asset.read_bytes()
                self.writes.append("bundle")
                return ""
            self.assertIsNone(payload)
            return self.gh(*args)

        def reuse(repo, earlier, folder, pins):
            self.assertEqual(earlier, "2026.12.26")
            (folder / "materials").mkdir()
            (folder / "materials/NOTICE.txt").write_bytes(b"notice")

        with patch.object(publish.github, "gh", gh), patch.object(publish, "check_build"), \
                patch.object(publish, "download", lambda repo, asset, path: path.write_bytes(self.assets[path.name])), \
                patch.object(prepare, "reuse", reuse), patch.object(audit, "MANIFESTS", self.root), \
                patch.object(audit, "inventory", return_value=self.report):
            prepare.prepare("owner/repo", self.revision, self.tag, "2026.12.26", self.folder)
            with tempfile.TemporaryDirectory() as clean:
                prepare.prepare("owner/repo", self.revision, self.tag, "", Path(clean))
        self.assertTrue(self.release["draft"])
        self.assertEqual(self.writes, ["bundle"])

    def test_bad_ref_or_date(self):
        for ref in ("refs/heads/main", "refs/tags/2026.02.29", "refs/tags/2026.3.02"):
            with self.subTest(ref=ref), self.assertRaises(ValueError):
                self.run_release(ref)
        self.assertFalse(self.writes)

    def test_only_current_main_and_tag(self):
        for responses in (["b" * 40], [self.revision, "b" * 40]):
            with patch.object(publish.github, "gh", side_effect=responses), self.assertRaises(ValueError):
                publish.check_refs("owner/repo", self.tag, self.revision)

    def test_no_source_or_extra_assets(self):
        del self.assets["source.zip"]
        for other in ({}, {"other.iso": b"extra"}):
            with patch.dict(self.assets, other), self.assertRaisesRegex(ValueError, "source ZIP"):
                self.run_release()
        self.assertFalse(self.writes)

    def test_changed_material(self):
        self.bundle(data=b"wrong notice")
        with self.assertRaisesRegex(ValueError, "changed"):
            self.run_release()
        self.assertFalse(self.writes)

    def test_bad_archive_member(self):
        for name in ("../outside", "materials/../escape", "/materials/NOTICE.txt", "materials/extra"):
            self.bundle(name)
            with self.subTest(name=name), self.assertRaises(ValueError):
                publish.materials.unpack(self.root / "source.zip", self.folder, {"materials/NOTICE.txt"})
        self.assertFalse((self.root / "escape").exists())

    def test_escape_through_symlink_or_duplicate(self):
        entry = zipfile.ZipInfo("materials/NOTICE.txt")
        entry.external_attr = 0o120777 << 16
        self.bundle(entry)
        with self.assertRaises(ValueError):
            publish.materials.unpack(self.root / "source.zip", self.folder, {"materials/NOTICE.txt"})
        self.bundle()
        self.assets["copy.zip"] = self.assets["source.zip"]
        with self.assertRaises(FileExistsError):
            self.run_release()
        self.assertFalse(self.writes)

    def test_published_or_different_iso(self):
        with patch.dict(self.release, draft=False), self.assertRaises(ValueError):
            self.run_release()
        self.assets[self.image] = b"wrong"
        with self.assertRaisesRegex(ValueError, "ISO"):
            self.run_release()
        self.assertFalse(self.writes)

    def test_wrong_inventory(self):
        self.assets["inventory.json"] = b"{}"
        with self.assertRaisesRegex(ValueError, "inventory"):
            self.run_release()
        self.assertFalse(self.writes)

    def test_unexpected_sums_are_never_overwritten(self):
        self.assets["SHA256SUMS"] = b"manual changes"
        with self.assertRaisesRegex(ValueError, "SHA256SUMS"):
            self.run_release()
        self.assertFalse(self.writes)

    def test_draft_changes_during_verification(self):
        original = self.snapshot()
        with patch.object(publish.github, "find_release", return_value=original):
            self.assets["source.zip"] += b"changed"
            with self.assertRaisesRegex(ValueError, "changed during"):
                self.run_release()
        self.assertFalse(self.writes)

    def test_download_digest(self):
        def fake_download(args, stdout, check):
            stdout.write(b"bad")

        with patch.object(subprocess, "run", fake_download), self.assertRaisesRegex(ValueError, "Download"):
            publish.download("owner/repo", self.snapshot()["assets"][0], self.folder / self.image)


class BuildTests(unittest.TestCase):
    def test_post_build_review_only(self):
        def git(*args):
            return subprocess.check_output(["git", *args], text=True).strip()

        with tempfile.TemporaryDirectory() as tmp, chdir(tmp):
            git("init", "-q")
            git("config", "user.email", "test@example.org")
            git("config", "user.name", "Fixture")
            Path("manifests").mkdir()
            source = Path("manifests/tools.lock.toml")
            source.write_text("original")
            git("add", ".")
            git("commit", "-qm", "Build")
            build = git("rev-parse", "HEAD")
            Path("manifests/redistribution.toml").write_text("review")
            git("add", ".")
            git("commit", "-qm", "Record review")
            publish.check_build(build, git("rev-parse", "HEAD"))
            source.write_text("changed")
            git("commit", "-qam", "Change tool")
            with self.assertRaises(subprocess.CalledProcessError):
                publish.check_build(build, git("rev-parse", "HEAD"))


class MaterialTests(unittest.TestCase):
    def test_split_restore_and_reuse_without_overwriting(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "materials").mkdir()
            policy = {}
            for name in ("old", "keep", "changed", "new"):
                data = (name * 50).encode()
                path = f"materials/{name}"
                (folder / path).write_bytes(data)
                policy[path] = sha(data)
            output = publish.materials.bundle(folder, policy, limit=500)
            archives = sorted(output.glob("*.zip"))
            self.assertGreater(len(archives), 1)
            restored = folder / "clean"
            for path in archives:
                self.assertLess(path.stat().st_size, 500)
                publish.materials.unpack(path, restored, policy)
            self.assertEqual({k: audit.digest(restored / k) for k in policy}, policy)
            with self.assertRaises(FileExistsError):
                publish.materials.bundle(folder, policy)
            target = folder / "next"
            (target / "materials").mkdir(parents=True)
            (target / "materials/keep").write_text("local")
            del policy["materials/old"]
            policy["materials/changed"] = sha(b"replacement")
            for path in archives:
                publish.materials.unpack(path, target, policy, reuse=True)
            self.assertEqual((target / "materials/keep").read_text(), "local")
            self.assertEqual((target / "materials/new").read_bytes(), b"new" * 50)
            self.assertFalse((target / "materials/old").exists())
            self.assertFalse((target / "materials/changed").exists())

    def test_review_plan_flags_individual_and_file_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            prior = {"components": {"tool/cli": {"version": "1"}}, "files": {"notice": "old"}}
            report = {"image_sha256": "new", "components": {"tool/cli": {"version": "2"},
                      "arch/new": {}}, "files": {"notice": "new"}}
            policy = {"image_sha256": "old", "review": {"tool/cli": {}, "arch/removed": {}},
                      "materials": {"materials/NOTICE": "missing"}}
            plan = list(audit.review_plan(report, prior, policy, Path(tmp)))
            self.assertIn("components changed: tool/cli", plan)
            self.assertIn("files changed: notice", plan)
            self.assertIn("Review new component: arch/new", plan)
            self.assertIn("Remove stale review: arch/removed", plan)
            self.assertIn("Missing material: materials/NOTICE", plan)
