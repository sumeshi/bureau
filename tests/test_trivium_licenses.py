"""Offline tests for Trivium's Ubuntu license supplement."""

from hashlib import sha256
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import collect_inputs, trivium_licenses as licenses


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
