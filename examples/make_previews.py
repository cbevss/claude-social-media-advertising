#!/usr/bin/env python3
"""Rebuild assets/previews from the examples' output.

    python intermediate/run.py --out out/intermediate
    python advanced/run.py --out out/advanced
    python make_previews.py --from out --to ../assets/previews
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import safezone  # noqa: E402
import specdb  # noqa: E402


def zone_map(out: Path) -> None:
    """Recorded safe zones side by side on a plain canvas."""
    db = specdb.load_db()
    items = [("meta-instagram-reels", (1080, 1920)), ("youtube-shorts", (1080, 1920)),
             ("pinterest-idea", (1080, 1920)), ("snapchat-video", (1080, 1920)),
             ("youtube-instream-skippable", (1920, 1080))]
    height, gap, font = 960, 14, ImageFont.load_default(size=15)
    panels, safe = [], []
    for pid, (w, h) in items:
        rects, _, _ = specdb.combined_forbidden(db, [pid], w, h)
        base = Image.new("RGBA", (w, h), (52, 58, 64, 255))
        image = safezone.draw_overlay(w, h, rects, "", base).convert("RGB")
        x0, y0, x1, y1 = specdb.largest_safe_rect(rects, w, h)
        safe.append(f"largest safe {x1 - x0}x{y1 - y0}")
        panels.append((pid, image.resize((round(w * height / h), height))))
    top, wide = panels[:4], panels[4][1].resize((960 - 2 * gap, round((960 - 2 * gap) * 1080 / 1920)))
    sheet = Image.new("RGB", (960, height + wide.height + 4 * gap + 40), (245, 245, 245))
    draw = ImageDraw.Draw(sheet)
    cell = (960 - gap) // 4
    panel_w = cell - gap
    for i, (pid, image) in enumerate(top):
        image = image.resize((panel_w, round(panel_w * 1920 / 1080)))
        x = gap + i * cell
        sheet.paste(image, (x, gap + 20))
        draw.text((x, gap), pid, font=font, fill=(20, 20, 20))
        draw.text((x, gap + 24 + image.height), safe[i], font=font, fill=(20, 20, 20))
    y = gap + 44 + round(panel_w * 1920 / 1080) + gap
    draw.text((gap, y), f"{panels[4][0]} (16:9), {safe[4]}", font=font, fill=(20, 20, 20))
    sheet.paste(wide, (gap, y + 20))
    sheet.crop((0, 0, 960, y + 20 + wide.height + gap)).save(out / "safe-zones.png", optimize=True)


def proofs(source: Path, out: Path) -> None:
    pair = [Image.open(source / f"proof-{n}.jpg") for n in ("naive", "safe")]
    sheet = Image.new("RGB", (pair[0].width * 2 + 30, pair[0].height + 40), (245, 245, 245))
    draw = ImageDraw.Draw(sheet)
    for i, (label, image) in enumerate(zip(("naive layout: BLOCKED", "corrected layout: REVIEW"), pair)):
        x = 10 + i * (image.width + 10)
        sheet.paste(image, (x, 30))
        draw.text((x, 7), label, font=ImageFont.load_default(size=18), fill=(20, 20, 20))
    sheet.resize((840, round(sheet.height * 840 / sheet.width))).save(out / "safe-zone-proof.jpg", quality=86)


def main() -> int:
    ap = argparse.ArgumentParser(description="Rebuild the README preview images.")
    ap.add_argument("--from", dest="source", default="out")
    ap.add_argument("--to", default=str(Path(__file__).resolve().parent.parent / "assets" / "previews"))
    args = ap.parse_args()
    source, out = Path(args.source), Path(args.to)
    out.mkdir(parents=True, exist_ok=True)
    zone_map(out)
    proofs(source / "intermediate", out)
    Image.open(source / "advanced" / "contact-sheet.jpg").save(out / "variant-sheet.jpg", quality=84)
    print("wrote safe-zones.png, safe-zone-proof.jpg, variant-sheet.jpg")
    return 0


if __name__ == "__main__":
    sys.exit(main())
