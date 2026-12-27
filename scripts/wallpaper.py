"""Render Horizon with the SIPDEP Bureau wordmark centered at any resolution."""

from argparse import ArgumentParser
from pathlib import Path
import subprocess
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SVG = "http://www.w3.org/2000/svg"


def wallpaper(width, height, percent):
    ET.register_namespace("", SVG)
    canvas = ET.parse(ROOT / "branding/horizon.svg").getroot()
    # The planes fill the canvas. Scale both lines of the wordmark uniformly.
    logo = canvas.find("./*[@id='wordmark']")
    logo_width = float(logo.find(f"{{{SVG}}}svg").get("width"))
    scale = width * percent / 100 / logo_width
    x = (width - float(canvas.get("width")) * scale) / 2
    y = (height - float(canvas.get("height")) * scale) / 2
    logo.set("transform", f"translate({x} {y}) scale({scale})")
    canvas.attrib.update(width=str(width), height=str(height))
    return ET.tostring(canvas, encoding="utf-8")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--width", type=int, default=3840)
    parser.add_argument("--height", type=int, default=2160)
    parser.add_argument("--percent", type=float, default=16, help="logo width in percent")
    parser.add_argument("--output", type=Path, default=ROOT / "branding/wallpaper.png")
    args = parser.parse_args()
    if min(args.width, args.height) <= 0 or not 0 < args.percent <= 100:
        parser.error("Use positive dimensions and a logo width up to 100 percent")
    subprocess.run(["inkscape", "--pipe", "--export-type=png", f"--export-filename={args.output}"],
                   input=wallpaper(args.width, args.height, args.percent), check=True)
