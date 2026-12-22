#!/usr/bin/env python3
"""Render a short fictional advert (Tidewell refill bottle) for the examples.

Picture is drawn with Pillow and piped to FFmpeg; sound is synthesised. It
writes the video and an elements.json holding the boxes it actually drew, so
the safe zone check tests real positions.

    python render_ad.py out.mp4 --size 1080x1920 --layout safe --seconds 6
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import conform  # noqa: E402
import safezone  # noqa: E402

FPS = 30
INK, PAPER, ACCENT = (9, 40, 47), (244, 240, 230), (255, 184, 76)

# Layouts give the top of each element as a fraction of frame height.
LAYOUTS = {
    # A centred design that ignores interface chrome.
    "naive": {"logo": 0.045, "headline": 0.12, "product": 0.29, "cta": 0.80, "legal": 0.935, "left": 0.05},
    # Everything inside top 15 % / bottom 35 %, away from the right-hand icons.
    "safe": {"logo": 0.155, "headline": 0.21, "product": 0.36, "cta": 0.55, "legal": 0.625, "left": 0.08},
    # For 4:5 feed, where no safe zone is published: ordinary title-safe margins.
    "feed": {"logo": 0.07, "headline": 0.15, "product": 0.34, "cta": 0.78, "legal": 0.91, "left": 0.08},
}


def font(px: float):
    return ImageFont.load_default(size=round(px))


def bottle(draw: ImageDraw.ImageDraw, cx: float, top: float, h: float, fill: float) -> None:
    w = h * 0.42
    draw.rounded_rectangle([cx - w * 0.22, top, cx + w * 0.22, top + h * 0.14], radius=w * 0.08, fill=ACCENT)
    draw.rounded_rectangle([cx - w / 2, top + h * 0.13, cx + w / 2, top + h], radius=w * 0.22,
                           outline=PAPER, width=max(3, round(w * 0.04)))
    level = top + h * 0.97 - h * 0.74 * fill
    draw.rounded_rectangle([cx - w * 0.43, level, cx + w * 0.43, top + h * 0.97], radius=w * 0.16, fill=(70, 160, 170))


def ease(t: float) -> float:
    t = min(1.0, max(0.0, t))
    return 1 - (1 - t) ** 3


def frame(t: float, seconds: float, size: tuple[int, int], layout: dict, headline: str, cta: str):
    """One frame plus the element boxes (x, y, w, h) drawn on it."""
    W, H = size
    img = Image.new("RGB", size, INK)
    d = ImageDraw.Draw(img)
    for i in range(14):  # slow moving bands keep the picture alive
        y = (i * H / 12 + t * H * 0.05) % (H * 14 / 12) - H / 12
        d.rectangle([0, y, W, y + H / 60], fill=(12, 52, 60))
    boxes = {}
    left = round(W * layout["left"])
    unit = min(W, H * 0.5625)  # type scales with the narrow side

    def text(name: str, content: str, px: float, y: float, colour, width: float) -> None:
        f = font(px)
        while d.textlength(content, font=f) > width:
            px *= 0.95
            f = font(px)
        d.text((left, y), content, font=f, fill=colour, stroke_width=max(1, round(px / 24)), stroke_fill=colour)
        x0, y0, x1, y1 = d.textbbox((left, y), content, font=f, stroke_width=max(1, round(px / 24)))
        boxes[name] = [x0, y0, x1 - x0, y1 - y0]

    room = W * 0.78 - left
    text("logo", "TIDEWELL", unit * 0.055, H * layout["logo"], ACCENT, room)
    text("headline", headline, unit * 0.085, H * layout["headline"] + (1 - ease(t / 0.4)) * H * 0.008, PAPER, room)
    bh = H * (0.17 if layout["legal"] < 0.7 else 0.34)
    bottle(d, W * 0.45, H * layout["product"] + math.sin(t * 2.2) * H * 0.006, bh, ease((t - 0.5) / (seconds - 2)))
    if t > seconds * 0.4:
        y = H * layout["cta"]
        f = font(unit * 0.052)
        tw = d.textlength(cta, font=f)
        pad = unit * 0.035
        box = [left, round(y), round(tw + pad * 2), round(unit * 0.052 + pad * 1.6)]
        d.rounded_rectangle([box[0], box[1], box[0] + box[2], box[1] + box[3]], radius=box[3] / 2, fill=ACCENT)
        d.text((left + pad, y + pad * 0.7), cta, font=f, fill=INK)
        boxes["cta"] = box
    text("legal", "Refills sold separately. Fictional product.", unit * 0.030, H * layout["legal"], (170, 200, 200),
         room)
    return img, boxes


def render(out: Path, size=(1080, 1920), layout="safe", seconds=6.0,
           headline="Stop rebuying plastic", cta="Shop now") -> dict:
    W, H = size
    out.parent.mkdir(parents=True, exist_ok=True)
    # Two soft tones with a pulse twice a second. loudnorm resamples to 192 kHz
    # internally, hence aresample, and can lengthen its output, hence the atrim
    # after it: audio ends 50 ms early so AAC priming cannot push the container
    # past the picture length.
    tone = "0.3*sin(2*PI*220*t)*exp(-4*mod(t,0.5))+0.12*sin(2*PI*{f}*t)"
    audio = f"aevalsrc='{tone.format(f=330)}|{tone.format(f=331)}':s=48000:d={seconds - 0.05}"
    cmd = [conform.tool("ffmpeg"), "-v", "error", "-y",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-f", "lavfi", "-i", audio,
           "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,"
           "setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv",
           "-af", f"loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000,atrim=end={seconds - 0.05}",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-threads", "4",
           "-c:a", "aac", "-b:a", "192k", "-ac", "2",
           "-movflags", "+faststart+negative_cts_offsets", "-use_editlist", "0", str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    seen: dict = {}
    for n in range(round(seconds * FPS)):
        img, boxes = frame(n / FPS, seconds, size, LAYOUTS[layout], headline, cta)
        for name, box in boxes.items():  # union over time, so moving elements are covered
            old = seen.get(name, box)
            x0, y0 = min(old[0], box[0]), min(old[1], box[1])
            x1, y1 = max(old[0] + old[2], box[0] + box[2]), max(old[1] + old[3], box[1] + box[3])
            seen[name] = [x0, y0, x1 - x0, y1 - y0]
        proc.stdin.write(img.tobytes())
    proc.stdin.close()
    if proc.wait():
        raise SystemExit("ffmpeg failed")
    return {"size": [W, H], "elements": [{"name": k, "box": v} for k, v in seen.items()]}


def main() -> int:
    ap = argparse.ArgumentParser(description="Render the fictional Tidewell test advert.")
    ap.add_argument("out")
    ap.add_argument("--size", default="1080x1920")
    ap.add_argument("--layout", choices=sorted(LAYOUTS), default="safe")
    ap.add_argument("--seconds", type=float, default=6.0)
    ap.add_argument("--headline", default="Stop rebuying plastic")
    ap.add_argument("--cta", default="Shop now")
    args = ap.parse_args()
    out = Path(args.out)
    elements = render(out, safezone.parse_size(args.size), args.layout, args.seconds, args.headline, args.cta)
    target = out.with_suffix(".elements.json")
    target.write_text(json.dumps(elements, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {out.name} and {target.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
