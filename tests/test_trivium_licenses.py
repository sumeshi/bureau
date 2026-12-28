"""Offline tests for Trivium's Ubuntu license supplement."""

from hashlib import sha256
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts.sources import collect_inputs, trivium_appimage as app, trivium_licenses as licenses, ubuntu_sources


class AppImageInputs(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.trivium = self.root / "opt/bureau/trivium"
        self.trivium.mkdir(parents=True)
        (self.trivium / "sample.AppImage").write_bytes(b"hsqs" + bytes(24) + b"\x04\x00\x00\x00")
        (self.trivium / "LICENSE").write_bytes(b"license")
        self.credits = "sample-bin:amd64 1: https://launchpad.net/ubuntu/+source/sample/1\n"
        (self.trivium / "THIRD_PARTY_LICENSES.txt").write_text(self.credits)
        self.paths = {"usr/lib/loader.a", "usr/lib/Example.typelib", "usr/share/glib-2.0/schemas/example.xml"}

    def test_include_data_and_static_libraries_and_compare_embedded_notices(self):
        files = self.paths | app.APPLICATION | app.GENERATED.keys() | {"usr/share/doc/sample/copyright"}
        listing = "".join(f"-rw-r--r-- squashfs-root/{path}\n" for path in files)
        with patch.object(app.subprocess, "check_output", side_effect=[b"license", self.credits.encode(), listing]):
            paths = app.inputs(self.trivium)
        self.assertEqual(paths, self.paths)
        contents = [f"{path} libs/sample-bin" for path in paths]
        self.assertEqual(len(list(ubuntu_sources.mapping(paths, self.credits, contents))), 3)
        with patch.object(app.subprocess, "check_output", side_effect=[b"license", b"stale"]):
            with self.assertRaisesRegex(ValueError, "THIRD_PARTY_LICENSES.txt differ"):
                app.inputs(self.trivium)

    def test_reused_ubuntu_sources_must_cover_every_input_and_match_the_dsc(self):
        table = f"{app.PREFIX}/evidence/ubuntu/libraries.tsv"
        folder = f"{app.PREFIX}/sources/ubuntu/sample/"
        source = folder + "sample-1.tar"
        header = "# source\nappimage_file\tbinary\tsource\tversion\n"
        rows = [f"{name}\tsample-bin\tsample\t1\n" for name in sorted(self.paths)]
        digest = sha256(b"data").hexdigest()
        entries = {
            table: (header + "".join(rows)).encode(),
            f"{app.PREFIX}/RELINK.md": b"instructions",
            folder + "sample_1.dsc": f"Source: sample\nVersion: 1\nChecksums-Sha256:\n {digest} 4 sample-1.tar\n".encode(),
            source: b"data",
        }
        path = self.root / app.MATERIAL
        path.parent.mkdir()
        for change, message in [({}, None), ({source: b"wrong"}, "Changed Trivium dependency"),
                                ({source: b""}, "Missing Trivium dependency"),
                                ({table: (header + rows[0]).encode()}, "Unmapped Trivium inputs"),
                                ({table: entries[table] + rows[0].encode()}, "Unexpected Trivium Ubuntu record")]:
            with self.subTest(message=message), patch.object(app, "inputs", return_value=self.paths.copy()), \
                    patch.object(app, "GENERATED", {"test.cache": "sample"}):
                path.unlink(missing_ok=True)
                collect_inputs.tarball(path, {**entries, **change})
                if message:
                    with self.assertRaisesRegex(ValueError, message):
                        app.verify(self.root, self.root)
                else:
                    app.verify(self.root, self.root)


class TriviumLicenses(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.credits = self.root / licenses.CREDITS
        self.credits.parent.mkdir(parents=True)
        self.supplement = self.root / "materials" / licenses.MATERIAL
        self.supplement.parent.mkdir(parents=True)
        self.base = "base-files 12ubuntu4.7: https://launchpad.net/ubuntu/+source/base-files/12ubuntu4.7\n"
        self.base += "".join(f"{licenses.PREFIX}{n}.\n" for n in sorted(licenses.NAMES))

    def test_exceptions_are_scoped_to_each_license_paragraph(self):
        text = self.base + """
Upstream-Name: qdbm
License: LGPL-2.1+
 See `/usr/share/common-licenses/GPL-2.1'.

Upstream-Name: kbd
License: GPL-any
 See “/usr/share/common-licenses/GPL-*”.
"""
        index = licenses.index(text.encode()).decode()
        self.assertIn("qdbm\tLGPL-2.1+\tGPL-2.1\tLGPL-2.1", index)
        self.assertIn("kbd\tGPL-any\tGPL-*\tGPL-1, GPL-2, GPL-3", index)
        for changed in (text.replace("qdbm", "other"), text.replace("LGPL-2.1+", "GPL-2+"),
                        text.replace(" See", "\n See"), text.replace("GPL-*", "GPL-"),
                        text.replace("GPL-*", "GPL-4"), text.replace("GPL-*", "../GPL-2")):
            with self.assertRaisesRegex(ValueError, "Unresolved Trivium reference"):
                licenses.index(changed.encode())

    def test_changed_ubuntu_version_or_missing_references_stop_generation(self):
        with self.assertRaisesRegex(ValueError, "version"):
            licenses.index(self.base.replace("12ubuntu4.7", "12ubuntu4.8").encode())
        with self.assertRaisesRegex(ValueError, "coverage"):
            licenses.index(self.base.replace("GPL-1.", "GPL-2.").encode())

    def test_source_must_match_the_original_notice_and_dependency_hashes(self):
        project = self.root / "trivium.tar.gz"
        pins = ("Cargo.lock", "package-lock.json", "scripts/third_party_licenses.py")
        collect_inputs.tarball(project, {f"project/{name}": name.encode() for name in (*pins, "LICENSE")})
        (self.credits.parent / "LICENSE").write_bytes(b"LICENSE")
        header = "".join(f"{name} SHA256: {sha256(name.encode()).hexdigest()}\n" for name in pins)
        self.credits.write_text(header + f"Body SHA256: {sha256(b'body').hexdigest()}\nbody")
        licenses.verify_project(self.credits.parent, project)
        (self.credits.parent / "LICENSE").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "disagree for LICENSE"):
            licenses.verify_project(self.credits.parent, project)
        self.credits.write_text(self.credits.read_text() + "changed")
        with self.assertRaisesRegex(ValueError, "body checksum"):
            licenses.verify_project(self.credits.parent, project)

    def test_offline_check_binds_full_texts_to_unchanged_credits(self):
        self.credits.write_text(self.base)
        header = licenses.index(self.credits.read_bytes())
        source = self.root / "sample.tar"
        names = licenses.NAMES - licenses.LINKS.keys()
        collect_inputs.tarball(source, {f"base-files-{licenses.VERSION}/licenses/{n}": n.encode() for n in names})
        expected = b"".join(f"\n===== {licenses.PREFIX}{n} =====\n\n{licenses.LINKS.get(n, n)}\n".encode()
                            for n in sorted(licenses.NAMES))
        with patch.object(licenses, "TEXTS_SHA256", sha256(expected).hexdigest()):
            self.assertEqual(licenses.texts(source), expected)
            self.supplement.write_bytes(header + expected)
            licenses.verify(self.root, self.root / "materials")
            for stale in (expected, header + expected[:-1], header + expected.replace(b"GPL-2", b"GPL-3")):
                self.supplement.write_bytes(stale)
                with self.assertRaisesRegex(ValueError, "Stale or incomplete"):
                    licenses.verify(self.root, self.root / "materials")
            self.supplement.write_bytes(header + expected)
            self.credits.write_text(self.base + "Changed notice\n")
            with self.assertRaisesRegex(ValueError, "Stale or incomplete"):
                licenses.verify(self.root, self.root / "materials")
        with self.assertRaisesRegex(ValueError, "do not match"):
            licenses.texts(source)
