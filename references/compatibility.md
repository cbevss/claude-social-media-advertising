# Compatibility

## Tools

| Item | Status | Notes |
|---|---|---|
| Python 3.13.14 or later 3.13 on Windows 11 | Tested | All scripts, tests and examples |
| Python 3.10 to 3.12 | Documented, not tested | Only standard library features of those versions are used |
| Linux and macOS | Conceptual | Paths and subprocess calls are portable; not run |
| FFmpeg and ffprobe 9.1 (Windows build) | Tested | Probe, freezedetect, ebur128, silencedetect, export commands |
| FFmpeg 6 and 7 | Documented, not tested | The options used exist; `-display_rotation` in one test needs 6.0 or later |
| Pillow 13.0.0 | Tested | Overlays and example rendering |
| Pillow 10.1 to 12 | Documented, not tested | `load_default(size=...)` needs 10.1; older versions fall back to a small bitmap font |
| PyYAML 6.0.5 | Tested | YAML briefs |

## Platform specifications

Nothing here was tested against an ad manager: no file was uploaded to any platform. Status for every value is **Documented, not tested**.

| Source group | How it was read on 2026-12-22 | Confidence note |
|---|---|---|
| Facebook Feed ads guide, Google Ads and YouTube help, LinkedIn, Snapchat, Pinterest | Page text | Direct |
| X Ads API creatives | Markdown source of the page | API limits, not ad recommendations |
| Meta Reels, Stories and Instagram Feed pages; TikTok pages | A fetch tool that extracts answers from the page | Values were quoted by that tool; confirm on the page before relying on an unusual one |
| Snapchat safe zones | Percentages printed in the diagram on the page | Applied to 1080x1920 |
| Google safe zone PDF | Figures read from the diagrams in the PDF | The diagrams are not drawn exactly to scale; the printed figures are used. The PDF carries a "Confidential and Proprietary" header although Google serves it publicly |

## Known gaps

| Gap | Handling |
|---|---|
| TikTok safe zone numbers are not published on the page read | No zone; `--zones` |
| X help centre refused automated access | Only API limits recorded |
| No safe zone for Meta or LinkedIn feed video | Reported as not checkable |
| Meta "About text overlays and the safe zone" article returned only its title | Ads guide wording used |
| Meta gives two minimum lengths for A/B tests: two weeks on its A/B testing page, 7 days in a help article that returned only its title | 14 to 30 days used for Meta; the 7 day figure comes from a search excerpt |
| Snapchat pages disagree on safe margins | The dedicated safe zone page, the strictest, is used |
| TikTok spec page (10 min) and ad policy (60 s) disagree | 600 s FAIL, 60 s WARN |
| Carousel, image, collection catalogue, TopView, Spark, LinkedIn in-stream and CTV | Not in the database |
