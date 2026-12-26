"""Generate SIPDEP Bureau's native Xfwm4 window frames and controls."""

from pathlib import Path
import sys

TITLE = "#111926"
TEXT = "#D9DFE7"
MUTED = "#94A3B8"
ACCENT = "#F4B765"
EDGE = "#334967"
QUIET = "#273347"
HEIGHT = 34
WIDTH = 36
BORDER = 4
CORNER = 14


def write_xpm(dest, name, rows, palette):
    """Write a one-character-per-pixel XPM with just the colors in use."""
    colors = [f"{key} c {color}" for key, color in palette.items() if any(key in row for row in rows)]
    data = [f"{len(rows[0])} {len(rows)} {len(colors)} 1", *colors, *rows]
    body = ",\n".join(f'"{row}"' for row in data)
    symbol = name.replace("-", "_")
    (dest / f"{name}.xpm").write_text(f"/* XPM */\nstatic char *{symbol}[] = {{\n{body}\n}};\n")


def frame(dest, state):
    """Two pixels mark the focused window. Leave the client corners clear."""
    active = state == "active"
    palette = {".": TITLE, "=": ACCENT if active else QUIET, "|": EDGE if active else QUIET, " ": "None"}

    def write(part, rows):
        write_xpm(dest, f"{part}-{state}", rows, palette)

    for index in range(1, 6):
        write(f"title-{index}", ["===="] * 2 + ["...."] * (HEIGHT - 2))
    edge = "|" + "." * (BORDER - 1)
    write("bottom", ["...."] * (BORDER - 1) + ["||||"])
    for side in ("left", "right"):
        # The transparent area gives a generous diagonal resize handle.
        corner = [edge.ljust(CORNER)] * (CORNER - BORDER)
        corner += [edge.ljust(CORNER, ".")] * (BORDER - 1) + ["|" * CORNER]
        top = ["=" * 6] * 2 + [edge.ljust(6, ".")] * (HEIGHT - 2)
        for part, rows in (("top-" + side, top), (side, [edge] * 4), ("bottom-" + side, corner)):
            write(part, rows if side == "left" else [row[::-1] for row in rows])


def glyph(name):
    """Draw controls on a centered 14 px grid. '+' softens diagonal strokes."""
    pixels = [["."] * 14 for _ in range(14)]

    def rect(x, y, w, h, color="#"):
        for row in pixels[y:y + h]:
            row[x:x + w] = [color] * w

    def box(x, y, size):
        rect(x, y, size, size)
        rect(x + 1, y + 1, size - 2, size - 2, ".")

    if name == "menu":
        for y in (2, 6, 10):
            rect(0, y, 14, 2)
    elif name == "hide":
        rect(1, 10, 12, 2)
    elif name == "maximize":
        box(1, 1, 12)
        rect(1, 2, 12, 1)
    elif name == "maximize-toggled":
        box(4, 1, 9)
        rect(0, 3, 11, 11, ".")
        box(1, 4, 9)
        rect(1, 5, 9, 1)
    elif name == "close":
        for y in range(1, 13):
            for x in range(1, 13):
                delta = min(abs(x - y), abs(x + y - 13))
                pixels[y][x] = "#+."[min(delta, 2)]
    elif name.startswith("shade"):
        for x in range(1, 13):
            y = 4 + min(x - 1, 12 - x)
            rect(x, y, 1, 2)
        if name == "shade":
            pixels.reverse()
    elif name.startswith("stick"):
        for y in range(14):
            for x in range(14):
                radius = ((x - 6.5) ** 2 + (y - 6.5) ** 2) ** 0.5
                if 3.5 <= radius <= 5.5 or (radius < 2 and name == "stick-toggled"):
                    pixels[y][x] = "#"
    return ["".join(row) for row in pixels]


def buttons(dest):
    for name in ("menu", "hide", "maximize", "maximize-toggled", "close",
                 "shade", "shade-toggled", "stick", "stick-toggled"):
        icon = glyph(name)
        rows = ["=" * WIDTH] * 2 + ["." * WIDTH] * (HEIGHT - 2)
        start = (HEIGHT - len(icon)) // 2 + 1
        rows[start:start + len(icon)] = [row.center(WIDTH, ".") for row in icon]
        close = name == "close"
        states = {
            "active": (TITLE, ACCENT if name == "menu" else TEXT),
            "inactive": (TITLE, MUTED),
            "prelight": ("#AB3547", "#FFFFFF") if close else ("#263851", ACCENT),
            "pressed": ("#812538", "#FFFFFF") if close else (ACCENT, TITLE),
        }
        for state, (bg, fg) in states.items():
            half = "#" + "".join(f"{(a + b) // 2:02X}" for a, b in zip(
                bytes.fromhex(bg[1:]), bytes.fromhex(fg[1:])))
            palette = {".": bg, "#": fg, "+": half, "=": QUIET if state == "inactive" else ACCENT}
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
title_vertical_offset_active=1
title_vertical_offset_inactive=1
title_shadow_active=false
title_shadow_inactive=false
""")


if __name__ == "__main__":
    generate(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "Bureau/xfwm4")
