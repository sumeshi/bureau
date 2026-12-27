"""Check the supplemental notices shipped with Bureau."""

import gzip
import hashlib
from pathlib import Path
import tomllib
import unittest


ROOT = Path(__file__).resolve().parents[1]
NOTICES = ROOT / "archiso/airootfs/usr/share/licenses/bureau"


class NoticeTests(unittest.TestCase):
    def test_bureau_license_matches_repository(self):
        self.assertEqual((NOTICES / "LICENSE").read_bytes(), (ROOT / "LICENSE").read_bytes())

    def test_ntfs_runtime_notices_match_reviewed_bundles(self):
        tools = tomllib.loads((ROOT / "manifests/tools.lock.toml").read_text())
        # Recheck embedded libraries, even when only the release asset changes.
        for name, digest in {
            "ntfsdump": "8825ba7e270b474c30aa886c0b5d582112d6afe13dfa88e828137f3dea0be5a9",
            "ntfsfind": "b22408642bece5d60fbdfdd049aaee54394ee36f4d2496149cd75a1a6aea497c",
        }.items():
            self.assertEqual(tools[name]["sha256"], digest)
        folder = NOTICES / "ntfs"
        for name, credit in {
            "Nuitka-4.4.4-LICENSE.txt": "GNU AFFERO GENERAL PUBLIC LICENSE",
            "Nuitka-4.4.4-LICENSE-RUNTIME.txt": "Nuitka Runtime Library Exception",
            "Nuitka-Zstd.txt": "Facebook, Inc.",
            "libffi-3.4.6-LICENSE.txt": "Anthony Green, Red Hat, Inc",
        }.items():
            self.assertIn(credit, (folder / name).read_text())
        rust = gzip.decompress((folder / "rust-COPYRIGHT-library.html.gz").read_bytes())
        self.assertEqual(hashlib.sha256(rust).hexdigest(),
                         "6ff267b906703be75054cd9148037ad347f3afa78f189108e60bd9933a0e3766")

    def test_noto_notices_match_font_families(self):
        sources = (NOTICES / "NOTICE").read_text()
        for project in ("latin-greek-cyrillic", "symbols"):
            with self.subTest(project=project):
                notice = (NOTICES / "noto" / f"{project}-OFL.txt").read_text()
                url = f"https://github.com/notofonts/{project}"
                self.assertIn(url, sources)
                self.assertIn(f"Copyright 2022 The Noto Project Authors ({url})", notice)
                self.assertIn("SIL OPEN FONT LICENSE Version 1.1", notice)
                self.assertIn("DISCLAIMER", notice)

    def test_database_browser_notices(self):
        browser = NOTICES / "sqlitebrowser"
        for name, credit in {
            "LICENSE": "DB Browser for SQLite",
            "LICENSE-GPL-3.0": "GNU GENERAL PUBLIC LICENSE",
            "LICENSE-MPL-2.0": "Mozilla Public License Version 2.0",
            "LICENSE-MIT": "Anton Zhiyanov",
            "LICENSE-PLUGINS": "LibTIFF",
            "libs/json/LICENSE.MIT": "Niels Lohmann",
            "src/qdarkstyle/LICENSE.rst": "Creative Commons Attribution 4.0",
        }.items():
            with self.subTest(name=name):
                self.assertIn(credit, (browser / name).read_text())
