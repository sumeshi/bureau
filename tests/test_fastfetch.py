from json import loads
from pathlib import Path
import tempfile
import unittest

from scripts.profile import fastfetch, wallpaper


class Fastfetch(unittest.TestCase):
    def test_stroke_direction_and_density(self):
        for tile, stroke in [
            ((0, 0, 0, 0), " "),
            ((255, 255, 255, 255), "#"),
            ((180, 180, 180, 180), "X"),
            ((255, 0, 0, 255), "\\"),
            ((0, 255, 255, 0), "/"),
            ((255, 0, 255, 0), "|"),
            ((255, 255, 0, 0), "="),
        ]:
            with self.subTest(tile=tile):
                self.assertEqual(fastfetch.symbol(*tile), stroke)

    def test_two_color_ascii_wordmark(self):
        with tempfile.TemporaryDirectory() as tmp:
            icon = Path(tmp) / "icon.svg"
            icon.write_bytes(wallpaper.wordmark())
            output = Path(tmp) / "bureau.txt"
            fastfetch.generate(icon, output)
            lines = output.read_text(encoding="ascii").split("\n")

        self.assertEqual([line[:2] for line in lines], ["$1"] * 7 + ["$2"] * 3)
        for line in lines[:7]:
            self.assertEqual(len(line[2:]), 68)
            self.assertRegex(line[2:], r"^[ #X|=/\\+-]+$")
            self.assertIn("#", line)
        subtitle = [line[2:] for line in lines[7:]]
        self.assertEqual(subtitle, [" " * 10 + row for row in
                                    fastfetch.SUBTITLE.read_text(encoding="ascii").splitlines()])

    def test_profile_fits_80_by_23_tmux_pane(self):
        source = wallpaper.ROOT / "archiso/airootfs/etc/xdg/fastfetch/config.jsonc"
        config = loads(source.read_text())
        logo = config["logo"]
        self.assertEqual(logo["color"], {"1": "light_white", "2": "light_black"})
        self.assertEqual(logo["position"], "top")
        padding = logo["padding"]
        self.assertEqual(2 * padding["left"] + fastfetch.WIDTH, 80)
        self.assertLessEqual(padding["left"] + fastfetch.WIDTH + padding["right"], 80)
        key = config["display"]["key"]
        title = config["modules"][0]["format"]
        self.assertEqual(len(title) - len(title.lstrip()), key["paddingLeft"])
        self.assertLessEqual(key["width"] + len("1023.99 MiB / 1023.99 GiB"), 80)
        # Leave one line each for the invocation and the next shell prompt.
        rows = padding["top"] + 10 + padding["bottom"] + len(config["modules"])
        self.assertLessEqual(rows + 2, 23)
