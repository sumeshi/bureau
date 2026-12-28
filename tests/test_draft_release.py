"""Exercise draft-only uploads without contacting GitHub."""

import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.release import draft_release as release


class DraftTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.image = self.folder / "sipdep-bureau-xfce-2026.12.27-x86_64.iso"
        self.image.write_bytes(b"checked image")
        (self.folder / "inventory.json").write_text(json.dumps({
            "image_sha256": hashlib.sha256(self.image.read_bytes()).hexdigest(),
            "components": {"image": {}}, "files": {"license": "a" * 64},
        }))
        self.env = dict(GITHUB_REF="refs/heads/main", GITHUB_SHA="a" * 40, GITHUB_REPOSITORY="owner/repo",
                        GITHUB_STEP_SUMMARY=str(self.folder / "summary"))
        self.existing = dict(id=1, draft=True, published_at=None, assets=[], tag_name="2026.12.27",
                             target_commitish="b" * 40, html_url="https://github.com/owner/repo/releases")
        self.edit = None
        self.uploaded = []

    def github(self, *args, payload=None):
        if args[0] == "release":
            self.assertEqual(args[:5], ("release", "upload", "2026.12.27", "--repo", "owner/repo"))
            for name in args[5:]:
                path = Path(name)
                self.uploaded.append(path.name)
                self.existing["assets"].append(dict(name=path.name, size=path.stat().st_size,
                    state="uploaded", digest="sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()))
            return ""
        if "git/ref" in args[1]:
            return "a" * 40
        if "--paginate" in args:
            return "1" if self.existing.get("id") else ""
        if payload is not None:
            self.assertIs(payload["draft"], True)
            self.edit = args[args.index("--method") + 1]
            self.existing.update(payload, id=1)
        return json.dumps(self.existing)

    def stage(self):
        with patch.dict(os.environ, self.env), patch.object(release, "gh", self.github):
            release.stage(self.folder)

    def test_reuse_empty_draft(self):
        self.stage()
        self.assertEqual(self.edit, "PATCH")
        self.assertEqual(self.existing["target_commitish"], self.env["GITHUB_SHA"])
        self.assertCountEqual(self.uploaded, [self.image.name, "inventory.json", "SHA256SUMS"])
        self.assertIn(self.image.name, (self.folder / "SHA256SUMS").read_text())

    def test_new_date_uses_unpublished_release(self):
        del self.existing["id"]
        self.stage()
        self.assertEqual(self.edit, "POST")
        self.assertTrue(self.existing["draft"])

    def test_protect_published_releases_and_existing_assets(self):
        for settings in (dict(draft=False), dict(assets=[{"name": "reviewed.iso"}])):
            with self.subTest(settings=settings), patch.dict(self.existing, settings):
                with self.assertRaisesRegex(ValueError, "published or already"):
                    self.stage()
                self.assertIsNone(self.edit)
                self.assertFalse(self.uploaded)

    def test_reject_unchecked_image_or_wrong_ref(self):
        self.image.write_bytes(b"different image")
        with self.assertRaisesRegex(ValueError, "inventory"):
            self.stage()
        self.env["GITHUB_REF"] = "refs/heads/develop"
        with self.assertRaisesRegex(ValueError, "Only main"):
            self.stage()
        self.assertIsNone(self.edit)

    def test_release_job_is_main_only_and_uses_no_public_artifacts(self):
        workflow = (Path(__file__).resolve().parents[1] / ".github/workflows/release.yml").read_text()
        self.assertIn("branches: [main]", workflow)
        self.assertIn("github.ref == 'refs/heads/main'", workflow)
        self.assertIn("GH_TOKEN: ${{ github.token }}", workflow)
        self.assertIn("persist-credentials: false", workflow)
        self.assertNotRegex(workflow, r"upload-artifact|pull_request|secrets\.")
