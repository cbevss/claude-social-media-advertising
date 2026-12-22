"""Known-answer, schema and round-trip tests. FFmpeg tests skip when it is absent."""
from __future__ import annotations

import copy
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import abtest  # noqa: E402
import conform  # noqa: E402
import preflight  # noqa: E402
import safezone  # noqa: E402
import specdb  # noqa: E402
import variants  # noqa: E402

FFMPEG = os.environ.get("FFMPEG") or shutil.which("ffmpeg")
FFPROBE = os.environ.get("FFPROBE") or shutil.which("ffprobe")
needs_ffmpeg = pytest.mark.skipif(not (FFMPEG and FFPROBE), reason="FFmpeg not installed")

DB = specdb.load_db()


@pytest.mark.parametrize("script", ["specdb", "conform", "safezone", "variants", "abtest", "preflight"])
def test_help(script):
    done = subprocess.run([sys.executable, str(ROOT / "scripts" / f"{script}.py"), "--help"], capture_output=True)
    assert done.returncode == 0 and b"usage" in done.stdout


# ------------------------------------------------------------------ database

RULE_KEYS = {
    "containers", "video_codecs", "audio_codecs", "audio_channels", "min_audio_kbps", "max_audio_sample_rate",
    "audio_required", "max_bytes", "min_bytes", "max_duration_s", "min_duration_s", "min_width", "min_height",
    "min_width_for_long", "ratios", "ratio_tolerance_pct", "aspect_above", "aspect_below", "aspect_at_least",
    "min_size_by_ratio", "size_range_by_ratio", "max_fps", "min_video_kbps", "fixed_frame_rate", "progressive",
    "square_pixels", "no_edit_lists", "max_static_fraction", "target_lufs",
}


def test_database_is_sound():
    ids = [p["id"] for p in DB["placements"]]
    assert len(ids) == len(set(ids))
    for source in DB["sources"].values():
        assert source["url"].startswith("https://")
        dt.date.fromisoformat(source["checked"])
    for p in DB["placements"]:
        assert p["sources"] and all(s in DB["sources"] for s in p["sources"]), p["id"]
        for section in ("required", "recommended"):
            assert set(p[section]) <= RULE_KEYS, (p["id"], section, set(p[section]) - RULE_KEYS)
        for zone in p["safe_zones"]:
            assert zone["source"] in DB["sources"]
            assert zone["basis"] in ("published", "related-format")
            assert set(zone["insets"]) == {"top", "right", "bottom", "left"}


def test_staleness():
    checked = dt.date.fromisoformat(DB["checked"])
    assert specdb.age_days(DB, checked + dt.timedelta(days=100)) == 100


def test_unknown_placement_names_the_known_ones():
    with pytest.raises(specdb.SpecError, match="meta-instagram-reels"):
        specdb.get_placement(DB, "nope")


# ----------------------------------------------------------------- geometry

def test_meta_percent_zone_in_pixels_rounds_outwards():
    rects, _, _ = specdb.combined_forbidden(DB, ["meta-instagram-reels"], 1080, 1920)
    # 14 % of 1920 = 268.8 -> 269, 35 % = 672, 6 % of 1080 = 64.8 -> 65
    assert specdb.largest_safe_rect(rects, 1080, 1920) == (65, 269, 1015, 1248)


def test_youtube_vertical_zone_matches_google_figures():
    rects, _, _ = specdb.combined_forbidden(DB, ["youtube-shorts"], 1080, 1920)
    assert specdb.largest_safe_rect(rects, 1080, 1920) == (48, 288, 888, 1248)  # 840 x 960


def test_combined_zone_is_the_intersection():
    rects, covered, missing = specdb.combined_forbidden(
        DB, ["meta-instagram-reels", "youtube-shorts", "tiktok-infeed"], 1080, 1920)
    assert covered == ["meta-instagram-reels", "youtube-shorts"] and missing == ["tiktok-infeed"]
    assert specdb.largest_safe_rect(rects, 1080, 1920) == (65, 288, 888, 1248)


def test_snapchat_corner_is_covered():
    # 10 % top, 35 % bottom, 6 % sides, bottom right corner 15 % by 45 %
    rects, _, _ = specdb.combined_forbidden(DB, ["snapchat-video"], 1080, 1920)
    assert specdb.largest_safe_rect(rects, 1080, 1920) == (65, 192, 918, 1248)
    corner = {"size": [1080, 1920], "elements": [{"name": "cta", "box": [900, 1100, 100, 80]}]}
    assert safezone.check_elements(corner, DB, ["snapchat-video"])["problems"]


def test_zone_scales_with_canvas():
    rects, _, _ = specdb.combined_forbidden(DB, ["youtube-shorts"], 540, 960)
    assert specdb.largest_safe_rect(rects, 540, 960) == (24, 144, 444, 624)


def test_zone_is_not_applied_to_another_shape():
    assert specdb.zone_for_canvas(specdb.get_placement(DB, "youtube-shorts"), 1080, 1350) is None


def test_largest_rect_against_brute_force():
    rng = np.random.default_rng(3)
    for _ in range(25):
        rects = []
        for _ in range(4):
            x, y = rng.integers(0, 18, 2)
            w, h = rng.integers(1, 10, 2)
            rects.append((int(x), int(y), int(min(24, x + w)), int(min(24, y + h))))
        mask = np.zeros((24, 24), bool)
        for x0, y0, x1, y1 in rects:
            mask[y0:y1, x0:x1] = True
        height = np.zeros(24, int)
        best = 0
        for row in mask:
            height = np.where(row, 0, height + 1)
            for i in range(24):
                for j in range(i, 24):
                    best = max(best, int(height[i:j + 1].min()) * (j - i + 1))
        x0, y0, x1, y1 = specdb.largest_safe_rect(rects, 24, 24)
        assert not mask[y0:y1, x0:x1].any()
        assert (x1 - x0) * (y1 - y0) == best


def test_element_check():
    spec = {"size": [1080, 1920], "elements": [{"name": "ok", "box": [100, 400, 500, 100]},
                                               {"name": "low", "box": [100, 1200, 500, 100]}]}
    out = safezone.check_elements(spec, DB, ["youtube-shorts"])
    assert [p["element"] for p in out["problems"]] == ["low"]
    assert "52 px" in out["problems"][0]["detail"]  # bottom edge 1300, zone starts 1248


def test_zone_override(tmp_path):
    db = specdb.load_db(zones=ROOT / "templates" / "zones-override.json")
    _, covered, missing = specdb.combined_forbidden(db, ["tiktok-infeed"], 1080, 1920)
    assert covered == ["tiktok-infeed"] and not missing


def test_overlay_pixels():
    rects, _, _ = specdb.combined_forbidden(DB, ["youtube-shorts"], 1080, 1920)
    img = safezone.draw_overlay(1080, 1920, rects, "x")
    assert img.getpixel((540, 100))[3] == 110 and img.getpixel((540, 800))[3] == 0


# ------------------------------------------------------------------- checker

def facts(**video):
    base = {"codec": "h264", "width": 1080, "height": 1920, "sar": 1.0, "rotation": 0, "fps": 30.0,
            "variable_rate": False, "field_order": "progressive", "pix_fmt": "yuv420p", "primaries": "bt709",
            "transfer": "bt709", "kbps": 8000.0}
    base.update(video)
    return {"file": "a.mp4", "bytes": 5_000_000, "container": "mp4", "duration_s": 6.0, "container_duration_s": 6.0,
            "video": base, "audio": {"codec": "aac", "channels": 2, "sample_rate": 48000, "kbps": 160.0,
                                     "duration_s": 6.0},
            "layout": {"edit_lists": 0, "faststart": True, "fragmented": False}}


def rules(info, pid, level=None, analysis=None):
    return {f["rule"] for f in conform.check(info, specdb.get_placement(DB, pid), analysis)
            if level is None or f["level"] == level}


def test_clean_facts_pass():
    for pid in ("meta-instagram-reels", "youtube-shorts", "tiktok-infeed", "youtube-bumper"):
        assert conform.verdict(conform.check(facts(), specdb.get_placement(DB, pid))) == "PASS", pid


def test_published_limits_fail_and_recommendations_warn():
    long = dict(facts(), duration_s=6.5, container_duration_s=6.5)
    assert "duration" in rules(long, "youtube-bumper", "FAIL")
    assert "aspect_ratio" in rules(facts(width=1920, height=1080), "meta-instagram-reels", "WARN")
    assert "aspect_ratio" in rules(facts(width=1920, height=1080), "snapchat-video", "FAIL")
    assert "frame_rate" in rules(facts(fps=60.0), "linkedin-video", "FAIL")
    assert "frame_rate" in rules(facts(fps=30.0), "linkedin-video", "WARN")
    assert "frame_rate" not in rules(facts(fps=30000 / 1001), "linkedin-video")


def test_one_frame_tolerance_on_duration():
    assert "duration" not in rules(dict(facts(), duration_s=6.01, container_duration_s=6.01), "youtube-bumper")
    assert "duration" in rules(dict(facts(), duration_s=6.05, container_duration_s=6.05), "youtube-bumper")


def test_conditional_width_for_long_reels():
    short = facts(width=400, height=712)
    assert "width" not in rules(short, "meta-instagram-reels")
    assert "width" in rules(dict(short, duration_s=31.0), "meta-instagram-reels", "FAIL")


def test_tiktok_two_length_rules():
    info = dict(facts(), duration_s=90.0, container_duration_s=90.0)
    assert "duration" in rules(info, "tiktok-infeed", "WARN")
    assert "duration" not in rules(info, "tiktok-infeed", "FAIL")


def test_analysis_rules():
    silent = {"silent_fraction": 1.0, "static_fraction": 0.8, "lufs": -30.0}
    assert "audio" in rules(facts(), "tiktok-infeed", "FAIL", silent)
    assert "static_picture" in rules(facts(), "tiktok-infeed", "WARN", silent)
    assert "loudness" in rules(facts(), "snapchat-video", "WARN", silent)


def test_log_parsers():
    log = "x\nSummary:\n\n  Integrated loudness:\n    I:         -16.2 LUFS\n\n  True peak:\n    Peak:       -1.4 dBFS\n"
    assert conform.parse_ebur128(log) == {"lufs": -16.2, "true_peak": -1.4}
    frozen = "freeze_start: 1\nfreeze_end: 3\nfreeze_start: 5\n"
    assert conform.interval_total(frozen, "freeze", 6.0) == pytest.approx(3.0)


def test_variable_rate_detection():
    assert not conform.is_variable_rate([n * 1001 / 30000 for n in range(60)])
    assert not conform.is_variable_rate([round(n / 29.97, 3) for n in range(60)])  # millisecond timebase
    assert conform.is_variable_rate([0, 1 / 30, 2 / 30, 4 / 30])


def box(kind: bytes, body: bytes = b"") -> bytes:
    return (8 + len(body)).to_bytes(4, "big") + kind + body


def test_mp4_box_parser(tmp_path):
    trak = box(b"trak", box(b"edts", box(b"elst", bytes(16))))
    path = tmp_path / "a.mp4"
    path.write_bytes(box(b"ftyp", b"isom") + box(b"mdat", bytes(32)) + box(b"moov", trak + trak))
    assert conform.mp4_layout(path) == {"edit_lists": 2, "faststart": False, "fragmented": False}
    path.write_bytes(box(b"ftyp", b"isom") + box(b"moov") + box(b"mdat"))
    assert conform.mp4_layout(path)["faststart"] is True
    path.write_bytes(b"not a media file")
    assert conform.mp4_layout(path) is None


# -------------------------------------------------------------- experiments

def test_sample_size_known_answer():
    # p1 0.50, p2 0.60, alpha 0.05 two-sided, power 0.8: the textbook figure is 388 per arm
    assert abtest.sample_size(0.5, 0.6) == 388


def test_sample_size_delivers_its_power():
    n = abtest.sample_size(0.01, 0.012)
    rng = np.random.default_rng(11)
    runs = 3000
    a, b = rng.binomial(n, 0.01, runs), rng.binomial(n, 0.012, runs)
    hits = sum(abtest.compare((int(x), n), (int(y), n))["p_value"] < 0.05 for x, y in zip(a, b))
    assert 0.77 < hits / runs < 0.83


def test_more_arms_need_more_per_arm_and_days_are_whole_weeks():
    two, four = abtest.plan(0.01, 0.2, 2), abtest.plan(0.01, 0.2, 4, daily_units=40000)
    assert four["per_arm"] > two["per_arm"]
    assert four["recommended_days"] == 7
    assert abtest.plan(0.01, 0.2, 4, daily_units=40000, min_days=14)["recommended_days"] == 14


def test_read_refuses_early_and_tiny_samples():
    early = abtest.read((10, 1000), [("a", 30, 1000)], planned=40000)[0]
    assert early["call"].startswith("not finished")
    assert abtest.read((1, 100), [("a", 3, 100)])[0]["call"].startswith("too few")
    assert abtest.read((400, 40000), [("a", 520, 40000)])[0]["call"] == "better than control"


# ------------------------------------------------------------------- matrix

BRIEF = variants.load_brief(ROOT / "templates" / "brief.json")


def test_matrix_designs():
    assert len(variants.cells(BRIEF)) == 4  # control + 2 hooks + 1 cta
    assert len(variants.cells(dict(BRIEF, design="full"))) == 6


def test_wrong_shape_is_reported():
    brief = dict(BRIEF, exports=[{"placement": "snapchat-video", "ratio": "4:5", "duration_s": 6},
                                 {"placement": "meta-facebook-feed", "ratio": "9:16", "duration_s": 6}])
    issues = {i["where"]: i["level"] for i in variants.build(brief, DB)["issues"]}
    assert issues["snapchat-video"] == "FAIL" and issues["meta-facebook-feed"] == "WARN"


def test_every_name_round_trips():
    result = variants.build(BRIEF, DB)
    assert result["files"] == 12 and not [i for i in result["issues"] if i["level"] == "FAIL"]
    for row in result["rows"]:
        parsed = variants.parse_name(BRIEF, row["name"] + ".mp4")
        assert parsed["placement"] == row["placement"] and parsed["ratio"] == row["ratio"]
        assert parsed["levels"] == {"hook": row["hook"], "cta": row["cta"]}


def test_bad_names_and_briefs_are_rejected():
    with pytest.raises(specdb.SpecError):
        variants.parse_name(BRIEF, "tidewell-refill_uk_h9-c1_youtube-bumper_9x16_6s_v01")
    with pytest.raises(specdb.SpecError, match="campaign or market"):
        variants.parse_name(BRIEF, "other_uk_h1-c1_youtube-bumper_9x16_6s_v01")
    dup = copy.deepcopy(BRIEF)
    dup["factors"]["cta"][0]["code"] = "h1"
    with pytest.raises(specdb.SpecError, match="used twice"):
        variants.build(dup, DB)


def test_copy_and_duration_limits_are_reported():
    brief = copy.deepcopy(BRIEF)
    brief["copy"]["primary_text"] = "x" * 60
    brief["exports"] = [{"placement": "meta-instagram-reels", "ratio": "9:16", "duration_s": 6},
                        {"placement": "youtube-bumper", "ratio": "9:16", "duration_s": 10}]
    issues = variants.build(brief, DB)["issues"]
    assert any(i["level"] == "WARN" and "primary_text" in i["where"] for i in issues)
    assert any(i["level"] == "FAIL" and i["where"] == "youtube-bumper" for i in issues)


def test_yaml_brief(tmp_path):
    import yaml

    path = tmp_path / "b.yaml"
    path.write_text(yaml.safe_dump(BRIEF), encoding="utf-8")
    assert variants.load_brief(path) == BRIEF


# ----------------------------------------------------------------- captions

def test_srt_checks():
    cues = preflight.parse_srt("1\n00:00:00,000 --> 00:00:02,000\nHello\n\n2\n00:00:01,500 --> 00:00:09,000\n<i>x</i>\n")
    messages = " | ".join(f["message"] for f in preflight.check_captions(cues, 6.0))
    assert "overlaps" in messages and "after the video" in messages and "formatting" in messages


def test_templates_load():
    for name in ("delivery-manifest.json", "elements.json", "zones-override.json", "brief.json"):
        json.loads((ROOT / "templates" / name).read_text(encoding="utf-8"))
    spec = json.loads((ROOT / "templates" / "elements.json").read_text(encoding="utf-8"))
    assert not safezone.check_elements(spec, DB, ["meta-instagram-reels", "youtube-shorts"])["problems"]


# ------------------------------------------------------------- with FFmpeg

def make_clips(folder: Path):
    sys.path.insert(0, str(ROOT / "examples" / "basic"))
    import make_clips as maker

    maker.make(folder)


@pytest.fixture(scope="module")
def clips(tmp_path_factory):
    folder = tmp_path_factory.mktemp("clips")
    make_clips(folder)
    return folder


@needs_ffmpeg
def test_probe_known_clips(clips):
    good = conform.probe(clips / "good.mp4")
    assert (good["video"]["width"], good["video"]["height"], good["container"]) == (1080, 1920, "mp4")
    assert good["duration_s"] == pytest.approx(6.0, abs=0.001)
    assert good["audio"]["channels"] == 2 and not good["video"]["variable_rate"]
    bad = conform.probe(clips / "bad.mp4")
    assert bad["video"]["variable_rate"] and bad["audio"]["channels"] == 1
    assert bad["layout"]["edit_lists"] >= 1 and not bad["layout"]["faststart"]


@needs_ffmpeg
def test_preflight_zones_and_element_shape(clips, tmp_path):
    shutil.copyfile(clips / "good.mp4", tmp_path / "a.mp4")
    item = {"file": "a.mp4", "placements": ["tiktok-infeed"],
            "elements": {"size": [1080, 1920], "elements": [{"name": "cta", "box": [100, 1500, 300, 90]}]}}
    manifest = tmp_path / "m.json"
    manifest.write_text(json.dumps({"deliverables": [item]}), encoding="utf-8")
    assert preflight.main([str(manifest)]) == 0  # no zone recorded: a warning
    assert preflight.main([str(manifest), "--zones", str(ROOT / "templates" / "zones-override.json")]) == 1
    item["elements"]["size"] = [1080, 1350]
    item["placements"] = ["youtube-shorts"]
    manifest.write_text(json.dumps({"deliverables": [item]}), encoding="utf-8")
    assert preflight.main([str(manifest)]) == 2


@needs_ffmpeg
def test_cli_exit_codes(clips):
    script = str(ROOT / "scripts" / "conform.py")
    run = lambda *a: subprocess.run([sys.executable, script, *a], capture_output=True).returncode  # noqa: E731
    assert run(str(clips / "good.mp4"), "-p", "youtube-bumper") == 0
    assert run(str(clips / "bad.mp4"), "-p", "youtube-bumper") == 1
    assert run(str(clips / "missing.mp4"), "-p", "youtube-bumper") == 2


@needs_ffmpeg
def test_mov_brand_and_rotation(clips, tmp_path):
    mov = tmp_path / "a.mov"
    subprocess.run([FFMPEG, "-v", "error", "-display_rotation", "90", "-i", str(clips / "good.mp4"),
                    "-c", "copy", str(mov)], check=True)
    info = conform.probe(mov)
    assert info["container"] == "mov" and (info["video"]["width"], info["video"]["height"]) == (1920, 1080)


@needs_ffmpeg
def test_analysis_finds_silence_and_frozen_picture(tmp_path):
    path = tmp_path / "still.mp4"
    subprocess.run([FFMPEG, "-v", "error", "-f", "lavfi", "-i", "color=c=navy:s=320x568:r=30:d=4",
                    "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", "4", "-c:v", "libx264",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", str(path)], check=True)
    measured = conform.analyse(path, conform.probe(path))
    assert measured["silent_fraction"] > 0.99 and measured["static_fraction"] > 0.9
