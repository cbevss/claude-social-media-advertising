#!/usr/bin/env python3
"""Safe zone overlays and element checks for ad placements (needs Pillow to draw).

    python safezone.py overlay -p meta-instagram-reels -p youtube-shorts --size 1080x1920 -o zone.png
    python safezone.py overlay -p youtube-shorts --size 1080x1920 --video ad.mp4 --time 2.0 -o proof.jpg
    python safezone.py rect -p meta-instagram-reels -p youtube-shorts --size 1080x1920
    python safezone.py check elements.json -p meta-instagram-reels -p youtube-shorts

elements.json: {"size": [1080, 1920], "elements": [{"name": "logo", "box": [x, y, w, h]}]}

Exit status: 0 clear, 1 an element is covered or a placement has no zone to
check against, 2 usage error.
"""
from __future__ import annotations

import argparse
import io
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import specdb  # noqa: E402


def parse_size(text: str) -> tuple[int, int]:
    try:
        w, h = (int(v) for v in text.lower().split("x"))
    except ValueError:
        raise specdb.SpecError(f"size must look like 1080x1920, got {text!r}") from None
    if w <= 0 or h <= 0:
        raise specdb.SpecError("size must be positive")
    return w, h


def check_elements(spec: dict, db: dict, ids: list[str]) -> dict:
    """Which elements intersect which placement's covered areas."""
    try:
        width, height = spec["size"]
        elements = [(e["name"], e["box"]) for e in spec["elements"]]
        if any(len(box) != 4 or box[2] <= 0 or box[3] <= 0 for _, box in elements):
            raise ValueError("box must be [x, y, width, height] with positive size")
    except (KeyError, TypeError, ValueError) as exc:
        raise specdb.SpecError(f"bad elements file: {exc}") from exc
    _, covered, missing = specdb.combined_forbidden(db, ids, width, height)
    problems = []
    for name, (x, y, w, h) in elements:
        box = (x, y, x + w, y + h)
        if x < 0 or y < 0 or x + w > width or y + h > height:
            problems.append({"element": name, "placement": "canvas", "detail": "extends outside the frame"})
        for pid in covered:
            zone = specdb.zone_for_canvas(specdb.get_placement(db, pid), width, height)
            hits = [r for r in specdb.forbidden_rects(zone, width, height) if specdb.overlaps(box, r)]
            if hits:
                depth = max(min(box[2] - r[0], r[2] - box[0], box[3] - r[1], r[3] - box[1]) for r in hits)
                problems.append({"element": name, "placement": pid,
                                 "detail": f"reaches {depth} px into a covered area"})
    rects, _, _ = specdb.combined_forbidden(db, ids, width, height)
    return {"size": [width, height], "checked": covered, "no_zone": missing,
            "safe_rect": list(specdb.largest_safe_rect(rects, width, height)), "problems": problems}


def grab_frame(video: str, time_s: float, width: int, height: int):
    from PIL import Image

    import conform

    cmd = [conform.tool("ffmpeg"), "-v", "error", "-ss", str(time_s), "-i", video, "-frames:v", "1",
           "-vf", f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height}",
           "-f", "image2pipe", "-c:v", "png", "-"]
    done = subprocess.run(cmd, capture_output=True)
    if done.returncode or not done.stdout:
        raise specdb.SpecError(f"could not read a frame at {time_s} s: {done.stderr.decode(errors='replace')}")
    return Image.open(io.BytesIO(done.stdout)).convert("RGBA")


def draw_overlay(width: int, height: int, rects: list, label: str, base=None):
    """Red where interfaces can cover content, green outline on the largest safe rectangle."""
    try:
        from PIL import Image, ImageChops, ImageDraw, ImageFont
    except ImportError:
        raise specdb.SpecError("drawing needs Pillow: python -m pip install pillow") from None
    mask = Image.new("L", (width, height), 0)
    pen = ImageDraw.Draw(mask)
    for x0, y0, x1, y1 in rects:
        pen.rectangle([x0, y0, x1 - 1, y1 - 1], fill=110)
    layer = Image.new("RGBA", (width, height), (226, 36, 54, 0))
    layer.putalpha(ImageChops.darker(mask, Image.new("L", (width, height), 110)))
    draw = ImageDraw.Draw(layer)
    x0, y0, x1, y1 = specdb.largest_safe_rect(rects, width, height)
    stroke = max(2, width // 270)
    draw.rectangle([x0, y0, x1 - 1, y1 - 1], outline=(40, 220, 120, 255), width=stroke)
    size = max(12, min(width, height) // 36)
    try:
        font = ImageFont.load_default(size=size)
    except TypeError:  # Pillow older than 10.1
        font = ImageFont.load_default()
    text = f"{label}\nsafe {x1 - x0}x{y1 - y0} at {x0},{y0}".strip()
    # The caption goes in the covered area below the safe rectangle when it
    # fits there, so that it never hides the creative being checked.
    needed = (size + 6) * (text.count("\n") + 1)
    top = y1 + 3 * stroke if height - y1 >= needed + 6 * stroke else y0 + 3 * stroke
    draw.multiline_text((x0 + 3 * stroke, top), text, font=font, fill=(255, 255, 255, 255),
                        stroke_width=max(1, size // 12), stroke_fill=(0, 0, 0, 255))
    return Image.alpha_composite(base, layer) if base is not None else layer


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Safe zone overlays and element checks.")
    ap.add_argument("--db", help="alternative database JSON")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p):
        p.add_argument("--placement", "-p", action="append", required=True, help="placement id (repeatable)")
        p.add_argument("--zones", help="JSON of measured zones that add to or replace recorded ones")

    over = sub.add_parser("overlay", help="write a transparent overlay, or a proof over a video frame")
    common(over)
    over.add_argument("--size", default="1080x1920")
    over.add_argument("--video", help="composite over a frame of this video")
    over.add_argument("--time", type=float, default=1.0, help="frame time in seconds")
    over.add_argument("-o", "--out", required=True, help=".png (transparent) or .jpg (with --video)")
    rect = sub.add_parser("rect", help="print the combined safe rectangle as JSON")
    common(rect)
    rect.add_argument("--size", default="1080x1920")
    chk = sub.add_parser("check", help="check element boxes against the zones")
    common(chk)
    chk.add_argument("elements", help="JSON with size and element boxes")
    chk.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        db = specdb.load_db(args.db, args.zones)
        if args.cmd == "check":
            try:
                spec = json.loads(Path(args.elements).read_text(encoding="utf-8"))
            except (OSError, ValueError) as exc:
                raise specdb.SpecError(f"cannot read {args.elements}: {exc}") from exc
            result = check_elements(spec, db, args.placement)
            if args.json:
                print(json.dumps(result, indent=2))
            else:
                for p in result["problems"]:
                    print(f"COVERED {p['element']} on {p['placement']}: {p['detail']}")
                for pid in result["no_zone"]:
                    print(f"NOT CHECKED {pid}: no safe zone recorded for this canvas (use --zones)")
                print(f"safe rectangle x0,y0,x1,y1 = {result['safe_rect']}; "
                      f"{len(result['problems'])} problem(s) across {len(result['checked'])} placement(s)")
            return 1 if result["problems"] or result["no_zone"] else 0

        width, height = parse_size(args.size)
        rects, covered, missing = specdb.combined_forbidden(db, args.placement, width, height)
        for pid in missing:
            print(f"warning: {pid} has no safe zone for {width}x{height}; not included", file=sys.stderr)
        if not covered:
            raise specdb.SpecError("none of the placements has a safe zone for this canvas")
        if args.cmd == "rect":
            x0, y0, x1, y1 = specdb.largest_safe_rect(rects, width, height)
            print(json.dumps({"x": x0, "y": y0, "width": x1 - x0, "height": y1 - y0,
                              "placements": covered, "not_included": missing}))
        else:
            out = Path(args.out)
            if out.suffix.lower() in (".jpg", ".jpeg") and not args.video:
                raise specdb.SpecError("a transparent overlay must be .png; use --video for a .jpg proof")
            base = grab_frame(args.video, args.time, width, height) if args.video else None
            image = draw_overlay(width, height, rects, "\n".join(covered), base)
            out.parent.mkdir(parents=True, exist_ok=True)
            if out.suffix.lower() in (".jpg", ".jpeg"):
                image.convert("RGB").save(out, quality=88)
            else:
                image.save(out)
            print(f"wrote {out.name}")
    except specdb.SpecError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
