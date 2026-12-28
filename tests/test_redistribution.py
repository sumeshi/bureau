"""Exercise redistribution review with local fixtures and no network or guest code."""

import tarfile
import tempfile
import unittest
from pathlib import Path

from scripts.release import redistribution as audit


class InventoryTests(unittest.TestCase):
    def test_installed_dependencies_must_match_the_final_package_list(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("app", "dependency"):
                path = root / "var/lib/pacman/local" / name
                path.mkdir(parents=True)
                (path / "desc").write_text(f"%NAME%\n{name}\n\n%VERSION%\n2\n\n%LICENSE%\nMIT\n")
            entries = audit.packages(root, "app 2\ndependency 2\n")
            self.assertEqual(entries["arch/dependency"]["declared"], ["MIT"])
            for invalid in ("", "app 2", "app 2\ndependency 1", "app 2\napp 2\ndependency 2"):
                with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                    audit.packages(root, invalid)

    def test_ci_keeps_private_images_in_the_disposable_container(self):
        workflow = (audit.MANIFESTS.parent / ".github/workflows/iso.yml").read_text()
        self.assertIn("contents: read", workflow)
        self.assertIn("uses: ./.github/actions/build-iso", workflow)
        self.assertNotIn("draft:", workflow)
        build = (audit.MANIFESTS.parent / ".github/actions/build-iso/action.yml").read_text()
        self.assertIn("bash tests/iso.sh", build)
        self.assertIn("-m scripts.release.redistribution inventory", build)
        self.assertIn("default: 'false'", build)
        self.assertIn("refs/heads/main", build)
        self.assertNotRegex(build, r"upload-artifact|gh release|github.token")
        self.assertNotRegex(workflow, r"upload-artifact|gh release|contents: write|action-gh-release")


class ReviewTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.materials = self.root / "materials"
        self.materials.mkdir()
        self.archive = self.materials / "source.tar.gz"
        source = self.root / "sample.c"
        source.write_text("int main(void) { return 0; }")
        link = self.root / "alias.c"
        link.symlink_to(source.name)
        with tarfile.open(self.archive, "w:gz") as bundle:
            bundle.add(source, arcname="src/sample.c")
            bundle.add(link, arcname="src/alias.c")
        locks = {f"opt/bureau/{name}": audit.digest(audit.MANIFESTS / name)
                 for name in (audit.TOOLS, audit.EZTOOLS)}
        self.report = {
            "image_sha256": "a" * 64,
            "components": {"arch/sample": {"declared": ["GPL-2.0-only"]}},
            "files": {**locks, "usr/share/licenses/sample/COPYING": "b" * 64},
        }
        self.review = {
            "license": "GPL-2.0-only",
            "basis": "Sample upstream license and source reviewed for the test fixture.",
            "notices": ["usr/share/licenses/sample/COPYING"],
            "sources": {"materials/source.tar.gz": "src/sample.c"},
        }
        self.policy = {
            "image_sha256": self.report["image_sha256"],
            "materials": {"materials/source.tar.gz": audit.digest(self.archive)},
            "review": {"arch/sample": self.review},
        }

    def check(self):
        audit.check(self.report, self.policy, self.materials, self.root)

    def test_reviewed_fixture_and_new_component(self):
        self.check()
        self.report["components"]["tool/unreviewed"] = {}
        with self.assertRaisesRegex(ValueError, "unreviewed"):
            self.check()

    def test_trivium_requires_a_current_supplement_even_when_pins_match(self):
        self.report["components"]["tool/trivium"] = {}
        review = self.policy["review"]["tool/trivium"] = dict(self.review)
        with self.assertRaisesRegex(ValueError, "Missing Trivium notice records"):
            self.check()
        credits = audit.trivium_licenses.CREDITS
        supplement = "materials/" + audit.trivium_licenses.MATERIAL
        review["notices"] = [credits, supplement]
        for name in (credits, supplement):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("Old notices")
        self.report["files"][credits] = audit.digest(self.root / credits)
        self.policy["materials"][supplement] = audit.digest(self.root / supplement)
        with self.assertRaisesRegex(ValueError, "base-files version"):
            self.check()

    def test_changed_image_and_stale_lock(self):
        self.policy["image_sha256"] = ""
        with self.assertRaisesRegex(ValueError, "exact ISO"):
            self.check()
        self.policy["image_sha256"] = self.report["image_sha256"]
        self.report["files"]["opt/bureau/tools.lock.toml"] = "c" * 64
        with self.assertRaisesRegex(ValueError, "Stale"):
            self.check()

    def test_incomplete_or_conflicting_review(self):
        for field, value in (
            ("license", "unknown"), ("basis", " "), ("notices", []),
            ("notices", ["../COPYING"]), ("notices", ["materials/source.tar.gz"]),
            ("sources", {}), ("sources", {"materials/source.tar.gz": "../sample.c"}),
            ("sources", {"materials/source.tar.gz": "src/alias.c"}),
            ("sources", {"materials/source.tar.gz": "missing.c"}), ("source_exemption", "MIT"),
        ):
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                self.policy["review"]["arch/sample"] = {**self.review, field: value}
                self.check()

    def test_copyleft_declaration_prevents_source_exemption(self):
        self.review.pop("sources")
        self.review.update(license="MIT", source_exemption="No source duty under MIT.")
        self.policy["materials"].clear()
        self.archive.unlink()
        with self.assertRaisesRegex(ValueError, "corresponding source"):
            self.check()
        self.report["components"]["arch/sample"]["declared"] = ["MIT"]
        self.check()

    def test_sleepycat_requires_the_berkeley_db_source(self):
        self.report["components"]["arch/sample"]["declared"] = ["Sleepycat"]
        self.review.update(license="Sleepycat")
        self.check()
        self.review.pop("sources")
        self.review["source_exemption"] = "No modifications"
        with self.assertRaisesRegex(ValueError, "corresponding source"):
            self.check()

    def test_missing_changed_or_unlisted_material(self):
        self.archive.write_text("different content")
        with self.assertRaisesRegex(ValueError, "changed"):
            self.check()
        self.policy["materials"]["materials/source.tar.gz"] = audit.digest(self.archive)
        with self.assertRaises(tarfile.ReadError):
            self.check()
        self.archive.unlink()
        with self.assertRaisesRegex(ValueError, "Missing"):
            self.check()
        self.archive.symlink_to("../sample.c")
        with self.assertRaisesRegex(ValueError, "symlink"):
            self.check()
