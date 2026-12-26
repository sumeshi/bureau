"""Center the original SIPDEP wordmark on the blog's background."""

from argparse import ArgumentParser
from pathlib import Path
import subprocess
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
COLOR = "#0c111b"
SVG = "http://www.w3.org/2000/svg"


def wallpaper(width, height, percent):
    ET.register_namespace("", SVG)
    canvas = ET.Element(f"{{{SVG}}}svg", width=str(width), height=str(height))
    ET.SubElement(canvas, f"{{{SVG}}}rect", width="100%", height="100%", fill=COLOR)
    logo = ET.parse(ROOT / "branding/sipdep.svg").getroot()
    size = width * percent / 100
    logo.attrib.update(x=str((width - size) / 2), y="0", width=str(size),
                       height=str(height), preserveAspectRatio="xMidYMid meet")
    canvas.append(logo)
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
