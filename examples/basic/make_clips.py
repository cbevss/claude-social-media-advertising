#!/usr/bin/env python3
"""Make two test clips with known properties for the conformity checker.

    python make_clips.py out

good.mp4: 1080x1920, 30 fps, H.264 BT.709, stereo AAC, 6 s, no edit lists.
bad.mp4: 640x480, variable frame rate, mono, edit lists, moov at the end, 8 s.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import conform  # noqa: E402


def make(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    ffmpeg = [conform.tool("ffmpeg"), "-v", "error", "-y", "-f", "lavfi"]
    x264 = ["-c:v", "libx264", "-preset", "veryfast", "-threads", "4", "-pix_fmt", "yuv420p"]
    subprocess.run(ffmpeg + [
        "-i", "testsrc2=s=1080x1920:r=30:d=6", "-f", "lavfi", "-i", "anoisesrc=color=pink:a=0.15:r=48000:d=5.95",
        "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,"
               "setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv", *x264,
        "-c:a", "aac", "-b:a", "192k", "-ac", "2",
        "-movflags", "+faststart+negative_cts_offsets", "-use_editlist", "0", str(out / "good.mp4")], check=True)
    # Dropping some frames and keeping timestamps produces a variable frame rate.
    subprocess.run(ffmpeg + [
        "-i", "testsrc2=s=640x480:r=30:d=8", "-f", "lavfi", "-i", "sine=f=440:r=48000:d=8",
        "-vf", "select='not(eq(mod(n,7),3))'", "-fps_mode", "vfr", *x264,
        "-c:a", "aac", "-b:a", "64k", "-ac", "1", str(out / "bad.mp4")], check=True)


if __name__ == "__main__":
    make(Path(sys.argv[1] if len(sys.argv) > 1 else "out"))
    print("wrote good.mp4 and bad.mp4")
