#!/usr/bin/env python3
"""Query the dated placement specification database (templates/placements.json).

Also the shared library for the other scripts: loading, staleness, ratio
matching and safe zone geometry. Standard library only.

    python specdb.py list
    python specdb.py show meta-instagram-reels
    python specdb.py age --max-days 90
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import sys
from pathlib import Path

DEFAULT_DB = Path(__file__).resolve().parent.parent / "templates" / "placements.json"
STALE_DAYS = 90


class SpecError(Exception):
    """A problem the user can fix: bad id, bad file, wrong canvas."""


def load_db(path: str | Path | None = None, zones: str | Path | None = None) -> dict:
    """Load the database. `zones` is an optional JSON file that adds or replaces
    safe zones: {"tiktok-infeed": [{"reference": [w, h], "unit": "px", "insets": {...}}]}."""
    path = Path(path) if path else DEFAULT_DB
    try:
        db = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise SpecError(f"cannot read database {path}: {exc}") from exc
    if db.get("schema") != "ad-placements/1":
        raise SpecError(f"{path}: expected schema ad-placements/1")
    if zones:
        try:
            extra = json.loads(Path(zones).read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise SpecError(f"cannot read zones file {zones}: {exc}") from exc
        for pid, entries in extra.items():
            if pid.startswith("_"):
                continue
            placement = get_placement(db, pid)
            for entry in entries:
                if not {"reference", "insets"} <= set(entry):
                    raise SpecError(f"{zones}: {pid} needs 'reference' and 'insets'")
                entry.setdefault("unit", "px")
                entry.setdefault("basis", "user-measured")
            placement["safe_zones"] = entries
    return db


def get_placement(db: dict, pid: str) -> dict:
    for placement in db["placements"]:
        if placement["id"] == pid:
            return placement
    known = ", ".join(p["id"] for p in db["placements"])
    raise SpecError(f"unknown placement '{pid}'. Known: {known}")


def age_days(db: dict, today: dt.date | None = None) -> int:
    """Days since the oldest source in the database was checked."""
    oldest = min(dt.date.fromisoformat(s["checked"]) for s in db["sources"].values())
    return ((today or dt.date.today()) - oldest).days


def parse_ratio(text: str) -> float:
    w, h = text.split(":")
    return float(w) / float(h)


def match_ratio(width: int, height: int, ratios: list[str], tolerance_pct: float = 0.5) -> str | None:
    """Return the first listed ratio within tolerance of width/height, else None.

    The 0.5 % default absorbs even-pixel rounding (for example 1080 x 1350 is
    exact, 608 x 1080 is 0.1 % off 9:16). Published tolerances override it.
    """
    value = width / height
    for ratio in ratios:
        if abs(value / parse_ratio(ratio) - 1.0) <= tolerance_pct / 100.0 + 1e-9:
            return ratio
    return None


# ---------------------------------------------------------------- safe zones

Rect = tuple[int, int, int, int]  # x0, y0, x1, y1 (x1, y1 exclusive)


def zone_for_canvas(placement: dict, width: int, height: int) -> dict | None:
    """The placement's safe zone whose reference has the canvas aspect ratio."""
    for zone in placement.get("safe_zones", []):
        rw, rh = zone["reference"]
        if abs((width / height) / (rw / rh) - 1.0) <= 0.01:
            return zone
    return None


def forbidden_rects(zone: dict, width: int, height: int) -> list[Rect]:
    """Areas that must stay clear, scaled to the canvas and rounded outwards."""
    rw, rh = zone["reference"]
    ins = zone["insets"]
    if zone.get("unit") == "percent":
        px = {k: ins[k] / 100.0 * (height if k in ("top", "bottom") else width) for k in ins}
    else:
        px = {k: ins[k] * ((height / rh) if k in ("top", "bottom") else (width / rw)) for k in ins}
    up = lambda v: int(math.ceil(v - 1e-6))  # noqa: E731
    top, bottom, left, right = (up(px.get(k, 0)) for k in ("top", "bottom", "left", "right"))
    rects = [(0, 0, width, top), (0, height - bottom, width, height),
             (0, 0, left, height), (width - right, 0, width, height)]
    for n in zone.get("notches", []):
        sx, sy = width / rw, height / rh
        rects.append((int(n["x"] * sx + 1e-6), int(n["y"] * sy + 1e-6),
                      up((n["x"] + n["w"]) * sx), up((n["y"] + n["h"]) * sy)))
    return [r for r in rects if r[2] > r[0] and r[3] > r[1]]


def combined_forbidden(db: dict, ids: list[str], width: int, height: int) -> tuple[list[Rect], list[str], list[str]]:
    """Union of forbidden areas over placements.

    Returns (rects, covered placement ids, ids with no zone for this canvas).
    """
    rects: list[Rect] = []
    covered, missing = [], []
    for pid in ids:
        zone = zone_for_canvas(get_placement(db, pid), width, height)
        if zone is None:
            missing.append(pid)
            continue
        covered.append(pid)
        rects.extend(forbidden_rects(zone, width, height))
    return sorted(set(rects)), covered, missing


def overlaps(a: Rect, b: Rect) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def largest_safe_rect(rects: list[Rect], width: int, height: int) -> Rect:
    """Largest axis-aligned rectangle that touches no forbidden area.

    The optimum always has its edges on canvas or forbidden-rect edges, so
    trying every pair of those x edges and sweeping y is exact.
    """
    xs = sorted({0, width, *(v for r in rects for v in (r[0], r[2]) if 0 <= v <= width)})
    best: Rect = (0, 0, 0, 0)
    best_area = 0
    for i, x0 in enumerate(xs):
        for x1 in xs[i + 1:]:
            blocked = sorted((r[1], r[3]) for r in rects if r[0] < x1 and r[2] > x0)
            y = 0
            for b0, b1 in blocked + [(height, height)]:
                if b0 > y and (x1 - x0) * (b0 - y) > best_area:
                    best, best_area = (x0, y, x1, b0), (x1 - x0) * (b0 - y)
                y = max(y, b1)
    return best


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Query the placement specification database.")
    ap.add_argument("--db", help="alternative database JSON")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="list placement ids")
    show = sub.add_parser("show", help="print one placement with its source URLs")
    show.add_argument("id")
    age = sub.add_parser("age", help="exit 1 if the oldest source check is too old")
    age.add_argument("--max-days", type=int, default=STALE_DAYS)
    args = ap.parse_args(argv)
    try:
        db = load_db(args.db)
        if args.cmd == "list":
            for p in db["placements"]:
                zones = ", ".join(sorted({z["basis"] for z in p["safe_zones"]})) or "none recorded"
                print(f"{p['id']:32} safe zone: {zones:16} {p['name']}")
        elif args.cmd == "show":
            p = get_placement(db, args.id)
            print(json.dumps(dict(p, sources=[dict(db["sources"][s], id=s) for s in p["sources"]]), indent=2))
        else:
            days = age_days(db)
            stale = days > args.max_days
            print(f"oldest source check: {days} days ago; limit {args.max_days}: {'STALE, re-verify' if stale else 'ok'}")
            return 1 if stale else 0
    except SpecError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
