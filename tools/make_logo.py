"""Draw the integration icon: a sun whose rays are circuit traces, its export
trace stopped by a limit bar.

Writes icon.png / icon@2x.png (light theme) and dark_icon.png /
dark_icon@2x.png (dark theme), 256 and 512 px with a transparent background,
in the integration brand/ folder (Home Assistant 2026.3+). Colours match the
sidebar panel.

Usage: python tools/make_logo.py [OUTPUT_DIR]
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw

SIZE = 2048  # drawing size, downscaled for antialiasing
K = SIZE / 256  # drawing units: a 256 x 256 grid
DX = 9  # horizontal shift that centres the drawing

THEMES = {
    "": ((0xA9, 0x6C, 0x0C, 255), (0x2B, 0x6F, 0x9F, 255)),  # light: sun, grid
    "dark_": ((0xF0, 0xB5, 0x52, 255), (0x6F, 0xB6, 0xE8, 255)),
}

SUN = (104, 128, 50)  # centre x, centre y, radius
TRACES = [  # ray traces (width 16), the last one leads to the limit bar
    ((104, 64), (104, 30)),
    ((104, 192), (104, 226)),
    ((40, 128), (18, 128)),
    ((60, 84), (44, 68)),
    ((60, 172), (44, 188)),
    ((168, 128), (198, 128)),
]
PADS = [(104, 24), (104, 232), (14, 128), (38, 62), (38, 194)]  # radius 14
BAR = ((226, 86), (226, 170))  # width 22


def _p(x: float, y: float) -> tuple[float, float]:
    return ((x + DX) * K, y * K)


def _circle(draw: ImageDraw.ImageDraw, x: float, y: float, r: float, fill) -> None:
    cx, cy = _p(x, y)
    draw.ellipse([cx - r * K, cy - r * K, cx + r * K, cy + r * K], fill=fill)


def _line(draw: ImageDraw.ImageDraw, a, b, width: float, fill) -> None:
    """Line with round caps."""
    draw.line([_p(*a), _p(*b)], fill=fill, width=round(width * K))
    for x, y in (a, b):
        _circle(draw, x, y, width / 2, fill)


def draw(sun, grid) -> Image.Image:
    img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    _circle(d, *SUN, sun)
    for a, b in TRACES:
        _line(d, a, b, 16, sun)
    for x, y in PADS:
        _circle(d, x, y, 14, sun)
    _line(d, *BAR, 22, grid)
    return img


def main() -> None:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "custom_components/zero_export_limiter/brand")
    out.mkdir(parents=True, exist_ok=True)
    for prefix, (sun, grid) in THEMES.items():
        img = draw(sun, grid)
        img.resize((512, 512), Image.LANCZOS).save(out / f"{prefix}icon@2x.png", optimize=True)
        img.resize((256, 256), Image.LANCZOS).save(out / f"{prefix}icon.png", optimize=True)
    print(f"written to {out}")


if __name__ == "__main__":
    main()
