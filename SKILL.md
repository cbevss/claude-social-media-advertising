---
name: social-media-advertising
description: "Paid social video ads: placement specs and safe zones for Meta, TikTok, YouTube, LinkedIn, Snapchat, Pinterest, X; ffprobe conformity checks, sound-off design, creative test matrices, naming, pre-flight. Use when delivering or testing video ads, or for rejected uploads, covered captions or CTAs, or messy variants. Not for organic retention (social-media-retention), reframing (multi-aspect-ratio-production) or encoding depth (ffmpeg-production)."
license: MIT
compatibility: "Scripts need Python 3.10+. Conformity checks and frame grabs need FFmpeg and ffprobe (tested with 9.1). Drawing overlays and the examples need Pillow 10.1+. YAML briefs need PyYAML."
metadata:
  author: cbevss
  version: "1.0.0"
  collection: cinematic-production-skills
  category: creative-technical
---

# Social Media Advertising

Produce paid social video that is accepted by the platform, survives its interface, reads with the sound off and can be tested so that the result means something. Core principle: a specification is a dated claim with a source. Separate what the platform **requires**, what it **recommends** and what is **house practice**, and never present one as another.

## Settle first

Inspect the project for existing masters, aspect ratios, brand files and naming. Then ask only what changes the work:

1. Which platforms and placements, and which objective (reach, clicks, conversions)?
2. What is the one action, and where does it lead?
3. What exists (footage, product renders, voice, captions) and what durations are wanted?
4. Is there a media budget and baseline rate? Without them a creative test cannot be sized.

State the specification date (`checked` in `templates/placements.json`). If it is more than 90 days old, re-open the source URLs before relying on a limit (procedure in `references/workflows.md`).

## Choose the approach

| Need | Use | Avoid |
|---|---|---|
| Limits for a placement | `scripts/specdb.py show ID` | Quoting specs from memory or a blog |
| One vertical master for several placements | Design inside the intersection of their zones (`safezone.py rect`) | One platform's zone applied to all |
| Placement with no published zone (TikTok, feed video) | Platform's preview or downloadable file, then `--zones` (`safezone.py` and `preflight.py`) | Inventing margins and calling them the platform's |
| Different shape (9:16 to 4:5) | Re-lay out the graphics per ratio | Centre-cropping text |
| Learning which hook or CTA works | One factor at a time against a control, in the platform's split test | Several ads in one ad set read as an A/B test |
| Finding the best combination, large budget | Full factorial | Full factorial on a small budget |

## Workflow

1. **Fix placements.** List placement ids. Exit: `specdb.py show` read for each.
2. **Script for silence.** Offer, brand and action must be readable as picture and text; sound adds, never carries. Exit: the script makes sense with every spoken word deleted except those also on screen.
3. **Structure and budget seconds.** Pick from the table below. Exit: brand or product visible in the first 2 s; CTA on screen for at least 2 s.
4. **Lay out inside the safe zone.** `safezone.py rect` for the combined rectangle; record each text, logo and CTA box in an elements file. Exit: `safezone.py check` returns 0.
5. **Plan the test before rendering.** Write the hypothesis, factors and baseline in a brief; run `variants.py build`. Size each platform's test on its own traffic; results do not pool across platforms. Exit: every name parses; days and media cost are acceptable.
6. **Export** (command below). Exit: `conform.py` reports no FAIL; every WARN is fixed or justified.
7. **Pre-flight.** `preflight.py manifest.json --analyse`. Exit: verdict READY, or REVIEW with each warning accepted by name. Manual checks are confirmed by a person; do not set them to true yourself.
8. **Run and read.** Do not edit a running test. Read with `abtest.py read --planned N`.

## Structures

| Structure | 6 s | 15 s | 30 s | Use when |
|---|---|---|---|---|
| Product first | product 0-2, benefit 2-4, brand and CTA 4-6 | 0-3, 3-11, 11-15 | 0-5, 5-24, 24-30 | Known category, retargeting |
| Problem, solution, proof | too short | problem 0-3, solution 3-9, proof 9-12, CTA 12-15 | 0-5, 5-15, 15-25, 25-30 | New behaviour or product |
| Result first | result 0-2, product 2-4, CTA 4-6 | result 0-2, how 2-11, CTA 11-15 | 0-3, 3-23, 23-30 | Visible before and after |
| Demonstration | one action, one line, CTA | hook 0-2, three steps 2-12, CTA 12-15 | 0-3, 3-25, 25-30 | Software, gadgets |

The second ranges are production defaults, not platform rules. Google's own guidance for YouTube is Attention, Branding, Connection, Direction: get to the point quickly, brand early and often, keep one message, state the action.

## Rules and reasons

1. **Say what level each limit is.** A failed requirement blocks upload; a missed recommendation costs quality. The checker's FAIL and WARN mirror this.
2. **Check the length against both official figures for TikTok.** The format page says up to 10 minutes, the ad policy says 5 to 60 s. Deliver 5 to 60.
3. **Put nothing essential outside the zone, including legal text and burned captions.** Interfaces cover it, and platforms state no guarantee for every device.
4. **Audio is still required.** TikTok's policy requires clear audio; design for muted viewing and ship sound anyway.
5. **Tag BT.709, constant frame rate, square pixels, progressive, stereo AAC 48 kHz.** Meta lists most of these; the rest avoid platform-side guesswork.
6. **No edit lists for Meta** (`-movflags +faststart+negative_cts_offsets -use_editlist 0`). `-use_editlist 0` alone delays the video by the B-frame offset.
7. **End audio before the picture on hard limits.** AAC priming and `loudnorm` can push a 6 s bumper to 6.02 s.
8. **Codes, not adjectives, in file names.** `campaign_market_cell_placement_ratio_duration_version`, so results join back to factors.
9. **Change one thing per arm and run whole weeks.** Meta's A/B testing page advises 14 to 30 days (`--min-days 14`); TikTok advises at least 7 and allows 60.
10. **No performance promises.** Report measured results with their interval; cite any benchmark with its source and date.

## Delivery export

```bash
ffmpeg -i master.mov -vf "scale=1080:1920:force_original_aspect_ratio=decrease:out_color_matrix=bt709:out_range=tv,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30,format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv" -c:v libx264 -preset slow -crf 18 -af "aresample=48000" -c:a aac -b:a 192k -ac 2 -movflags +faststart+negative_cts_offsets -use_editlist 0 ad.mp4
```

LinkedIn asks for less than 30 fps: use `fps=30000/1001` or 25 there. Padding suits a master that is already the right shape. To change shape, re-lay out or reframe (`multi-aspect-ratio-production`); do not ship bars. For flat graphics on TikTok, where `-crf` can fall below its 516 kbps minimum, replace `-crf 18` with `-b:v 2M -minrate 2M -maxrate 2M -bufsize 4M -x264-params nal-hrd=cbr`. For a bumper add `atrim=end=5.95` to `-af` and `-t 6`. FFmpeg 9.1 did not tag primaries from `-color_primaries` on a filtered source; `setparams` did.

## Failure, cause, fix

| Failure | Cause | Fix |
|---|---|---|
| CTA or caption hidden | Title-safe margins used instead of the placement zone | `safezone.py overlay --video`, move inside |
| Upload rejected for length | Container longer than picture | `atrim`, then re-check |
| Upload processing oddities on Meta | Edit lists, variable frame rate | Export command above |
| Loudness target missed or 96 kHz audio | `loudnorm` upsamples to 192 kHz | Follow it with `aresample=48000` |
| Variants cannot be compared | Two things changed, or uneven delivery within one ad set | `--design one-factor`, platform split test |
| "Winner" disappears on rerun | Stopped early, many arms, no correction | `abtest.py plan` first, `read --planned` |

## Acceptance criteria

- `conform.py` with `--analyse`: no FAIL for every file and placement; WARNs listed with reasons.
- Every text, logo and CTA box inside the safe zone, or the placement marked as having none and previewed in the ad manager.
- Muted viewing on a phone conveys product, offer and action.
- Brand visible by 2 s; CTA held 2 s or more.
- Every file name parses with `variants.py parse`.
- Test plan states hypothesis, metric, sample per arm, days and stopping rule before launch.
- Manual sign-offs (claims, rights, policy, destination, preview) confirmed by a person.

## Scripts

All take `--help`. Exit 0 pass, 1 problem found, 2 usage or tool error.

```bash
python "${CLAUDE_SKILL_DIR}/scripts/specdb.py" list
python "${CLAUDE_SKILL_DIR}/scripts/specdb.py" show meta-instagram-reels
python "${CLAUDE_SKILL_DIR}/scripts/conform.py" ad.mp4 -p meta-instagram-reels -p tiktok-infeed --analyse
python "${CLAUDE_SKILL_DIR}/scripts/safezone.py" rect -p meta-instagram-reels -p youtube-shorts --size 1080x1920
python "${CLAUDE_SKILL_DIR}/scripts/safezone.py" overlay -p youtube-shorts --video ad.mp4 --time 3 -o proof.jpg
python "${CLAUDE_SKILL_DIR}/scripts/safezone.py" check elements.json -p meta-instagram-reels
python "${CLAUDE_SKILL_DIR}/scripts/variants.py" build brief.json --out matrix.csv
python "${CLAUDE_SKILL_DIR}/scripts/abtest.py" plan --baseline 0.01 --lift 0.2 --arms 4 --daily 40000 --cpm 8 --min-days 14
python "${CLAUDE_SKILL_DIR}/scripts/preflight.py" manifest.json --analyse --out preflight.md
```

`conform.py` checks files; `safezone.py` geometry and proofs; `variants.py` the matrix, names and copy limits; `abtest.py` sample size and readout; `preflight.py` runs a whole delivery.

## Read when

| File | Open it when |
|---|---|
| `references/fundamentals.md` | You need zone pixel values, limit semantics, metric definitions or the test maths |
| `references/workflows.md` | Running a delivery or test end to end, or re-verifying specifications |
| `references/advanced-techniques.md` | Planning creative: modular production, hooks by platform, testing strategy |
| `references/quality-control.md` | Before sign-off |
| `references/troubleshooting.md` | A check fails or an upload is rejected |
| `references/compatibility.md` | Unsure what was tested or how far a spec can be trusted |
| `references/sources.md` | Citing or re-checking a claim |
| `templates/brief.json`, `templates/delivery-manifest.json`, `templates/elements.json` | Writing the three input files |
| `templates/zones-override.json` | Adding zones you measured (TikTok) |
| `templates/placements.json` | Editing the specification database |
| `examples/basic/README.md` | Trying the checker |
| `examples/intermediate/README.md` | Fitting one vertical master to three placements |
| `examples/advanced/README.md` | Building a whole test campaign |

## Related skills

If a neighbour is not installed, state the boundary and carry on with the basics.

- `social-media-retention`: pacing and retention curves of organic video.
- `visual-hook-engineering`: designing and measuring the first seconds.
- `multi-aspect-ratio-production`: reframing and per-ratio layouts.
- `ffmpeg-production`: codecs, rate control, batch encoding.
- `commercial-copywriting`: hooks, supers, CTAs and claim substantiation.
