"""Check the supplemental notices shipped with Bureau."""

from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
NOTICES = ROOT / "archiso/airootfs/usr/share/licenses/bureau"


class NoticeTests(unittest.TestCase):
    def test_bureau_license_matches_repository(self):
        self.assertEqual((NOTICES / "LICENSE").read_bytes(), (ROOT / "LICENSE").read_bytes())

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
