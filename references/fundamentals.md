# Fundamentals

Specification values below were read on 2026-12-22; `sources.md` lists the pages. Re-verify before a campaign.

## A placement is three things

1. **A canvas**: shape and pixel size.
2. **Limits**: container, codecs, size, duration, rate, copy length.
3. **An interface** drawn over the video: handle, caption, buttons, call to action, skip control.

A file can satisfy 1 and 2 and still fail because of 3. Upload validation does not look at what your pixels say.

## Three levels of rule

| Level | Meaning | Checker | Example |
|---|---|---|---|
| Required | A published limit | FAIL | LinkedIn: MP4, 3 s to 30 min, 75 KB to 500 MB |
| Recommended | A published recommendation | WARN | Meta: 9:16, H.264, fixed frame rate, AAC 128 kbps or more |
| House | Production practice chosen by this skill | WARN or INFO, tagged `(house)` | `moov` before media data, yuv420p, true peak at most -1 dBTP |

Meta's ads guide itself splits "Design recommendations" from "Technical requirements"; the database follows that split. Units are decimal (1 GB = 1,000,000,000 bytes), the stricter reading where a page does not say.

## Canvas and duration summary

| Placement | Shape, listed pixels | Duration | Max size |
|---|---|---|---|
| Instagram Reels | 9:16, 1440x2560 | 0 s to 15 min | 4 GB |
| Facebook Reels | 9:16, 1440x2560 | no maximum on the ads guide page | 4 GB |
| Instagram Stories | 9:16, 1440x2560 | 1 s to 60 min | 4 GB |
| Facebook Stories | 9:16, 1440x2560 | 1 s to 3 min | 4 GB |
| Instagram Feed | 9:16, 1080x1920 | 1 s to 60 min | 4 GB |
| Facebook Feed | 4:5, 1440x1800 | 1 s to 241 min | 4 GB |
| TikTok In-Feed | 9:16, 16:9 or 1:1; 540x960 or more | up to 10 min; policy says 5 to 60 s | 500 MB |
| YouTube skippable | 16:9 1920x1080 (also 9:16, 1:1) | no maximum, under 3 min advised | 256 GB |
| YouTube non-skippable | same | 15 to 60 s by campaign subtype | 256 GB |
| YouTube bumper | same | 5 to 6 s | 256 GB |
| YouTube Shorts | 9:16, 1080x1920 | under 60 s advised | 256 GB |
| LinkedIn | 16:9, 1:1, 4:5, 9:16 | 3 s to 30 min | 500 MB |
| Snapchat | 9:16, 1080x1920 | up to 180 s; under 3 s is looped | 1 GB |
| Pinterest Idea ad | 9:16, 1080x1920 | up to 5 min | 2 GB in the app, 100 MB on the web |
| Pinterest standard | between 1:2 and 1.91:1 | 4 s to 15 min, 6 to 15 s advised | 2 GB |
| X video card | 16:9 or 1:1 | 20 min (non-Premium API default) | 512 MB |

## Safe zones on 1080x1920

Margins to keep clear, in pixels.

| Placement | Top | Bottom | Left | Right | Safe rectangle | Basis |
|---|---|---|---|---|---|---|
| Meta Reels and Stories | 269 | 672 | 65 | 65 | 950x979 | Published: 14 %, 35 %, 6 % |
| YouTube vertical | 288 | 672 | 48 | 192 | 840x960 | Published |
| Pinterest Idea ad | 270 | 440 | 65 | 195 | 820x1210 | Published |
| Pinterest standard video | 270 | 790 | 65 | 195 | 820x860 | Published for Pins in general |
| Snapchat, all formats | 192 | 672 | 65 | 65 | 853x1056 | Published: 10 %, 35 %, 6 %, and a bottom right corner 15 % wide and 45 % high |
| TikTok | not given as numbers | | | | | Download the file for your ad |
| Feed video, X, LinkedIn | none recorded | | | | | Preview in the ad manager |

Meta Reels plus YouTube Shorts together: x 65 to 888, y 288 to 1248, that is 823x960. That is about 38 % of the frame's area. It is also clear on Snapchat. Design the hierarchy for that box and let the picture, not the words, use the rest.

Snapchat's older format pages still print smaller margins (150 px top and 330 bottom, or 450 bottom for collection). Its dedicated safe zone page covers Stories, Spotlight and Commercials with one stricter specification, which the database uses.

YouTube also publishes a square zone (1080x1080: top 48, left 48, right 192, bottom 390, plus a 546x105 block at top right) and a stepped 1920x1080 zone (base margins 38, 152 right, 143 bottom, with cut-outs at both top corners and along the bottom). Both are in `templates/placements.json` as notches. For 1920x1080 the largest single rectangle is 1730x577 at x 38, y 166; text may step outside it where the polygon allows.

Scaling: a zone applies to any canvas of the same shape, margins scaled and rounded outwards. It does not transfer to another shape.

## Frames and seconds

- Frames = seconds x fps. A 6 s bumper is 180 frames at 30 fps, 144 at 24.
- 29.97 fps is 30000/1001: 180 frames last 6.006 s. Check the limit, not the frame count.
- The checker allows half a frame on duration limits.
- AAC encoders add priming samples (1024 at 48 kHz is 21 ms). Without an edit list they can show as extra container duration.

## Container traps

| Trap | Detect | Why it matters |
|---|---|---|
| Edit list (`elst` box) | `conform.py` reads the boxes; ffprobe does not report them | Meta: "should not contain edit lists or special boxes" |
| Variable frame rate | Packet timestamps with unequal steps | Meta lists fixed frame rate |
| Rotation metadata | Display matrix side data | Dimensions differ between stored and shown |
| Non-square pixels | `sample_aspect_ratio` not 1:1 | Displayed shape differs from pixel count |
| `moov` after `mdat` | Box order | Slower to start when streamed or inspected (house) |

## Sound

- Meta states that most video ads in mobile feed are viewed without sound (undated page; treat as direction, not a current statistic).
- TikTok's ad policy requires audio of acceptable quality.
- Snapchat publishes a level: -16 LUFS, two channels. Other pages read here publish none. -14 to -16 LUFS integrated with true peak at most -1 dBTP is a safe house choice; mastering belongs to `audio-mastering`.

## Measurement vocabulary

These ratios are common practitioner definitions, not uniform platform metrics. Write the formula next to the name in every report.

| Name | Usual definition |
|---|---|
| Hook rate | 3-second views / impressions |
| Hold rate | 15-second or completed views / 3-second views |
| Click-through rate | link clicks / impressions |
| Conversion rate | conversions / clicks |

Platforms count "views" differently: a YouTube Shorts TrueView view is 10 s or completion or an interaction, skippable in-stream bills at 30 s or completion. Never compare view rates across platforms.

## Test maths

Two equal arms, two-sided, rates p1 (control) and p2 (hoped for), mean p = (p1+p2)/2:

```text
n per arm = ( z(1-a/2) * sqrt(2p(1-p)) + z(power) * sqrt(p1(1-p1) + p2(1-p2)) )^2 / (p2-p1)^2
```

With k arms against one control, use a/(k-1) (Bonferroni). Readout uses the pooled two-proportion z statistic (NIST/SEMATECH 7.3.3).

Orders of magnitude at alpha 0.05, power 80 %, two arms:

| Baseline | Relative lift | Units per arm |
|---|---|---|
| 1 % | 20 % | about 42,700 |
| 1 % | 10 % | about 163,000 |
| 3 % | 20 % | about 13,900 |

Halving the lift roughly quadruples the sample. Impressions from the same person are not independent, so these are optimistic when frequency is high; a platform split test randomises people and reports its own confidence (TikTok states results at 90 %).
