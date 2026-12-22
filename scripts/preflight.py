#!/usr/bin/env python3
"""Pre-flight a delivery before upload: files, safe zones, captions, copy, sign-offs.

    python preflight.py manifest.json --analyse --out preflight.md --json preflight.json

Manifest (paths are relative to the manifest): see templates/delivery-manifest.json.
Verdict: BLOCKED if anything FAILs; REVIEW if there are warnings or unconfirmed
manual checks; otherwise READY. Exit 0 READY or REVIEW, 1 BLOCKED, 2 usage.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import conform  # noqa: E402
import safezone  # noqa: E402
import specdb  # noqa: E402

MANUAL_CHECKS = {
    "sound_off_review": "Watched muted on a phone: offer, brand and action are understood",
    "claims_substantiated": "Every claim has evidence on file",
    "rights_cleared": "Music, footage, fonts and talent are licensed for paid use on these platforms and markets",
    "platform_policy": "Checked against each platform's advertising policy, including restricted categories",
    "destination_tested": "Landing page or store link opens and matches the ad",
    "platform_preview": "Previewed in each ad manager with the real caption and call to action",
}
CUE = re.compile(r"(\d+):(\d\d):(\d\d)[,.](\d{3})\s*-->\s*(\d+):(\d\d):(\d\d)[,.](\d{3})")


def parse_srt(text: str) -> list[tuple[float, float, str]]:
    cues = []
    for block in re.split(r"\n\s*\n", text.replace("\r\n", "\n").lstrip("\ufeff").strip()):
        lines = block.split("\n")
        for i, line in enumerate(lines):
            m = CUE.search(line)
            if m:
                v = [int(g) for g in m.groups()]
                start = v[0] * 3600 + v[1] * 60 + v[2] + v[3] / 1000
                end = v[4] * 3600 + v[5] * 60 + v[6] + v[7] / 1000
                cues.append((start, end, "\n".join(lines[i + 1:]).strip()))
                break
        else:
            raise specdb.SpecError(f"caption block without a time line: {block[:40]!r}")
    return cues


def check_captions(cues: list[tuple[float, float, str]], duration: float) -> list[dict]:
    findings = []

    def add(level: str, message: str) -> None:
        findings.append({"level": level, "rule": "captions", "message": message})

    if not cues:
        add("FAIL", "caption file has no cues")
    previous_end = 0.0
    for n, (start, end, text) in enumerate(cues, 1):
        if end <= start:
            add("FAIL", f"cue {n} ends before it starts")
        if start < previous_end - 1e-6:
            add("WARN", f"cue {n} overlaps the one before")
        if end > duration + 0.05:
            add("FAIL", f"cue {n} ends at {end:.2f} s, after the video ({duration:.2f} s)")
        if not text:
            add("FAIL", f"cue {n} is empty")
        if re.search(r"<[^>]+>|\{\\", text):
            add("WARN", f"cue {n} carries formatting tags; upload plain text")
        previous_end = end
    return findings


def run_manifest(path: Path, db: dict, analyse: bool) -> dict:
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
        deliverables = manifest["deliverables"]
    except (OSError, ValueError, KeyError) as exc:
        raise specdb.SpecError(f"cannot read manifest {path}: {exc}") from exc
    root = path.parent
    results = []
    for item in deliverables:
        source = root / item["file"]
        entry = {"file": item["file"], "placements": []}
        results.append(entry)
        try:
            info = conform.probe(source)
        except specdb.SpecError as exc:
            entry["placements"] = [{"placement": p, "findings": [{"level": "FAIL", "rule": "file", "message": str(exc)}]}
                                   for p in item["placements"]]
            continue
        measured = conform.analyse(source, info) if analyse else None
        entry["facts"] = {"width": info["video"]["width"], "height": info["video"]["height"],
                          "duration_s": round(info["duration_s"], 3), "bytes": info["bytes"]}
        shared = []
        if item.get("captions"):
            try:
                cues = parse_srt((root / item["captions"]).read_text(encoding="utf-8"))
                shared = check_captions(cues, info["duration_s"])
            except (OSError, specdb.SpecError) as exc:
                shared = [{"level": "FAIL", "rule": "captions", "message": str(exc)}]
        for pid in item["placements"]:
            placement = specdb.get_placement(db, pid)
            found = conform.check(info, placement, measured) + list(shared)
            if not item.get("captions"):
                found.append({"level": "INFO", "rule": "captions",
                              "message": "no caption file; confirm speech is captioned in picture or absent"})
            zone_note = None
            elements = item.get("elements")
            w, h = info["video"]["width"], info["video"]["height"]
            if specdb.zone_for_canvas(placement, w, h) is None:
                zone_note = "no safe zone recorded for this canvas"
                found.append({"level": "WARN", "rule": "safe_zone", "message": zone_note + "; check in the ad preview"})
            elif not elements:
                found.append({"level": "WARN", "rule": "safe_zone", "message": "no element boxes given; not checked"})
            else:
                spec = json.loads((root / elements).read_text(encoding="utf-8")) if isinstance(elements, str) else elements
                ew, eh = spec["size"]
                if abs((ew / eh) / (w / h) - 1.0) > 0.01:
                    raise specdb.SpecError(f"{item['file']} is {w}x{h} but its elements were measured on {ew}x{eh}; "
                                           "supply boxes for this shape")
                scaled = {"size": [w, h], "elements": [
                    {"name": e["name"], "box": [round(e["box"][0] * w / ew), round(e["box"][1] * h / eh),
                                                round(e["box"][2] * w / ew), round(e["box"][3] * h / eh)]}
                    for e in spec["elements"]]}
                for problem in safezone.check_elements(scaled, db, [pid])["problems"]:
                    found.append({"level": "FAIL", "rule": "safe_zone",
                                  "message": f"{problem['element']} {problem['detail']}"})
            copy = item.get("copy", {})
            for field, limit in placement["text_limits"].items():
                if field in copy and isinstance(copy[field], str) and len(copy[field]) > limit["max"]:
                    found.append({"level": "FAIL" if limit["level"] == "required" else "WARN", "rule": "copy",
                                  "message": f"{field} is {len(copy[field])} characters, limit {limit['max']}"})
            entry["placements"].append({"placement": pid, "findings": found})
    for entry in results:
        for p in entry["placements"]:
            p["verdict"] = conform.verdict(p["findings"])
    confirmed = manifest.get("manual_checks", {})
    pending = [k for k in MANUAL_CHECKS if confirmed.get(k) is not True]
    verdicts = [p["verdict"] for e in results for p in e["placements"]]
    overall = "BLOCKED" if "FAIL" in verdicts else "REVIEW" if "WARN" in verdicts or pending else "READY"
    return {"campaign": manifest.get("campaign", path.stem), "verdict": overall, "analysed": analyse,
            "specs_checked": db["checked"], "specs_age_days": specdb.age_days(db),
            "deliverables": results, "manual_pending": pending}


def to_markdown(report: dict) -> str:
    lines = [f"# Pre-flight: {report['campaign']}", "",
             f"Verdict: **{report['verdict']}**. Specifications checked {report['specs_checked']}. "
             f"Signal analysis: {'on' if report['analysed'] else 'off'}.", "",
             "| File | Placement | Result | FAIL | WARN |", "|---|---|---|---|---|"]
    for e in report["deliverables"]:
        for p in e["placements"]:
            count = lambda level: sum(f["level"] == level for f in p["findings"])  # noqa: E731
            lines.append(f"| {e['file']} | {p['placement']} | {p['verdict']} | {count('FAIL')} | {count('WARN')} |")
    lines += ["", "## Findings", ""]
    for e in report["deliverables"]:
        for p in e["placements"]:
            shown = [f for f in p["findings"] if f["level"] != "INFO"]
            if shown:
                lines.append(f"### {e['file']} on {p['placement']}")
                lines.append("")
                lines += [f"- {f['level']} {f['rule']}: {f['message']}" for f in shown]
                lines.append("")
    lines += ["## Manual sign-off", ""]
    for key, text in MANUAL_CHECKS.items():
        lines.append(f"- [{' ' if key in report['manual_pending'] else 'x'}] {text}")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Pre-flight an ad delivery.")
    ap.add_argument("manifest")
    ap.add_argument("--analyse", action="store_true", help="measure loudness, silence and frozen picture")
    ap.add_argument("--db", help="alternative database JSON")
    ap.add_argument("--zones", help="JSON of measured safe zones, as for safezone.py (for example TikTok)")
    ap.add_argument("--out", help="write the Markdown report here")
    ap.add_argument("--json", help="write the JSON report here")
    args = ap.parse_args(argv)
    try:
        report = run_manifest(Path(args.manifest), specdb.load_db(args.db, args.zones), args.analyse)
    except (specdb.SpecError, KeyError, ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    text = to_markdown(report)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8", newline="\n")
    if args.json:
        Path(args.json).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(text, end="")
    if report["specs_age_days"] > specdb.STALE_DAYS:
        print(f"warning: specifications are {report['specs_age_days']} days old; re-verify", file=sys.stderr)
    return 1 if report["verdict"] == "BLOCKED" else 0


if __name__ == "__main__":
    sys.exit(main())
