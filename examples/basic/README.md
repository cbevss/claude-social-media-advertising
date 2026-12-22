# Basic: check two clips against two placements

Shows what the checker reports on a clip that is right and one that is wrong in known ways.

```bash
python make_clips.py out
python ../../scripts/conform.py out/good.mp4 out/bad.mp4 -p meta-instagram-reels -p youtube-bumper --analyse
```

Expected: `good.mp4` passes both placements with an INFO about Meta's listed 1440x2560. `bad.mp4` is WARN on Reels (640x480, variable frame rate, mono, 64 kbps audio, edit lists, `moov` last) and FAIL on the bumper (8 s). The command exits 1 because of that FAIL.

Status: Tested with FFmpeg 9.1, Python 3.13 on Windows 11.
