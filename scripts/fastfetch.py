"""Render the Horizon title and the Cyberlarge subtitle for Fastfetch."""

from io import BytesIO
from pathlib import Path
import subprocess

from PIL import Image

WIDTH = 68
HEIGHT = 7
SUBTITLE = Path(__file__).resolve().parents[1] / "branding/bureau.figlet"


def spans(projection):
    """Find runs of nontransparent rows or columns in a Pillow projection."""
    edges = [i for i, (a, b) in enumerate(zip([0] + projection, projection + [0])) if a != b]
    return list(zip(edges[::2], edges[1::2]))


def title_glyphs(logo):
    png = subprocess.check_output([
        "inkscape", "--export-type=png", "--export-filename=-", "--export-width=1600", logo,
    ])
    with Image.open(BytesIO(png)) as image:
        alpha = image.getchannel("A")
    rows = spans(alpha.getprojection()[1])
    if len(rows) != 2:
        raise ValueError("Expected two lines in the Horizon wordmark")
    top, bottom = rows[0]
    title = alpha.crop((0, top, alpha.width, bottom))
    columns = spans(title.getprojection()[0])
    if len(columns) != 6:
        raise ValueError("Expected six separate letters in the SIPDEP title")
    return [title.crop((x, 0, end, title.height)) for x, end in columns]


def symbol(a, b, c, d):
    """Choose an ASCII stroke from a 2x2 tile of alpha values in row order."""
    density = (a + b + c + d) / (4 * 255)
    if density < 0.14:
        return " "
    diagonal = a + d - b - c
    if abs(diagonal) > 0.52 * 255 and density < 0.84:
        return "/" if diagonal < 0 else "\\"
    if density > 0.8:
        return "#"
    if density > 0.63:
        return "X"
    if abs(a + c - b - d) > 0.65 * 255:
        return "|"
    if abs(a + b - c - d) > 0.6 * 255:
        return "=" if density > 0.4 else "-"
    return "+" if density > 0.28 else "-"


def render_title(glyphs):
    # Leave one column between letters and distribute rounding by largest remainder.
    available = WIDTH - len(glyphs) + 1
    total = sum(g.width for g in glyphs)
    widths, remainders = zip(*(divmod(g.width * available, total) for g in glyphs))
    widths = list(widths)
    order = sorted(range(len(widths)), key=remainders.__getitem__, reverse=True)
    for i in order[:available - sum(widths)]:
        widths[i] += 1

    rows = [[] for _ in range(HEIGHT)]
    for glyph, width in zip(glyphs, widths):
        pixels = glyph.resize((2 * width, 2 * HEIGHT), Image.Resampling.BOX).load()
        for y, row in zip(range(0, 2 * HEIGHT, 2), rows):
            row.append("".join(
                symbol(pixels[x, y], pixels[x + 1, y], pixels[x, y + 1], pixels[x + 1, y + 1])
                for x in range(0, 2 * width, 2)
            ))
    return [" ".join(row) for row in rows]


def generate(logo, destination):
    title = render_title(title_glyphs(logo))
    subtitle = SUBTITLE.read_text(encoding="ascii").splitlines()
    margin = " " * ((WIDTH - max(map(len, subtitle))) // 2)
    lines = ["$1" + line for line in title] + ["$2" + margin + line for line in subtitle]
    # Fastfetch treats a trailing newline as another logo row. Use its bottom padding instead.
    destination.write_text("\n".join(lines), encoding="ascii")
