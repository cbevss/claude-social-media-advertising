#!/usr/bin/env python3
"""Check a video file against one or more ad placements with ffprobe.

    python conform.py ad.mp4 --placement meta-instagram-reels --placement tiktok-infeed
    python conform.py ad.mp4 --placement youtube-bumper --analyse --json report.json

Levels: FAIL breaks a published limit; WARN misses a published recommendation or
a production default (marked "house"); INFO is advisory.

Exit status: 0 no FAIL, 1 at least one FAIL (or WARN with --strict), 2 usage or
tool error. FFmpeg tools are found on PATH, or set FFMPEG and FFPROBE.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import specdb  # noqa: E402

LUFS_TOLERANCE = 2.0  # house: published targets carry no tolerance
MAX_TRUE_PEAK = -1.0  # house: EBU R 128 maximum permitted true peak


def tool(name: str) -> str:
    found = os.environ.get(name.upper()) or shutil.which(name)
    if not found:
        raise specdb.SpecError(f"{name} not found. Install FFmpeg, add it to PATH or set {name.upper()}.")
    return found


def run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")


# ------------------------------------------------------------- MP4 container

def mp4_layout(path: str | Path) -> dict | None:
    """Edit lists and moov position of an ISO base media file; None if not one."""
    size = Path(path).stat().st_size
    top: list[str] = []
    edit_lists = 0
    with open(path, "rb") as fh:
        def walk(start: int, end: int, depth: int) -> None:
            nonlocal edit_lists
            pos = start
            while pos + 8 <= end:
                fh.seek(pos)
                length, kind = struct.unpack(">I4s", fh.read(8))
                header = 8
                if length == 1:
                    length = struct.unpack(">Q", fh.read(8))[0]
                    header = 16
                elif length == 0:
                    length = end - pos
                if length < header:
                    return
                name = kind.decode("latin-1")
                if depth == 0:
                    top.append(name)
                if name == "elst":
                    edit_lists += 1
                if name in ("moov", "trak", "edts"):
                    walk(pos + header, min(pos + length, end), depth + 1)
                pos += length

        walk(0, size, 0)
    if "ftyp" not in top and "moov" not in top:
        return None
    faststart = "moov" in top and ("mdat" not in top or top.index("moov") < top.index("mdat"))
    return {"edit_lists": edit_lists, "faststart": faststart, "fragmented": "moof" in top}


# ------------------------------------------------------------------- probing

def container_of(format_name: str, brand: str, suffix: str) -> str:
    names = format_name.split(",")
    if "mov" in names:
        brand = brand.strip()
        if brand == "qt":
            return "mov"
        if brand.startswith("3g"):
            return "3gp"
        return "m4v" if suffix == ".m4v" else "mp4"
    if "matroska" in names:
        return "webm" if suffix == ".webm" else "mkv"
    return {"mpeg": "mpeg", "avi": "avi", "gif": "gif", "flv": "flv", "asf": "wmv"}.get(names[0], names[0])


def is_variable_rate(times: list[float]) -> bool:
    """True if frame intervals differ by more than 1.5 ms (absorbs ms timebases)."""
    ordered = sorted(times)
    steps = [b - a for a, b in zip(ordered, ordered[1:])]
    return bool(steps) and max(steps) - min(steps) > 0.0015


def probe(path: str | Path) -> dict:
    path = Path(path)
    if not path.is_file():
        raise specdb.SpecError(f"no such file: {path}")
    done = run([tool("ffprobe"), "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)])
    if done.returncode:
        raise specdb.SpecError(f"ffprobe could not read {path.name}: {done.stderr.strip()}")
    data = json.loads(done.stdout)
    fmt = data.get("format", {})
    video = next((s for s in data["streams"] if s["codec_type"] == "video"
                  and not s.get("disposition", {}).get("attached_pic")), None)
    audio = next((s for s in data["streams"] if s["codec_type"] == "audio"), None)
    if video is None:
        raise specdb.SpecError(f"{path.name}: no video stream")

    num, den = (video.get("sample_aspect_ratio") or "1:1").split(":")
    sar = float(num) / float(den) if float(num) and float(den) else 1.0
    rotation = next((int(d["rotation"]) for d in video.get("side_data_list", []) if "rotation" in d), 0)
    width, height = video["width"], video["height"]
    if abs(rotation) % 180 == 90:
        width, height = height, width

    packets = run([tool("ffprobe"), "-v", "error", "-select_streams", "v:0", "-show_entries",
                   "packet=pts_time", "-of", "csv=p=0", str(path)]).stdout
    times = [float(line.split(",")[0]) for line in packets.split() if line.split(",")[0] not in ("", "N/A")]

    def rate(value: str) -> float:
        a, b = value.split("/")
        return float(a) / float(b) if float(b) else 0.0

    fps = rate(video.get("avg_frame_rate", "0/0")) or rate(video.get("r_frame_rate", "0/0"))
    file_bytes = path.stat().st_size
    fmt_duration = float(fmt.get("duration", 0) or 0)
    info = {
        "file": path.name,
        "bytes": file_bytes,
        "container": container_of(fmt.get("format_name", ""), fmt.get("tags", {}).get("major_brand", ""),
                                  path.suffix.lower()),
        "duration_s": float(video.get("duration") or fmt_duration),
        "container_duration_s": fmt_duration,
        "video": {
            "codec": video.get("codec_name"), "width": width, "height": height, "sar": sar,
            "rotation": rotation, "fps": fps, "variable_rate": is_variable_rate(times),
            "field_order": video.get("field_order", "unknown"), "pix_fmt": video.get("pix_fmt"),
            "primaries": video.get("color_primaries"), "transfer": video.get("color_transfer"),
            "kbps": float(video.get("bit_rate") or fmt.get("bit_rate") or 0) / 1000.0,
        },
        "audio": None,
        "layout": mp4_layout(path),
    }
    if audio:
        info["audio"] = {
            "codec": audio.get("codec_name"), "channels": audio.get("channels"),
            "sample_rate": int(audio.get("sample_rate", 0)),
            "kbps": float(audio.get("bit_rate", 0)) / 1000.0,
            "duration_s": float(audio.get("duration") or fmt_duration),
        }
    return info


# --------------------------------------------------------- signal analysis

def parse_ebur128(log: str) -> dict:
    summary = log[log.rfind("Summary:"):]
    out = {}
    integrated = re.search(r"I:\s+(-?[\d.]+|-inf|nan) LUFS", summary)
    peak = re.search(r"Peak:\s+(-?[\d.]+|-inf) dBFS", summary)
    if integrated:
        out["lufs"] = float(integrated.group(1))
    if peak:
        out["true_peak"] = float(peak.group(1))
    return out


def interval_total(log: str, kind: str, total: float) -> float:
    """Total seconds of silencedetect or freezedetect intervals, open ones closed at the end."""
    starts = [float(v) for v in re.findall(rf"{kind}_start: (-?[\d.]+)", log)]
    ends = [float(v) for v in re.findall(rf"{kind}_end: (-?[\d.]+)", log)]
    ends += [total] * (len(starts) - len(ends))
    return sum(max(0.0, min(e, total) - max(s, 0.0)) for s, e in zip(starts, ends))


def analyse(path: str | Path, info: dict) -> dict:
    """Decode the file and measure loudness, silence and static picture."""
    base = [tool("ffmpeg"), "-hide_banner", "-nostats", "-i", str(path)]
    out: dict = {}
    duration = info["duration_s"]
    frozen = run(base + ["-map", "0:v:0", "-vf", "freezedetect=n=0.001:d=1", "-f", "null", "-"])
    if frozen.returncode:
        raise specdb.SpecError(f"freezedetect failed: {frozen.stderr.strip()[-300:]}")
    out["static_fraction"] = interval_total(frozen.stderr, "freeze", duration) / duration if duration else 0.0
    if info["audio"]:
        sound = run(base + ["-map", "0:a:0", "-af", "ebur128=peak=true:framelog=verbose,silencedetect=n=-50dB:d=0.5",
                            "-f", "null", "-"])
        if sound.returncode:
            raise specdb.SpecError(f"audio analysis failed: {sound.stderr.strip()[-300:]}")
        out.update(parse_ebur128(sound.stderr))
        out["silent_fraction"] = interval_total(sound.stderr, "silence", duration) / duration if duration else 0.0
    return out


# -------------------------------------------------------------------- checks

def check(info: dict, placement: dict, analysis: dict | None = None) -> list[dict]:
    """Pure comparison of probed facts with one placement. Returns findings."""
    findings: list[dict] = []
    video, audio = info["video"], info["audio"]
    w, h = video["width"], video["height"]

    def add(level: str, rule: str, message: str, basis: str = "published") -> None:
        findings.append({"level": level, "rule": rule, "message": message, "basis": basis})

    for section, level in (("required", "FAIL"), ("recommended", "WARN")):
        spec = placement.get(section, {})

        def bad(rule: str, message: str) -> None:
            add(level, rule, message)

        tol = spec.get("ratio_tolerance_pct", placement.get("recommended", {}).get("ratio_tolerance_pct", 0.5))
        if "containers" in spec and info["container"] not in spec["containers"]:
            bad("container", f"{info['container']} is not one of {', '.join(spec['containers'])}")
        if "video_codecs" in spec and video["codec"] not in spec["video_codecs"]:
            bad("video_codec", f"{video['codec']} is not one of {', '.join(spec['video_codecs'])}")
        if "audio_codecs" in spec and audio:
            family = "pcm" if str(audio["codec"]).startswith("pcm") else audio["codec"]
            if family not in spec["audio_codecs"]:
                bad("audio_codec", f"{audio['codec']} is not one of {', '.join(spec['audio_codecs'])}")
        if "audio_channels" in spec and audio and audio["channels"] != spec["audio_channels"]:
            bad("audio_channels", f"{audio['channels']} channel(s), expected {spec['audio_channels']}")
        if "min_audio_kbps" in spec and audio and audio["kbps"] and audio["kbps"] < spec["min_audio_kbps"] * 0.95:
            bad("audio_bitrate", f"measured {audio['kbps']:.0f} kbps, expected {spec['min_audio_kbps']}")
        if "max_audio_sample_rate" in spec and audio and audio["sample_rate"] >= spec["max_audio_sample_rate"]:
            bad("audio_sample_rate", f"{audio['sample_rate']} Hz, must be below {spec['max_audio_sample_rate']}")
        if spec.get("audio_required"):
            if not audio:
                bad("audio", "no audio stream")
            elif analysis and analysis.get("silent_fraction", 0) > 0.99:
                bad("audio", "audio stream is silent")
        if "max_bytes" in spec and info["bytes"] > spec["max_bytes"]:
            bad("file_size", f"{info['bytes']} bytes exceeds {spec['max_bytes']}")
        if "min_bytes" in spec and info["bytes"] < spec["min_bytes"]:
            bad("file_size", f"{info['bytes']} bytes is under {spec['min_bytes']}")
        frame = 1.0 / video["fps"] if video["fps"] else 0.04
        if "max_duration_s" in spec and info["duration_s"] > spec["max_duration_s"] + frame / 2:
            bad("duration", f"{info['duration_s']:.3f} s is over {spec['max_duration_s']} s")
        if "min_duration_s" in spec and info["duration_s"] < spec["min_duration_s"] - frame / 2:
            bad("duration", f"{info['duration_s']:.3f} s is under {spec['min_duration_s']} s")
        if "min_width" in spec and w < spec["min_width"]:
            bad("width", f"{w} px wide, minimum {spec['min_width']}")
        if "min_height" in spec and h < spec["min_height"]:
            bad("height", f"{h} px high, minimum {spec['min_height']}")
        long = spec.get("min_width_for_long")
        if long and info["duration_s"] >= long["from_s"] and w < long["width"]:
            bad("width", f"{w} px wide; {long['width']} needed from {long['from_s']} s")
        if "ratios" in spec and not specdb.match_ratio(w, h, spec["ratios"], tol):
            bad("aspect_ratio", f"{w}x{h} is not {' or '.join(spec['ratios'])}")
        aspect = w / h
        if "aspect_above" in spec and aspect <= spec["aspect_above"]:
            bad("aspect_ratio", f"width/height {aspect:.3f} must be above {spec['aspect_above']}")
        if "aspect_below" in spec and aspect >= spec["aspect_below"]:
            bad("aspect_ratio", f"width/height {aspect:.3f} must be below {spec['aspect_below']}")
        if "aspect_at_least" in spec and aspect < spec["aspect_at_least"] - 0.005:
            bad("aspect_ratio", f"width/height {aspect:.3f} must be at least {spec['aspect_at_least']}")
        ratio = specdb.match_ratio(w, h, list(spec.get("min_size_by_ratio", {})), tol)
        if ratio:
            mw, mh = spec["min_size_by_ratio"][ratio]
            if w < mw or h < mh:
                bad("resolution", f"{w}x{h} is under {mw}x{mh} for {ratio}")
        ratio = specdb.match_ratio(w, h, list(spec.get("size_range_by_ratio", {})), tol)
        if ratio:
            (lw, lh), (hw, hh) = spec["size_range_by_ratio"][ratio]
            if not (lw <= w <= hw and lh <= h <= hh):
                bad("resolution", f"{w}x{h} is outside {lw}x{lh} to {hw}x{hh} for {ratio}")
        if "max_fps" in spec:
            if video["fps"] > spec["max_fps"] + 0.001:
                bad("frame_rate", f"{video['fps']:.3f} fps is over {spec['max_fps']}")
            elif abs(video["fps"] - spec["max_fps"]) <= 0.001:
                add("WARN", "frame_rate", f"exactly {spec['max_fps']} fps; the page wording is 'less than'")
        if "min_video_kbps" in spec and video["kbps"] < spec["min_video_kbps"]:
            bad("video_bitrate", f"{video['kbps']:.0f} kbps is under {spec['min_video_kbps']}")
        if spec.get("fixed_frame_rate") and video["variable_rate"]:
            bad("frame_rate", "variable frame rate")
        if spec.get("progressive") and video["field_order"] not in ("progressive", "unknown"):
            bad("scan", f"interlaced ({video['field_order']})")
        if spec.get("square_pixels") and abs(video["sar"] - 1.0) > 0.001:
            bad("pixel_aspect", f"sample aspect ratio {video['sar']:.4f}, expected 1")
        if spec.get("no_edit_lists") and info["layout"] and info["layout"]["edit_lists"]:
            bad("edit_list", "container holds edit lists (elst)")
        if analysis:
            if "max_static_fraction" in spec and analysis.get("static_fraction", 0) > spec["max_static_fraction"]:
                bad("static_picture", f"{analysis['static_fraction']:.0%} of the duration is frozen")
            target, lufs = spec.get("target_lufs"), analysis.get("lufs")
            if target is not None and lufs is not None and abs(lufs - target) > LUFS_TOLERANCE:
                bad("loudness", f"{lufs:.1f} LUFS, target {target} (tolerance {LUFS_TOLERANCE} is house)")

    # Production defaults that apply to every placement.
    house = lambda level, rule, msg: add(level, rule, msg, "house")  # noqa: E731
    if video["rotation"]:
        house("WARN", "rotation", f"display rotation {video['rotation']} deg is stored; re-encode upright")
    if video["pix_fmt"] not in ("yuv420p", "yuvj420p"):
        house("WARN", "pixel_format", f"{video['pix_fmt']}; deliver yuv420p")
    if video["primaries"] not in (None, "bt709", "unknown") or video["transfer"] in ("smpte2084", "arib-std-b67"):
        house("WARN", "colour", f"primaries {video['primaries']}, transfer {video['transfer']}; deliver BT.709 SDR")
    elif video["primaries"] is None:
        house("INFO", "colour", "colour primaries are not tagged; tag BT.709")
    if info["layout"] and not info["layout"]["faststart"]:
        house("WARN", "faststart", "moov atom follows the media data; remux with -movflags +faststart")
    if not audio:
        house("WARN", "audio", "no audio stream; add music or voice even though the ad must read muted")
    elif audio["duration_s"] - info["duration_s"] > 0.1:
        house("WARN", "audio_length", f"audio runs {audio['duration_s'] - info['duration_s']:.2f} s past the picture")
    limit = placement.get("required", {}).get("max_duration_s")
    if limit and info["duration_s"] <= limit + 0.001 < info["container_duration_s"]:
        house("WARN", "container_duration", f"container runs {info['container_duration_s']:.3f} s, past the "
              f"{limit} s limit even though the picture fits; trim the audio")
    if analysis:
        if analysis.get("silent_fraction", 0) > 0.99:
            house("WARN", "audio", "audio stream is silent")
        if analysis.get("true_peak", -99) > MAX_TRUE_PEAK:
            house("WARN", "true_peak", f"{analysis['true_peak']:.1f} dBTP is above {MAX_TRUE_PEAK}")
    target = placement.get("info", {})
    res = target.get("resolution")
    if not res:
        ratio = specdb.match_ratio(w, h, list(target.get("resolution_by_ratio", {})))
        res = target.get("resolution_by_ratio", {}).get(ratio)
    if res and (w < res[0] or h < res[1]):
        add("INFO", "resolution", f"{w}x{h}; the platform lists {res[0]}x{res[1]}")
    order = {"FAIL": 0, "WARN": 1, "INFO": 2}
    unique = {(f["rule"], f["message"]): f for f in sorted(findings, key=lambda f: -order[f["level"]])}
    return sorted(unique.values(), key=lambda f: (order[f["level"]], f["rule"], f["message"]))


def verdict(findings: list[dict]) -> str:
    levels = {f["level"] for f in findings}
    return "FAIL" if "FAIL" in levels else "WARN" if "WARN" in levels else "PASS"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Check video files against ad placement specifications.")
    ap.add_argument("files", nargs="+", help="video files")
    ap.add_argument("--placement", "-p", action="append", required=True, help="placement id (repeatable)")
    ap.add_argument("--analyse", action="store_true", help="also decode for loudness, silence and frozen picture")
    ap.add_argument("--db", help="alternative database JSON")
    ap.add_argument("--json", metavar="FILE", help="write the report as JSON ('-' for stdout)")
    ap.add_argument("--strict", action="store_true", help="exit 1 on warnings too")
    args = ap.parse_args(argv)
    try:
        db = specdb.load_db(args.db)
        placements = [specdb.get_placement(db, p) for p in args.placement]
        report = []
        for name in args.files:
            info = probe(name)
            analysis = analyse(name, info) if args.analyse else None
            for p in placements:
                found = check(info, p, analysis)
                report.append({"file": info["file"], "placement": p["id"], "verdict": verdict(found),
                               "findings": found, "facts": info, "analysis": analysis})
    except specdb.SpecError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    age = specdb.age_days(db)
    if args.json == "-":
        print(json.dumps(report, indent=2))
    else:
        for r in report:
            print(f"{r['verdict']:4} {r['file']} -> {r['placement']}")
            for f in r["findings"]:
                tag = " (house)" if f["basis"] == "house" else ""
                print(f"     {f['level']:4} {f['rule']}: {f['message']}{tag}")
        if args.json:
            Path(args.json).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if age > specdb.STALE_DAYS:
        print(f"warning: specifications were checked {age} days ago; re-verify at the source URLs", file=sys.stderr)
    bad = {"FAIL", "WARN"} if args.strict else {"FAIL"}
    return 1 if any(r["verdict"] in bad for r in report) else 0


if __name__ == "__main__":
    sys.exit(main())
