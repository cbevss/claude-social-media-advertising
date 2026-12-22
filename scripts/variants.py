#!/usr/bin/env python3
"""Build a creative variant matrix with parseable asset names from a brief.

    python variants.py build brief.json --out matrix.csv --json matrix.json
    python variants.py parse brief.json tidewell_uk_h2-p1-c1_meta-instagram-reels_9x16_15s_v01

Brief (JSON, or YAML when PyYAML is installed): see templates/brief.json.
Exit status: 0 ok, 1 a hard limit is broken (copy, duration or shape), 2 bad brief or usage.
"""
from __future__ import annotations

import argparse
import csv
import itertools
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import abtest  # noqa: E402
import specdb  # noqa: E402

TOKEN = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
NAME_LIMIT = 100  # house: stays readable in ad manager columns


def load_brief(path: str | Path) -> dict:
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8")
        if path.suffix.lower() in (".yml", ".yaml"):
            try:
                import yaml
            except ImportError:
                raise specdb.SpecError("YAML briefs need PyYAML; use JSON or install pyyaml") from None
            return yaml.safe_load(text)
        return json.loads(text)
    except specdb.SpecError:
        raise
    except Exception as exc:  # OSError, ValueError, yaml.YAMLError
        raise specdb.SpecError(f"cannot read brief {path}: {exc}") from exc


def validate(brief: dict) -> None:
    missing = [k for k in ("campaign", "market", "factors", "exports") if not brief.get(k)]
    if missing:
        raise specdb.SpecError(f"brief is missing: {', '.join(missing)}")
    codes: set[str] = set()
    for factor, levels in brief["factors"].items():
        if len(levels) < 1:
            raise specdb.SpecError(f"factor '{factor}' has no levels")
        for level in levels:
            code = str(level.get("code", ""))
            if not TOKEN.fullmatch(code) or "-" in code:
                raise specdb.SpecError(f"factor '{factor}': code {code!r} must be lower-case letters and digits")
            if code in codes:
                raise specdb.SpecError(f"code {code!r} is used twice; codes must be unique across factors")
            codes.add(code)
    for key in ("campaign", "market"):
        if not TOKEN.fullmatch(str(brief[key])):
            raise specdb.SpecError(f"{key} {brief[key]!r} must be lower-case words joined by hyphens")


def cells(brief: dict) -> list[dict]:
    """Creative cells. 'one-factor' = control plus single changes; 'full' = every combination.

    The first level of each factor is the control.
    """
    factors = list(brief["factors"].items())
    design = brief.get("design", "one-factor")
    control = [levels[0] for _, levels in factors]
    if design == "full":
        combos = [list(c) for c in itertools.product(*(levels for _, levels in factors))]
    elif design == "one-factor":
        combos = [control]
        for i, (_, levels) in enumerate(factors):
            for level in levels[1:]:
                combos.append(control[:i] + [level] + control[i + 1:])
    else:
        raise specdb.SpecError("design must be 'one-factor' or 'full'")
    out = []
    for combo in combos:
        changed = [factors[i][0] for i, level in enumerate(combo) if level is not control[i]]
        out.append({"cell": "-".join(level["code"] for level in combo),
                    "levels": {factors[i][0]: level for i, level in enumerate(combo)},
                    "changed": changed})
    return out


def make_name(brief: dict, cell: str, export: dict) -> str:
    ratio = export["ratio"].replace(":", "x")
    name = "_".join([brief["campaign"], brief["market"], cell, export["placement"], ratio,
                     f"{export['duration_s']:g}s", f"v{int(brief.get('version', 1)):02d}"])
    if "." in name:
        raise specdb.SpecError(f"{name}: use whole-second durations in names")
    return name


def parse_name(brief: dict, name: str) -> dict:
    """Inverse of make_name; rejects anything the brief could not have produced."""
    parts = Path(name).name.split(".")[0].split("_")
    if len(parts) != 7:
        raise specdb.SpecError(f"{name}: expected 7 fields separated by '_', found {len(parts)}")
    campaign, market, cell, placement, ratio, duration, version = parts
    if campaign != brief["campaign"] or market != brief["market"]:
        raise specdb.SpecError(f"{name}: campaign or market is not the brief's "
                               f"({brief['campaign']}, {brief['market']})")
    if placement not in [e["placement"] for e in brief["exports"]]:
        raise specdb.SpecError(f"{name}: {placement!r} is not an export of the brief")
    factors = list(brief["factors"].items())
    codes = cell.split("-")
    if len(codes) != len(factors):
        raise specdb.SpecError(f"{name}: cell {cell!r} needs {len(factors)} codes")
    levels = {}
    for (factor, options), code in zip(factors, codes):
        if code not in [o["code"] for o in options]:
            raise specdb.SpecError(f"{name}: {code!r} is not a level of '{factor}'")
        levels[factor] = code
    if not (re.fullmatch(r"\d+x\d+", ratio) and re.fullmatch(r"\d+s", duration) and re.fullmatch(r"v\d{2,}", version)):
        raise specdb.SpecError(f"{name}: bad ratio, duration or version field")
    return {"campaign": campaign, "market": market, "levels": levels, "placement": placement,
            "ratio": ratio.replace("x", ":"), "duration_s": int(duration[:-1]), "version": int(version[1:])}


def build(brief: dict, db: dict) -> dict:
    validate(brief)
    rows, issues = [], []
    creative = cells(brief)
    for export in brief["exports"]:
        placement = specdb.get_placement(db, export["placement"])
        for limit_key in ("max_duration_s", "min_duration_s"):
            limit = placement["required"].get(limit_key)
            if limit is None:
                continue
            over = export["duration_s"] > limit if limit_key.startswith("max") else export["duration_s"] < limit
            if over:
                issues.append({"level": "FAIL", "where": export["placement"],
                               "message": f"{export['duration_s']} s breaks {limit_key} {limit}"})
        for section, level in (("required", "FAIL"), ("recommended", "WARN")):
            ratios = placement[section].get("ratios")
            if ratios and export["ratio"] not in ratios:
                issues.append({"level": level, "where": export["placement"],
                               "message": f"{export['ratio']} is not {' or '.join(ratios)}"})
                break
        for cell in creative:
            name = make_name(brief, cell["cell"], export)
            if len(name) > NAME_LIMIT:
                issues.append({"level": "WARN", "where": name, "message": f"name over {NAME_LIMIT} characters"})
            copy = dict(brief.get("copy", {}))
            for level in cell["levels"].values():
                copy.update(level.get("copy", {}))
            for field, limit in placement["text_limits"].items():
                value = copy.get(field)
                if value is None or field == "hashtags":
                    continue
                if len(value) > limit["max"]:
                    hard = limit["level"] == "required"
                    issues.append({"level": "FAIL" if hard else "WARN", "where": f"{export['placement']} {field}",
                                   "message": f"{len(value)} characters, limit {limit['max']}: {value}"})
            rows.append({"name": name, "cell": cell["cell"], "placement": export["placement"],
                         "ratio": export["ratio"], "duration_s": export["duration_s"],
                         "changed": "+".join(cell["changed"]) or "control",
                         **{f: level["code"] for f, level in cell["levels"].items()},
                         **{f"copy_{k}": v for k, v in sorted(copy.items())}})
    unique = {(i["level"], i["where"], i["message"]): i for i in issues}
    result = {"design": brief.get("design", "one-factor"), "cells": len(creative), "files": len(rows),
              "rows": rows, "issues": list(unique.values())}
    test = brief.get("test")
    if test:
        result["test_plan"] = abtest.plan(test["baseline_rate"], test["minimum_relative_lift"], len(creative),
                                          test.get("alpha", 0.05), test.get("power", 0.8),
                                          test.get("daily_units"), test.get("cost_per_thousand"),
                                          test.get("minimum_days", abtest.MIN_DAYS))
    return result


def write_csv(rows: list[dict], path: Path) -> None:
    fields = list(dict.fromkeys(k for row in rows for k in row))
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Creative variant matrix and naming generator.")
    ap.add_argument("--db", help="alternative database JSON")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="expand a brief into named variants")
    b.add_argument("brief")
    b.add_argument("--out", help="CSV file")
    b.add_argument("--json", help="JSON file")
    p = sub.add_parser("parse", help="decode an asset name back to its factors")
    p.add_argument("brief")
    p.add_argument("name")
    args = ap.parse_args(argv)
    try:
        brief = load_brief(args.brief)
        if args.cmd == "parse":
            validate(brief)
            print(json.dumps(parse_name(brief, args.name), indent=2))
            return 0
        result = build(brief, specdb.load_db(args.db))
        if args.out:
            write_csv(result["rows"], Path(args.out))
        if args.json:
            Path(args.json).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(f"{result['design']}: {result['cells']} creative cells, {result['files']} files")
        for row in result["rows"]:
            print(f"  {row['name']}  [{row['changed']}]")
        for issue in result["issues"]:
            print(f"{issue['level']} {issue['where']}: {issue['message']}")
        if "test_plan" in result:
            print(abtest.describe(result["test_plan"]))
        return 1 if any(i["level"] == "FAIL" for i in result["issues"]) else 0
    except (specdb.SpecError, KeyError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
