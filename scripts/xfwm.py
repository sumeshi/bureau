"""Generate SIPDEP Bureau's native Xfwm4 window frames and controls."""

from pathlib import Path
import sys

TITLE = "#181B29"
INACTIVE = "#11111B"
TEXT = "#E8EAF2"
MUTED = "#9AA0B0"
EDGE = "#626A87"
QUIET = "#262938"
HEIGHT = 22
WIDTH = 26
BORDER = 4
CORNER = 16


def write_xpm(dest, name, rows, palette):
    """Write a one-character-per-pixel XPM with just the colors in use."""
    colors = [f"{key} c {color}" for key, color in palette.items() if any(key in row for row in rows)]
    data = [f"{len(rows[0])} {len(rows)} {len(colors)} 1", *colors, *rows]
    body = ",\n".join(f'"{row}"' for row in data)
    symbol = name.replace("-", "_")
    (dest / f"{name}.xpm").write_text(f"/* XPM */\nstatic char *{symbol}[] = {{\n{body}\n}};\n")


def frame(dest, state):
    """Outline the window without reducing the resize area."""
    active = state == "active"
    palette = {".": TITLE if active else INACTIVE, "|": EDGE if active else QUIET, " ": "None"}

    def write(part, rows):
        write_xpm(dest, f"{part}-{state}", rows, palette)

    for index in range(1, 6):
        write(f"title-{index}", ["||||"] + ["...."] * (HEIGHT - 1))
    edge = "|" + "." * (BORDER - 1)
    write("bottom", ["...."] * (BORDER - 1) + ["||||"])
    for side in ("left", "right"):
        # The transparent area gives a generous diagonal resize handle.
        corner = [edge.ljust(CORNER)] * (CORNER - BORDER)
        corner += [edge.ljust(CORNER, ".")] * (BORDER - 1) + ["|" * CORNER]
        top = ["|" * 8] + [edge.ljust(8, ".")] * (HEIGHT - 1)
        for part, rows in (("top-" + side, top), (side, [edge] * 4), ("bottom-" + side, corner)):
            write(part, rows if side == "left" else [row[::-1] for row in rows])


def glyph(name):
    """Draw controls on a centered 10 px grid. '+' softens diagonal strokes."""
    pixels = [["."] * 10 for _ in range(10)]

    def rect(x, y, w, h, color="#"):
        for row in pixels[y:y + h]:
            row[x:x + w] = [color] * w

    def box(x, y, size):
        rect(x, y, size, size)
        rect(x + 1, y + 1, size - 2, size - 2, ".")

    if name == "menu":
        for y in (1, 4, 7):
            rect(0, y, 10, 1)
    elif name == "hide":
        rect(0, 8, 10, 1)
    elif name == "maximize":
        box(0, 0, 10)
    elif name == "maximize-toggled":
        box(2, 0, 8)
        rect(0, 2, 8, 8, ".")
        box(0, 2, 8)
    elif name == "close":
        for y in range(10):
            for x in range(10):
                delta = min(abs(x - y), abs(x + y - 9))
                pixels[y][x] = "#+."[min(delta, 2)]
    elif name.startswith("shade"):
        for x in range(10):
            rect(x, 2 + min(x, 9 - x), 1, 2)
        if name == "shade":
            pixels.reverse()
    elif name.startswith("stick"):
        for y in range(10):
            for x in range(10):
                radius = ((x - 4.5) ** 2 + (y - 4.5) ** 2) ** 0.5
                if 3.5 <= radius <= 4.5 or (radius < 2 and name == "stick-toggled"):
                    pixels[y][x] = "#"
    return ["".join(row) for row in pixels]


def buttons(dest):
    for name in ("menu", "hide", "maximize", "maximize-toggled", "close",
                 "shade", "shade-toggled", "stick", "stick-toggled"):
        icon = glyph(name)
        rows = ["|" * WIDTH] + ["." * WIDTH] * (HEIGHT - 1)
        start = (HEIGHT - len(icon)) // 2
        rows[start:start + len(icon)] = [row.center(WIDTH, ".") for row in icon]
        states = {
            "active": (TITLE, TEXT),
            "inactive": (INACTIVE, MUTED),
            "prelight": ("#414656", "#FFFFFF"),
            "pressed": (TEXT, TITLE),
        }
        for state, (bg, fg) in states.items():
            half = "#" + "".join(f"{(a + b) // 2:02X}" for a, b in zip(
                bytes.fromhex(bg[1:]), bytes.fromhex(fg[1:])))
            palette = {".": bg, "#": fg, "+": half, "|": QUIET if state == "inactive" else EDGE}
            write_xpm(dest, f"{name}-{state}", rows, palette)


def generate(dest):
    dest.mkdir(parents=True, exist_ok=True)
    for state in ("active", "inactive"):
        frame(dest, state)
    buttons(dest)
    (dest / "themerc").write_text(f"""active_text_color={TEXT}
inactive_text_color={MUTED}
button_offset=0
button_spacing=0
frame_border_top={BORDER}
full_width_title=true
maximized_offset=0
show_app_icon=false
title_horizontal_offset=5
title_vertical_offset_active=0
title_vertical_offset_inactive=0
title_shadow_active=false
title_shadow_inactive=false
""")


if __name__ == "__main__":
    generate(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "Bureau/xfwm4")
