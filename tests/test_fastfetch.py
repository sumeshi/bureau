from json import loads
from pathlib import Path
import tempfile
import unittest

from PIL import Image

from scripts import fastfetch, wallpaper


class Fastfetch(unittest.TestCase):
    def test_braille_dot_order(self):
        dots = Image.new("L", (2, 4))
        self.assertEqual(fastfetch.braille(dots.load(), 0, 0), " ")
        for index, bit in enumerate((1, 8, 2, 16, 4, 32, 64, 128)):
            dots.putpixel((index % 2, index // 2), 255)
            self.assertEqual(fastfetch.braille(dots.load(), 0, 0), chr(0x2800 + bit))
            dots.putpixel((index % 2, index // 2), 0)

    def test_two_color_wordmark_fits_80_columns(self):
        source = wallpaper.ROOT / "archiso/airootfs/etc/xdg/fastfetch/config.jsonc"
        config = loads(source.read_text())
        logo = config["logo"]
        self.assertEqual(logo["color"], {"1": "light_white", "2": "light_black"})
        with tempfile.TemporaryDirectory() as tmp:
            icon = Path(tmp) / "icon.svg"
            icon.write_bytes(wallpaper.wordmark())
            output = Path(tmp) / "bureau.txt"
            fastfetch.generate(icon, output)
            lines = output.read_text(encoding="utf-8").splitlines()
        self.assertEqual([line[:2] for line in lines], ["$1"] * 4 + ["$2"] * 2)
        for line in lines:
            self.assertRegex(line[2:], r"^[ \u2801-\u28ff]*[\u2801-\u28ff]$")
        width = max(len(line[2:]) for line in lines)
        padding = logo["padding"]
        prefix = padding["left"] + width + padding["right"] + config["display"]["key"]["width"]
        self.assertLessEqual(prefix + len("1023.99 MiB / 1023.99 GiB"), 80)
