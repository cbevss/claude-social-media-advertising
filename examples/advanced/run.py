#!/usr/bin/env python3
"""A small campaign end to end: brief, matrix, renders, captions, pre-flight, test plan.

    python run.py --out out [--brief ../../templates/brief.json]
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import render_ad  # noqa: E402  (also puts scripts/ on sys.path)

import abtest  # noqa: E402
import preflight  # noqa: E402
import safezone  # noqa: E402
import specdb  # noqa: E402
import variants  # noqa: E402

SIZES = {"9:16": ((1080, 1920), "safe"), "4:5": ((1080, 1350), "feed")}


def stamp(t: float) -> str:
    ms = round(t * 1000)
    return f"00:00:{ms // 1000:02d},{ms % 1000:03d}"


def contact_sheet(files: list[tuple[str, Path]], out: Path) -> None:
    from PIL import Image, ImageDraw, ImageFont

    cols, cw = 4, 236
    heights = {True: 320, False: 444}  # 4:5 rows are shorter than 9:16 rows
    rows = [heights["_4x5_" in files[i][1].name] for i in range(0, len(files), cols)]
    sheet = Image.new("RGB", (cols * cw, sum(rows)), (240, 240, 240))
    draw = ImageDraw.Draw(sheet)
    for i, (label, video) in enumerate(files):
        size = (1080, 1350) if "_4x5_" in video.name else (1080, 1920)
        frame = safezone.grab_frame(str(video), 4.5, *size).convert("RGB")
        ch = rows[i // cols]
        frame.thumbnail((cw - 16, ch - 40))
        x, y = (i % cols) * cw + 8, sum(rows[: i // cols]) + 8
        sheet.paste(frame, (x, y))
        draw.text((x, y + ch - 36), label, font=ImageFont.load_default(size=15), fill=(20, 20, 20))
    sheet.save(out, quality=85)


def main() -> int:
    ap = argparse.ArgumentParser(description="Build, check and plan a creative test.")
    ap.add_argument("--brief", default=str(HERE.parent.parent / "templates" / "brief.json"))
    ap.add_argument("--out", default="out")
    args = ap.parse_args()
    out = Path(args.out)
    (out / "exports").mkdir(parents=True, exist_ok=True)
    db = specdb.load_db()
    brief = variants.load_brief(args.brief)
    matrix = variants.build(brief, db)
    if any(i["level"] == "FAIL" for i in matrix["issues"]):
        print(json.dumps(matrix["issues"], indent=2))
        return 1
    variants.write_csv(matrix["rows"], out / "matrix.csv")

    rendered: dict = {}
    deliverables, sheet = [], []
    for row in matrix["rows"]:
        levels = {f: next(o for o in opts if o["code"] == row[f]) for f, opts in brief["factors"].items()}
        headline, cta = levels["hook"]["headline"], levels["cta"]["cta"]
        key = (row["cell"], row["ratio"])
        video = out / "exports" / f"{row['name']}.mp4"
        if key in rendered:
            shutil.copyfile(rendered[key][0], video)
        else:
            size, layout = SIZES[row["ratio"]]
            elements = render_ad.render(video, size, layout, row["duration_s"], headline, cta)
            rendered[key] = (video, elements)
            sheet.append((f"{row['cell']}  {row['ratio']}  {row['changed']}", video))
        srt = out / "exports" / f"{row['name']}.srt"
        half = row["duration_s"] / 2
        srt.write_text(f"1\n{stamp(0)} --> {stamp(half)}\n{headline}\n\n"
                       f"2\n{stamp(half)} --> {stamp(row['duration_s'] - 0.1)}\n{cta}\n", encoding="utf-8")
        copy = {k[5:]: v for k, v in row.items() if k.startswith("copy_")}
        deliverables.append({"file": f"exports/{video.name}", "placements": [row["placement"]],
                             "captions": f"exports/{srt.name}", "elements": rendered[key][1], "copy": copy})

    manifest = out / "manifest.json"
    manifest.write_text(json.dumps({"campaign": brief["campaign"], "deliverables": deliverables}, indent=2) + "\n",
                        encoding="utf-8")
    report = preflight.run_manifest(manifest, db, analyse=True)
    (out / "preflight.md").write_text(preflight.to_markdown(report), encoding="utf-8", newline="\n")
    contact_sheet(sheet, out / "contact-sheet.jpg")

    plan = matrix["test_plan"]
    print(f"{matrix['files']} files, {len(rendered)} distinct renders, pre-flight {report['verdict']}")
    print(abtest.describe(plan))
    # Invented results, only to show how a finished test is read.
    n = plan["per_arm"]
    results = abtest.read((round(n * 0.0100), n),
                          [("h2 saving", round(n * 0.0129), n), ("h3 question", round(n * 0.0106), n),
                           ("c2 learn", round(n * 0.0094), n)], planned=n)
    for r in results:
        print(f"  illustrative result {r['name']}: {r['relative_lift']:+.0%}, {abtest.p_text(r['p_value'])}: {r['call']}")
    return 1 if report["verdict"] == "BLOCKED" else 0


if __name__ == "__main__":
    sys.exit(main())
