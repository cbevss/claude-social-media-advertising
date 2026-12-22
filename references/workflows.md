# Workflows

- [A. Delivering an existing video](#a-delivering-an-existing-video)
- [B. Producing a new advert](#b-producing-a-new-advert)
- [C. Running a creative test](#c-running-a-creative-test)
- [D. Re-verifying the specification database](#d-re-verifying-the-specification-database)

## A. Delivering an existing video

1. Identify every placement the buyer will tick, including automatic placements. An automatic placement is still a placement you are delivering to.
2. `python scripts/conform.py master.mp4 -p ID -p ID --analyse --json report.json`.
3. Sort findings. FAIL: fix now. WARN: decide with a written reason. INFO: ignore unless the client cares (for example 1080 wide where Meta lists 1440).
4. Fix the container without re-encoding when only `faststart` or edit lists are wrong: `ffmpeg -i in.mp4 -c copy -movflags +faststart+negative_cts_offsets -use_editlist 0 out.mp4`. Then check again, including A/V sync by ear: removing an edit list changes how start times are expressed.
5. Re-encode when codec, rate, colour, channels or frame timing are wrong, with the command in SKILL.md.
6. Look at the safe zone: `python scripts/safezone.py overlay -p ID --video master.mp4 --time T -o proof.jpg` at every moment text appears.

Decision: the shape is wrong. If graphics are burned in, go back to the edit and re-lay them out. Only picture without text may be cropped, and reframing with subject tracking belongs to `multi-aspect-ratio-production`.

## B. Producing a new advert

| Step | Do | Exit check |
|---|---|---|
| 1 Brief | Audience, one action, one claim, evidence for it, placements, durations | Each line filled; no second message |
| 2 Script | Two columns: what is seen and read, what is heard | Seen column sells on its own |
| 3 Boards | Draw inside the combined safe rectangle | No essential element outside |
| 4 Animatic | Time supers; about 3 words per second is a ceiling, shorter is safer (`commercial-copywriting`) | Every super readable twice at speed |
| 5 Master | Keep hook, body and end card as separate sequences | A new hook renders without touching the body |
| 6 Versions | 9:16 first, then re-lay out 4:5, 1:1, 16:9 | Each shape checked, not cropped |
| 7 Captions | Burned in for feed; SRT as well where accepted (LinkedIn) | Cues end before the video does |
| 8 Pre-flight | `preflight.py`, with `--zones` if you measured any | READY, or REVIEW with reasons |

Text sizing that survives a phone, as house practice on a 1080-wide frame: headline 70 px or more, supporting text 45 px or more, legal 32 px or more. Check on a real device; a desktop preview flatters small type.

Elements files: boxes are `[x, y, width, height]` in pixels of the stated `size`, covering the whole motion path of an element, not one frame.

## C. Running a creative test

1. Write the hypothesis as a sentence that can be wrong.
2. Choose one primary metric and fix its formula.
3. `abtest.py plan` with your own baseline from the account. If there is none, run the control alone first; do not borrow a benchmark.
   A brief that exports to several platforms still needs one plan per platform: `daily_units` is the traffic of the platform being tested.
4. If `days` or cost is unacceptable: fewer arms, a larger lift worth acting on, or a metric with a higher base rate (hook rate instead of purchases), stated as a proxy.
5. `variants.py build brief.json --out matrix.csv --json matrix.json`; use the names as the ad names.
6. Set up the platform's split or A/B test so that each person sees one arm, budgets are equal and only the factor differs. Meta's A/B testing page advises at least two weeks and up to 30 days (its help centre has also given 7 days as a minimum); TikTok advises at least 7, allows 60, and recommends power of at least 80 %.
7. Do not edit ads, audience or bids while it runs. Editing resets delivery and mixes two tests.
8. Read once, at the planned end: `abtest.py read --control X N --variant name X N --planned n`.
9. Record the result, including "no detectable difference". That is a finding: the change matters less than the lift you sized for.
10. Re-test a winner that will carry large spend.

A one-factor design cannot see interactions (a question hook that only works with a particular CTA). Test the winners of each factor together before scaling.

## D. Re-verifying the specification database

When `specdb.py age` exits 1, or before any large buy:

1. `specdb.py show ID` for each placement in the campaign; open each source URL.
2. Compare every value. Watch for silent changes in recommended shapes, durations and safe zones.
3. Edit `templates/placements.json`: change the value, the source `checked` date and, at top level, `checked`. A source you did not open keeps its old date.
4. Where two official pages disagree, keep both facts: the permissive figure as `required`, the strict one as `recommended`, and a note.
5. Never fill a gap from a third-party blog. Leave the field out and preview in the ad manager, or use a `--zones` file labelled with who measured it and when.
6. Run `python -m pytest tests -q`.

Some help pages refuse automated readers or load text with scripts. Open them in a normal browser; do not work round a block.
