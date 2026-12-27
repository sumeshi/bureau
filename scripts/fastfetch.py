"""Render the two-line Horizon wordmark as a Fastfetch text logo."""

from io import BytesIO
import subprocess

from PIL import Image

# Unicode Braille dots 1 through 8, relative to the top left of a cell.
DOTS = ((0, 0), (0, 1), (0, 2), (1, 0), (1, 1), (1, 2), (0, 3), (1, 3))


def braille(mask, x, y):
    # Accept just under half coverage to keep the thin strokes of the subtitle.
    bits = sum(1 << i for i, (dx, dy) in enumerate(DOTS) if mask[x + dx, y + dy] >= 110)
    return chr(0x2800 + bits) if bits else " "


def generate(logo, destination):
    png = subprocess.check_output([
        "inkscape", "--export-type=png", "--export-filename=-", "--export-width=640", logo,
    ])
    with Image.open(BytesIO(png)) as image:
        alpha = image.getchannel("A")
    # Crop away the icon margins. A 40 × 6 grid leaves 26 columns for values
    # in an 80-column terminal. The two lines occupy four and two rows.
    dots = alpha.crop(alpha.getbbox()).resize((80, 24), Image.Resampling.BOX)
    mask = dots.load()
    lines = []
    for y in range(0, dots.height, 4):
        color = "$1" if y < 16 else "$2"
        row = "".join(braille(mask, x, y) for x in range(0, dots.width, 2))
        lines.append(color + row.rstrip())
    destination.write_text("\n".join(lines) + "\n", encoding="utf-8")
