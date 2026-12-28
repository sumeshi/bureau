"""Incremental redistribution checks for reviewed Arch packages."""

import io
import tarfile
import tempfile
import tomllib
import unittest
from pathlib import Path

from scripts.release import redistribution as rd


class ArchReviewTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.materials = self.root / "materials"
        self.notice = "usr/share/licenses/example/LICENSE"
        self.entry = {"base": "example", "version": "1-1", "declared": ["MIT"],
                      "mtree_sha256": "a" * 64}
        self.report = {
            "image_sha256": "b" * 64,
            "components": {"arch/example": self.entry},
            "files": {self.notice: "c" * 64, **{
                f"opt/bureau/{lock}": rd.digest(rd.MANIFESTS / lock)
                for lock in (rd.TOOLS, rd.EZTOOLS)
            }},
        }
        self.group = {"license": "MIT", "basis": "Reviewed fixture",
                      "source_exemption": "MIT permits binary redistribution with notices"}
        self.policy = {"image_sha256": self.report["image_sha256"], "materials": {},
                       "review": {}, "arch_group": [self.group]}
        self.pin()

    def pin(self):
        self.group["packages"] = {"arch/example": rd.arch_candidates(self.report)["arch/example"]["pin"]}

    def check(self):
        rd.check(self.report, self.policy, self.materials, self.root)

    def test_unchanged_package_can_be_reused_after_image_review(self):
        self.check()
        self.report["image_sha256"] = "d" * 64
        with self.assertRaisesRegex(ValueError, "exact ISO"):
            self.check()
        self.policy["image_sha256"] = self.report["image_sha256"]
        self.check()

    def test_changes_require_review(self):
        for key, value in (("version", "2-1"), ("declared", ["BSD-3-Clause"]), ("mtree_sha256", "e" * 64)):
            with self.subTest(key=key):
                old = self.entry[key]
                self.entry[key] = value
                with self.assertRaisesRegex(ValueError, "Stale"):
                    self.check()
                self.entry[key] = old
        self.report["files"][self.notice] = "f" * 64
        with self.assertRaisesRegex(ValueError, "Stale"):
            self.check()

    def test_unreviewed_items_do_not_inherit_approval(self):
        for key in ("arch/added", "tool/added"):
            self.report["components"][key] = self.entry.copy()
            with self.assertRaisesRegex(ValueError, "unreviewed"):
                self.check()
            del self.report["components"][key]
        self.policy["review"]["arch/example"] = {}
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            self.check()

    def test_missing_notice_is_not_approved(self):
        del self.report["files"][self.notice]
        with self.assertRaisesRegex(ValueError, "ineligible"):
            self.check()

    def test_individual_review_for_missing_or_ambiguous_metadata(self):
        for terms in ([], ["custom"], ["GPL"], ["LicenseRef-Example"], ["MIT", "ISC"], ["MIT OR ISC"]):
            with self.subTest(terms=terms):
                self.entry["declared"] = terms
                self.assertFalse(rd.arch_candidates(self.report))
        self.entry["declared"] = ["MIT"]
        del self.entry["mtree_sha256"]
        self.assertFalse(rd.arch_candidates(self.report))

    def test_draft_excludes_unchanged_packages_and_cannot_authorize_distribution(self):
        def draft():
            self.report["arch_candidates"] = rd.arch_candidates(self.report)
            return tomllib.loads("\n".join(rd.arch_review_plan(self.report, self.policy)))

        self.assertEqual(draft(), {})
        self.entry["version"] = "2-1"
        self.policy.update(draft())
        with self.assertRaisesRegex(ValueError, "Missing basis"):
            self.check()
        self.policy["arch_group"][0]["basis"] = "Fixture"
        with self.assertRaisesRegex(ValueError, "Missing corresponding source"):
            self.check()
        self.policy["arch_group"][0]["source_exemption"] = "Fixture"
        self.check()

    def test_package_and_shared_notice_changes_invalidate_the_pin(self):
        for notice in ("usr/share/doc/example/COPYING", "usr/share/licenses/spdx/Apache-2.0.txt",
                       "usr/share/licenses/bureau/example/NOTICE"):
            with self.subTest(notice=notice):
                self.entry["declared"] = ["Apache-2.0"]
                self.group["license"] = "Apache-2.0"
                self.report["files"]["usr/share/licenses/spdx/Apache-2.0.txt"] = "a" * 64
                self.report["files"][notice] = "a" * 64
                self.pin()
                self.check()
                self.report["files"][notice] = "b" * 64
                with self.assertRaisesRegex(ValueError, "Stale"):
                    self.check()

    def test_malformed_group_or_different_license_is_rejected(self):
        for field, value in (("sources", {}), ("notices", "path"), ("packages", {}), ("license", "ISC")):
            with self.subTest(field=field):
                self.policy["arch_group"] = [{**self.group, field: value}]
                with self.assertRaises(ValueError):
                    self.check()

    def test_split_package_credits_and_original_directory_case(self):
        self.entry["base"] = "suite"
        paths = ["usr/share/licenses/Example/LICENSE.txt", "usr/share/doc/suite/COPYING"]
        self.report["files"] = dict.fromkeys(paths, "a" * 64)
        self.report["files"]["usr/share/doc/suite/README"] = "b" * 64
        candidate = rd.arch_candidates(self.report)["arch/example"]
        self.assertEqual(candidate["notices"], sorted(paths))
        self.report["files"][paths[1]] = "c" * 64
        self.assertNotEqual(rd.arch_candidates(self.report)["arch/example"]["pin"], candidate["pin"])

    def test_source_required_and_checked(self):
        self.entry["declared"] = ["GPL-2.0-only"]
        self.group["license"] = "GPL-2.0-only"
        del self.report["files"][self.notice]
        self.report["files"]["usr/share/licenses/spdx/GPL-2.0-only.txt"] = "c" * 64
        self.report["components"]["arch/example-libs"] = self.entry.copy()
        self.pin()
        pins = rd.arch_candidates(self.report)
        self.group["packages"]["arch/example-libs"] = pins["arch/example-libs"]["pin"]
        with self.assertRaisesRegex(ValueError, "Missing corresponding source"):
            self.check()
        del self.group["source_exemption"]
        with self.assertRaisesRegex(ValueError, "Missing material"):
            self.check()
        archive = self.materials / "arch/example-1-1.src.tar.gz"
        archive.parent.mkdir(parents=True)
        with tarfile.open(archive, "w:gz") as output:
            item = tarfile.TarInfo("example/PKGBUILD")
            item.size = 1
            output.addfile(item, io.BytesIO(b"x"))
        self.policy["materials"]["materials/arch/example-1-1.src.tar.gz"] = rd.digest(archive)
        self.check()
        archive.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "changed"):
            self.check()
