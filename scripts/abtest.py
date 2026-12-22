#!/usr/bin/env python3
"""Size a creative test before it runs and read it honestly afterwards.

    python abtest.py plan --baseline 0.01 --lift 0.2 --arms 4 --daily 40000 --cpm 8
    python abtest.py read --control 410 40000 --variant h2 498 40000 --planned 62000

`rate` metrics only (click-through, hold, conversion per unit). Two-sided
two-proportion z-test with a Bonferroni correction for several variants
against one control. Standard library only. Exit 0, or 2 on bad input.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from statistics import NormalDist

Z = NormalDist()
MIN_DAYS = 7  # TikTok's minimum; Meta's A/B testing page advises 14 (use --min-days 14)


def sample_size(p1: float, p2: float, alpha: float = 0.05, power: float = 0.8) -> int:
    """Units needed in each of two equal arms to detect p1 -> p2."""
    if not (0 < p1 < 1 and 0 < p2 < 1) or p1 == p2:
        raise ValueError("rates must be between 0 and 1 and differ")
    if not (0 < alpha < 1 and 0 < power < 1):
        raise ValueError("alpha and power must be between 0 and 1")
    mean = (p1 + p2) / 2
    a = Z.inv_cdf(1 - alpha / 2) * math.sqrt(2 * mean * (1 - mean))
    b = Z.inv_cdf(power) * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2))
    return math.ceil((a + b) ** 2 / (p2 - p1) ** 2)


def plan(baseline: float, lift: float, arms: int, alpha: float = 0.05, power: float = 0.8,
         daily_units: float | None = None, cpm: float | None = None, min_days: int = MIN_DAYS) -> dict:
    """arms includes the control. lift is relative (0.2 = 20 % better)."""
    if arms < 2:
        raise ValueError("a test needs at least two arms")
    if lift == 0:
        raise ValueError("lift must not be zero")
    adjusted = alpha / (arms - 1)
    per_arm = sample_size(baseline, baseline * (1 + lift), adjusted, power)
    out = {"baseline": baseline, "relative_lift": lift, "arms": arms, "alpha": alpha,
           "alpha_per_comparison": adjusted, "power": power, "per_arm": per_arm, "total": per_arm * arms}
    if daily_units:
        needed = math.ceil(out["total"] / daily_units)
        out["days_for_sample"] = needed
        out["recommended_days"] = math.ceil(max(needed, min_days) / 7) * 7  # whole weeks
    if cpm:
        out["media_cost_at_cpm"] = round(out["total"] / 1000 * cpm, 2)
    return out


def describe(p: dict) -> str:
    text = (f"test plan: {p['arms']} arms, {p['per_arm']:,} units per arm ({p['total']:,} total) to detect "
            f"{p['relative_lift']:+.0%} on {p['baseline']:.2%} at alpha {p['alpha']} "
            f"({p['alpha_per_comparison']:.4f} per comparison), power {p['power']:.0%}")
    if "recommended_days" in p:
        text += f"; run {p['recommended_days']} days"
        if p["recommended_days"] > 30:
            text += " (over Meta's 30-day A/B test maximum: fewer arms, a larger lift or an earlier metric)"
    if "media_cost_at_cpm" in p:
        text += f"; media at that CPM {p['media_cost_at_cpm']:,.0f}"
    return text


def p_text(p: float) -> str:
    return "p<0.0001" if p < 0.0001 else f"p={p:.4f}"


def compare(control: tuple[int, int], variant: tuple[int, int], alpha: float = 0.05) -> dict:
    """control/variant are (successes, units)."""
    (x1, n1), (x2, n2) = control, variant
    if not (0 <= x1 <= n1 and 0 <= x2 <= n2 and n1 and n2):
        raise ValueError("need 0 <= successes <= units and units > 0")
    p1, p2 = x1 / n1, x2 / n2
    pooled = (x1 + x2) / (n1 + n2)
    se0 = math.sqrt(pooled * (1 - pooled) * (1 / n1 + 1 / n2))
    z = (p2 - p1) / se0 if se0 else 0.0
    se = math.sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2)
    half = Z.inv_cdf(1 - alpha / 2) * se
    return {"control_rate": p1, "variant_rate": p2, "difference": p2 - p1,
            "relative_lift": (p2 / p1 - 1) if p1 else None, "interval": [p2 - p1 - half, p2 - p1 + half],
            "z": z, "p_value": 2 * (1 - Z.cdf(abs(z))),
            "small_counts": min(x1, n1 - x1, x2, n2 - x2) < 5}


def read(control: tuple[int, int], variants: list[tuple[str, int, int]], alpha: float = 0.05,
         planned: int | None = None) -> list[dict]:
    adjusted = alpha / len(variants)
    out = []
    for name, x, n in variants:
        r = compare(control, (x, n), adjusted)
        if r["small_counts"]:
            call = "too few events for this test"
        elif planned and min(n, control[1]) < planned:
            call = "not finished: below the planned sample"
        elif r["p_value"] >= adjusted:
            call = "no detectable difference"
        else:
            call = "better than control" if r["difference"] > 0 else "worse than control"
        out.append(dict(r, name=name, alpha_per_comparison=adjusted, call=call))
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Plan and read creative A/B tests on rate metrics.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan", help="sample size, duration and media cost")
    p.add_argument("--baseline", type=float, required=True, help="current rate, e.g. 0.01")
    p.add_argument("--lift", type=float, required=True, help="smallest relative lift worth finding, e.g. 0.2")
    p.add_argument("--arms", type=int, default=2, help="including the control")
    p.add_argument("--alpha", type=float, default=0.05)
    p.add_argument("--power", type=float, default=0.8)
    p.add_argument("--daily", type=float, help="units (impressions or users) per day, all arms together")
    p.add_argument("--min-days", type=int, default=MIN_DAYS, help="shortest run in days (default 7; use 14 for Meta)")
    p.add_argument("--cpm", type=float, help="cost per thousand units")
    p.add_argument("--json", action="store_true")
    r = sub.add_parser("read", help="compare variants with the control")
    r.add_argument("--control", nargs=2, type=int, required=True, metavar=("SUCCESSES", "UNITS"))
    r.add_argument("--variant", nargs=3, action="append", required=True, metavar=("NAME", "SUCCESSES", "UNITS"))
    r.add_argument("--alpha", type=float, default=0.05)
    r.add_argument("--planned", type=int, help="planned units per arm; smaller samples are not called")
    r.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        if args.cmd == "plan":
            result = plan(args.baseline, args.lift, args.arms, args.alpha, args.power, args.daily, args.cpm, args.min_days)
            print(json.dumps(result, indent=2) if args.json else describe(result))
        else:
            variants = [(v[0], int(v[1]), int(v[2])) for v in args.variant]
            result = read(tuple(args.control), variants, args.alpha, args.planned)
            if args.json:
                print(json.dumps(result, indent=2))
            for row in [] if args.json else result:
                lo, hi = row["interval"]
                lift = "n/a" if row["relative_lift"] is None else f"{row['relative_lift']:+.1%}"
                print(f"{row['name']}: {row['variant_rate']:.3%} vs {row['control_rate']:.3%}, lift {lift}, "
                      f"difference {lo * 100:+.3f} to {hi * 100:+.3f} points, {p_text(row['p_value'])} "
                      f"(threshold {row['alpha_per_comparison']:.4f}): {row['call']}")
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
