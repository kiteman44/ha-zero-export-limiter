"""Draw the integration icon (sun + export arrow stopped by a limit bar).

Writes icon.png (256 px) and icon@2x.png (512 px) with a transparent
background, in the integration brand/ folder (Home Assistant 2026.3+).

Usage: python tools/make_logo.py [OUTPUT_DIR]
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw

SUN = (245, 166, 35, 255)
BADGE = (30, 111, 217, 255)
WHITE = (255, 255, 255, 255)
CLEAR = (0, 0, 0, 0)
SIZE = 2048  # drawing size, downscaled for antialiasing
K = SIZE / 1024


def _circle(draw: ImageDraw.ImageDraw, cx: float, cy: float, r: float, fill) -> None:
    draw.ellipse([(cx - r) * K, (cy - r) * K, (cx + r) * K, (cy + r) * K], fill=fill)


def _line(draw: ImageDraw.ImageDraw, a, b, width: float, fill) -> None:
    draw.line([(a[0] * K, a[1] * K), (b[0] * K, b[1] * K)], fill=fill, width=round(width * K))
    for x, y in (a, b):
        _circle(draw, x, y, width / 2, fill)


def draw() -> Image.Image:
    img = Image.new("RGBA", (SIZE, SIZE), CLEAR)
    d = ImageDraw.Draw(img)

    # Sun
    sx, sy = 380, 380
    _circle(d, sx, sy, 200, SUN)
    for i in range(12):
        a = math.radians(i * 30 + 15)
        _line(
            d,
            (sx + 255 * math.cos(a), sy + 255 * math.sin(a)),
            (sx + 335 * math.cos(a), sy + 335 * math.sin(a)),
            48,
            SUN,
        )

    # Gap around the badge, then the badge
    bx, by, br = 690, 690, 300
    _circle(d, bx, by, br + 40, CLEAR)
    _circle(d, bx, by, br, BADGE)

    # Arrow (export) stopped by a bar (limit)
    _line(d, (530, by), (700, by), 64, WHITE)
    head = [(680, by - 105), (790, by), (680, by + 105)]
    d.polygon([(x * K, y * K) for x, y in head], fill=WHITE)
    _line(d, (845, by - 135), (845, by + 135), 60, WHITE)
    return img


def main() -> None:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "custom_components/zero_export_limiter/brand")
    out.mkdir(parents=True, exist_ok=True)
    img = draw()
    img.resize((512, 512), Image.LANCZOS).save(out / "icon@2x.png", optimize=True)
    img.resize((256, 256), Image.LANCZOS).save(out / "icon.png", optimize=True)
    print(f"written to {out}")


if __name__ == "__main__":
    main()
