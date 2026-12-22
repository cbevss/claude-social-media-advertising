# Intermediate: one vertical master for three placements

A 6 s fictional advert (Tidewell refill bottle) for Instagram Reels, Facebook Reels and YouTube Shorts. The first layout places logo and call to action as a centred poster design would; the second fits the combined safe zone.

```bash
python run.py --out out
```

Expected output:

```text
naive: BLOCKED
safe: REVIEW
combined safe rectangle: 823x960 at 65,288
```

`out/` holds both renders, proof frames with the overlay, element files measured from what was drawn, and a pre-flight report for each. The corrected version is REVIEW, not READY, because the manual sign-offs are deliberately left unconfirmed. Exit status is 0 when both verdicts are as above.

Needs FFmpeg and Pillow. Status: Tested with FFmpeg 9.1, Pillow 13.0.0, Python 3.13 on Windows 11.
