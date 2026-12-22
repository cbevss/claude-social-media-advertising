<p align="center">
  <img src="assets/banner.svg" alt="Social Media Advertising: Paid social video that meets the spec and earns the click" width="100%">
</p>

# Social Media Advertising

> Claude can deliver paid social video that fits each placement's published limits and interface, and set up creative tests whose results can be trusted.

[![Validate](https://github.com/cbevss/claude-social-media-advertising/actions/workflows/validate.yml/badge.svg)](https://github.com/cbevss/claude-social-media-advertising/actions/workflows/validate.yml)
[![Release](https://img.shields.io/github/v/release/cbevss/claude-social-media-advertising?sort=semver)](https://github.com/cbevss/claude-social-media-advertising/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-compatible-informational)](https://agentskills.io)
[![Claude Code](https://img.shields.io/badge/Claude%20Code-skill-8A63D2)](https://code.claude.com/docs/en/skills)

The skill holds a placement database in which every value carries a source URL and the date it was checked, a checker that compares real files with it, safe zone geometry, a variant and naming generator, and test sizing.

**Re-verify before you spend.** Platforms change specifications without notice. The values here were read on 2026-12-22 from the pages listed in [references/sources.md](references/sources.md); no file was uploaded to any platform.

![Two proof frames of a fictional advert: on the left the logo and call to action fall in areas the interface covers, on the right everything sits inside the combined safe rectangle](assets/previews/safe-zone-proof.jpg)

Produced by `examples/intermediate/run.py` and `examples/make_previews.py` with FFmpeg 9.1 and Pillow 13.0.0. The red areas are the union of the recorded zones for Instagram Reels, Facebook Reels and YouTube Shorts.

## What it does

- Checks video files against 18 placements: container, codecs, size, duration, shape, frame rate, pixel aspect, scan, edit lists, audio, and optionally loudness, silence and frozen picture.
- Separates published requirements (FAIL), published recommendations (WARN) and this skill's own production defaults (marked house).
- Draws safe zone overlays, finds the largest rectangle that is clear on several placements, and checks logo, text and button boxes.
- Expands a brief into one-factor or full factorial variants with names that parse back to their factors, and checks copy lengths.
- Sizes a creative test (sample, days, media cost) and reads the result with a correction for several arms.
- Writes a pre-flight report with the manual sign-offs a machine cannot make.

## Use cases

- A master is ready and the media buyer needs it for Reels, Shorts, TikTok and LinkedIn.
- A platform rejected an upload, or the caption sits on top of the call to action.
- A team wants to test three openings and needs names, files and a sample size.
- An agency delivery needs a written check before it is sent.

## Install

Requires [Claude Code](https://code.claude.com/docs/en/setup). The commands use the [`skills` CLI](https://github.com/vercel-labs/skills), which needs Node.js 22.20 or newer.

Every project on this machine:

```bash
npx skills add cbevss/claude-social-media-advertising --agent claude-code --global --yes
```

One project (run in the project root):

```bash
npx skills add cbevss/claude-social-media-advertising --agent claude-code --yes
```

Without Node.js, clone the repository into your skills folder under the skill's name:

```bash
git clone https://github.com/cbevss/claude-social-media-advertising.git ~/.claude/skills/social-media-advertising
```

On Windows PowerShell use `git clone https://github.com/cbevss/claude-social-media-advertising.git "$HOME\.claude\skills\social-media-advertising"`. For a single project, clone into `.claude/skills/social-media-advertising` inside it.

Start a new Claude Code session, or run `/reload-skills`, then type `/social-media-advertising`.

To update: `npx skills update social-media-advertising --global`. To remove: `npx skills remove social-media-advertising --global --agent claude-code`.

To install the whole collection, see [Cinematic Production Director](https://github.com/cbevss/claude-cinematic-production-director).

## Use

It loads when a request concerns paid social video delivery or testing, or call it with `/social-media-advertising`.

```text
Check exports/spring_9x16.mp4 for Instagram Reels, TikTok and YouTube Shorts and fix what fails.
Where can I put the caption so it is clear on Reels and Shorts at the same time?
Our bumper was rejected as too long but the timeline is exactly 6 seconds.
Plan a test of three hooks: click rate is 0.9 % and we get 30,000 impressions a day.
Turn this brief into named variants for Meta feed, Reels and a YouTube bumper.
Pre-flight the delivery folder and give me the report for the client.
The LinkedIn version has to be under 500 MB with captions; what do I export?
```

## Example output

`examples/advanced/run.py` builds four creative cells for a fictional refill bottle in two shapes and pre-flights twelve files.

![Contact sheet of eight rendered variants: three hooks and two calls to action in 9:16 and 4:5](assets/previews/variant-sheet.jpg)

Frames from the renders (FFmpeg 9.1, Pillow 13.0.0). The test plan it printed:

```text
test plan: 4 arms, 56,946 units per arm (227,784 total) to detect +20% on 1.00% at alpha 0.05 (0.0167 per comparison), power 80%; run 14 days; media at that CPM 1,822
```

The inputs (1 % baseline, 40,000 impressions a day, a CPM of 8 in any currency) are illustrative.

![Recorded safe zones for five placements drawn on plain frames](assets/previews/safe-zones.png)

Recorded zones, drawn by `examples/make_previews.py`.

Checking a deliberately faulty clip (`examples/basic`):

```text
FAIL bad.mp4 -> youtube-bumper
     FAIL duration: 8.000 s is over 6 s
     WARN aspect_ratio: 640x480 is not 16:9 or 9:16 or 1:1
     WARN faststart: moov atom follows the media data; remux with -movflags +faststart (house)
     INFO colour: colour primaries are not tagged; tag BT.709 (house)
```

## Compatibility

| Item | Status |
|---|---|
| Python 3.13, FFmpeg 9.1, Pillow 13.0.0 on Windows 11 | Tested |
| Linux, macOS | Conceptual |
| Earlier Python 3.10+, FFmpeg 6 and 7, Pillow 10.1+ | Documented, not tested |
| Platform specification values | Documented, not tested (no uploads made) |

Details in [references/compatibility.md](references/compatibility.md).

## Requirements

To use the guidance: Claude Code.

To run the scripts: Python 3.10 or newer; FFmpeg and ffprobe for checking files and grabbing frames; Pillow 10.1 or newer for overlays and examples; PyYAML only for YAML briefs.

## Repository structure

```text
SKILL.md                      the working manual Claude loads
references/                   fundamentals, workflows, advanced techniques, QC, troubleshooting, compatibility, sources
scripts/specdb.py             database queries, safe zone geometry
scripts/conform.py            file conformity checker
scripts/safezone.py           overlays, safe rectangle, element checks
scripts/variants.py           variant matrix and naming
scripts/abtest.py             test sizing and readout
scripts/preflight.py          delivery report
scripts/validate.py           repository structure check
templates/placements.json     the dated specification database
templates/                    brief, delivery manifest, elements and zone override files
examples/                     basic, intermediate, advanced, shared renderer, preview builder
tests/                        pytest suite
assets/previews/              output of the examples
```

## Testing and validation

```bash
python scripts/validate.py
python -m pytest tests -q
```

The tests cover database integrity, safe zone arithmetic (the rectangle search against brute force), the checker's rules on synthetic facts, the MP4 box parser, name round trips, the sample size formula against a textbook value and a seeded simulation, caption checks, and, with FFmpeg present, probing and analysing clips generated on the spot. CI runs both commands on Ubuntu without FFmpeg, so the five FFmpeg tests skip there.

Local run on 2026-12-22 (Windows 11, Python 3.13, FFmpeg 9.1): 45 passed, 0 failed, 0 skipped. Not tested: uploads to any ad platform, ad manager previews, Linux and macOS.

## Troubleshooting

- **ffprobe not found:** add FFmpeg to PATH or set `FFMPEG` and `FFPROBE`.
- **Edit list warning:** export with `-movflags +faststart+negative_cts_offsets -use_editlist 0`.
- **Bumper is 6.02 s:** the audio is longer than the picture; add `atrim=end=5.95`.
- **No safe zone for TikTok:** measure the file TikTok provides and pass it with `--zones` to `safezone.py` and `preflight.py`.

More in [references/troubleshooting.md](references/troubleshooting.md).

## FAQ

**Are the numbers current?** They were on 2026-12-22. `specdb.py age` tells you how long ago that was.

**Why no TikTok margins?** The page read publishes downloadable files that vary with caption length and format, not numbers.

**Why does a 1080x1920 file get an INFO on Meta?** Meta's ads guide lists 1440x2560 for Reels and Stories. 1080x1920 is not rejected by any published minimum.

**Can it upload or manage campaigns?** No. It prepares and checks files and reads counts you give it.

**Does it predict performance?** No.

## Known limitations

- Video placements only; no carousel, image, TopView, connected TV or in-stream LinkedIn entries.
- X is covered by API limits only, because its help pages refuse automated readers.
- Some Meta and TikTok values were read through a fetch tool, not from raw page text.
- Frozen-picture detection cannot tell an intentional hold from a still image.
- Element boxes are supplied by you (or by your renderer); the skill does not detect text in footage.
- The test readout handles rate metrics only, not cost per result or revenue.

## Related skills

- [social-media-retention](https://github.com/cbevss/claude-social-media-retention): pacing and retention curves of organic video.
- [visual-hook-engineering](https://github.com/cbevss/claude-visual-hook-engineering): the first seconds in depth.
- [multi-aspect-ratio-production](https://github.com/cbevss/claude-multi-aspect-ratio-production): reframing and responsive layouts.
- [ffmpeg-production](https://github.com/cbevss/claude-ffmpeg-production): encoding in depth.
- [commercial-copywriting](https://github.com/cbevss/claude-commercial-copywriting): hooks, supers, calls to action and claims.

Collection hub: [Cinematic Production Director](https://github.com/cbevss/claude-cinematic-production-director).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Specification changes need the official URL and the date you read it.

If this skill saves you time, a star helps other people find it.

## License

[MIT](LICENSE). No third-party media is bundled; example picture and sound are generated by the code, using the default font shipped inside Pillow at render time.
