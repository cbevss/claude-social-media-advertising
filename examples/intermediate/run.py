#!/usr/bin/env python3
"""One 9:16 master for Instagram Reels, Facebook Reels and YouTube Shorts.

Renders a layout that ignores the safe zones and a corrected one, writes proof
frames with the combined overlay, and pre-flights both.

    python run.py --out out
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import render_ad  # noqa: E402  (also puts scripts/ on sys.path)

import preflight  # noqa: E402
import safezone  # noqa: E402
import specdb  # noqa: E402

PLACEMENTS = ["meta-instagram-reels", "meta-facebook-reels", "youtube-shorts"]
SRT = """1
00:00:00,000 --> 00:00:02,400
Stop rebuying plastic.

2
00:00:02,400 --> 00:00:05,900
One bottle, refilled at home. Shop now.
"""


def main() -> int:
    ap = argparse.ArgumentParser(description="Safe zone fix and pre-flight for one vertical master.")
    ap.add_argument("--out", default="out")
    out = Path(ap.parse_args().out)
    out.mkdir(parents=True, exist_ok=True)
    db = specdb.load_db()
    (out / "captions.srt").write_text(SRT, encoding="utf-8")
    verdicts = {}
    for layout in ("naive", "safe"):
        video = out / f"master-{layout}.mp4"
        elements = render_ad.render(video, layout=layout)
        (out / f"elements-{layout}.json").write_text(json.dumps(elements, indent=2) + "\n", encoding="utf-8")
        rects, covered, _ = specdb.combined_forbidden(db, PLACEMENTS, 1080, 1920)
        frame = safezone.grab_frame(str(video), 4.0, 1080, 1920)
        proof = safezone.draw_overlay(1080, 1920, rects, "\n".join(covered), frame)
        proof.convert("RGB").resize((540, 960)).save(out / f"proof-{layout}.jpg", quality=88)
        manifest = {"campaign": f"tidewell-{layout}", "deliverables": [{
            "file": video.name, "placements": PLACEMENTS, "captions": "captions.srt",
            "elements": f"elements-{layout}.json", "copy": {"primary_text": "One bottle, refilled at home."}}]}
        path = out / f"manifest-{layout}.json"
        path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        report = preflight.run_manifest(path, db, analyse=True)
        (out / f"preflight-{layout}.md").write_text(preflight.to_markdown(report), encoding="utf-8", newline="\n")
        verdicts[layout] = report["verdict"]
        print(f"{layout}: {report['verdict']}")
    x0, y0, x1, y1 = specdb.largest_safe_rect(specdb.combined_forbidden(db, PLACEMENTS, 1080, 1920)[0], 1080, 1920)
    print(f"combined safe rectangle: {x1 - x0}x{y1 - y0} at {x0},{y0}")
    return 0 if verdicts == {"naive": "BLOCKED", "safe": "REVIEW"} else 1


if __name__ == "__main__":
    sys.exit(main())
