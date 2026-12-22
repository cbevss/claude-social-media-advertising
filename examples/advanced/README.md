# Advanced: brief to pre-flighted test campaign

From `templates/brief.json`: three hooks and two calls to action in a one-factor design (four creative cells), exported for Instagram Reels (9:16), YouTube bumper (9:16) and Facebook Feed (4:5). It renders the eight distinct films, writes captions and names, pre-flights all twelve files, sizes the test and shows how a finished test is read.

```bash
python run.py --out out
```

Expected: `12 files, 8 distinct renders, pre-flight REVIEW`; a plan of 56,946 impressions per arm over 14 days (Meta's advised minimum); and three readouts. The result counts fed to the readout are invented to demonstrate the calls ("better than control", "no detectable difference"); they are not measurements.

The REVIEW warnings are expected: no safe zone is recorded for 4:5 Facebook Feed, so those four files need a look in the ad preview.

Takes under a minute on a desktop CPU. Status: Tested with FFmpeg 9.1, Pillow 13.0.0, Python 3.13 on Windows 11.
