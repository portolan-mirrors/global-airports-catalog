#!/usr/bin/env python3
"""Draw the catalog, subcatalog and collection icons as PNG.

    python tools/icons.py [--sheet]

One hue per group, a white glyph per collection, drawn from plain geometry
with Pillow (no third-party logos). stac-js rejects SVG icons, hence PNG.
`--sheet` also writes staging/icon-sheet.png for review.

A new collection needs an entry in GLYPHS (collection id -> glyph name);
without one it gets the group's glyph.
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aircommon import CATALOG, ROOT, registry  # noqa: E402

OUT = CATALOG / "_assets" / "icons"
S = 256  # drawn at 4x, saved at 64 px
W = "white"

HUES = {
    "catalog": "#1f3b73",
    "ourairports": "#2166ac",
    "openstreetmap": "#5c8f3a",
    "national": "#8c2d04",
    "reference": "#6a51a3",
    "derived": "#b8860b",
}


def plane(d, cx=128, cy=128, s=1.0):
    def p(x, y):
        return (cx + x * s, cy + y * s)
    d.polygon([p(0, -92), p(12, -70), p(12, -22), p(88, 18), p(88, 36), p(12, 14), p(10, 62),
               p(34, 80), p(34, 94), p(0, 84), p(-34, 94), p(-34, 80), p(-10, 62), p(-12, 14),
               p(-88, 36), p(-88, 18), p(-12, -22), p(-12, -70)], fill=W)


def runway(d):
    d.polygon([(104, 32), (152, 32), (176, 224), (80, 224)], fill=W)
    for y in range(60, 200, 34):
        f = (y - 32) / 192
        d.rectangle([128 - 3 - 2 * f, y, 128 + 3 + 2 * f, y + 18], fill=(0, 0, 0, 0))


def beacon(d):
    d.polygon([(128, 110), (172, 220), (84, 220)], outline=W, width=12)
    d.ellipse([112, 88, 144, 120], fill=W)
    for r in (40, 68):
        d.arc([128 - r, 104 - r, 128 + r, 104 + r], 200, 340, fill=W, width=10)


def radio(d):
    d.ellipse([112, 168, 144, 200], fill=W)
    for r in (40, 72, 104):
        d.arc([128 - r, 184 - r, 128 + r, 184 + r], 225, 315, fill=W, width=14)


def outline(d):
    d.polygon([(52, 92), (120, 48), (210, 84), (196, 178), (110, 214), (44, 168)], outline=W, width=12)
    d.line([(80, 170), (180, 90)], fill=W, width=18)


def flag(d):
    d.rectangle([60, 36, 72, 220], fill=W)
    d.polygon([(72, 40), (200, 64), (150, 100), (200, 136), (72, 136)], fill=W)


def book(d):
    d.rectangle([56, 56, 124, 200], outline=W, width=12)
    d.rectangle([132, 56, 200, 200], outline=W, width=12)
    for y in (90, 120, 150):
        d.line([(72, y), (108, y)], fill=W, width=8)
        d.line([(148, y), (184, y)], fill=W, width=8)


def link(d):
    d.rounded_rectangle([36, 100, 140, 156], radius=28, outline=W, width=16)
    d.rounded_rectangle([116, 100, 220, 156], radius=28, outline=W, width=16)


def gap(d):
    d.ellipse([40, 60, 160, 180], outline=W, width=14)
    d.ellipse([96, 76, 216, 196], fill=W)


def grid(d):
    for i in range(3):
        for j in range(3):
            x, y = 52 + i * 54, 52 + j * 54
            d.rectangle([x, y, x + 44, y + 44], fill=W if (i + j) % 2 == 0 else None, outline=W, width=8)


def chart(d):
    for i, h in enumerate([60, 110, 160, 90]):
        d.rectangle([52 + i * 42, 210 - h, 82 + i * 42, 210], fill=W)


def heli(d):
    d.ellipse([40, 40, 216, 216], outline=W, width=14)
    d.rectangle([84, 76, 102, 180], fill=W)
    d.rectangle([154, 76, 172, 180], fill=W)
    d.rectangle([84, 118, 172, 138], fill=W)


def outline_heli(d):
    """An airfield outline with a helipad H inside: this collection holds both classes."""
    d.polygon([(44, 86), (118, 40), (212, 80), (198, 180), (108, 220), (36, 170)], outline=W, width=12)
    d.rectangle([92, 94, 106, 166], fill=W)
    d.rectangle([146, 94, 160, 166], fill=W)
    d.rectangle([92, 122, 160, 138], fill=W)


def globe(d):
    d.ellipse([40, 40, 216, 216], outline=W, width=12)
    d.ellipse([92, 40, 164, 216], outline=W, width=10)
    d.line([(40, 128), (216, 128)], fill=W, width=10)
    plane(d, 168, 84, 0.35)


GLYPH_FUNCS = {"plane": plane, "runway": runway, "beacon": beacon, "radio": radio,
               "outline": outline, "flag": flag, "book": book, "link": link, "gap": gap,
               "grid": grid, "chart": chart, "heli": heli, "outline_heli": outline_heli,
               "globe": globe}

GROUP_GLYPH = {"catalog": "globe", "ourairports": "plane", "openstreetmap": "outline",
               "national": "flag", "reference": "book", "derived": "link"}
GLYPHS = {
    "airports": "plane", "runways": "runway", "navaids": "beacon", "frequencies": "radio",
    "osm-aerodromes": "outline", "all-airports": "globe", "source-gaps": "gap",
    "airport-access": "grid", "passenger-traffic": "chart",
    "osm-airfield-features": "runway", "us-faa-airports": "plane", "us-faa-runways": "runway",
    "fr-ign-aerodromes": "outline", "fr-ign-runways": "runway", "nl-pdok-aerodromes": "outline",
    "ch-foca-aerodromes": "plane", "ar-anac-airports": "plane", "ca-bc-airports": "plane",
    "au-wa-airstrips": "runway", "humanitarian-airstrips": "heli",
    "natural-earth-airports": "globe", "wikidata-airports": "book",
    "nz-linz-aerodromes": "outline_heli", "nz-linz-runways": "runway",
}


def draw(name: str, hue: str, glyph: str) -> Image.Image:
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([4, 4, S - 4, S - 4], radius=48, fill=hue)
    GLYPH_FUNCS[glyph](d)
    out = im.resize((64, 64), Image.LANCZOS)
    out.save(OUT / f"{name}.png", optimize=True)
    return out


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    made = [draw("catalog", HUES["catalog"], "globe")]
    reg = registry()
    for g in reg["groups"]:
        made.append(draw(g["slug"], HUES[g["slug"]], GROUP_GLYPH[g["slug"]]))
    for t in reg["collections"]:
        if not t.get("built"):
            continue
        # A collection with no group sits under the root, so it takes the catalog's own hue.
        hue_key = t.get("group") or "catalog"
        glyph = GLYPHS.get(t["id"]) or ("heli" if "heli" in t["id"] else GROUP_GLYPH[hue_key])
        made.append(draw(t["id"], HUES[hue_key], glyph))
    if "--sheet" in sys.argv:
        sheet = Image.new("RGBA", (72 * len(made), 72), "white")
        for i, im in enumerate(made):
            sheet.paste(im, (i * 72 + 4, 4), im)
        p = ROOT / "staging" / "icon-sheet.png"
        p.parent.mkdir(parents=True, exist_ok=True)
        sheet.save(p)
        print(f"wrote {p}")
    print(f"wrote {len(made)} icons to {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
