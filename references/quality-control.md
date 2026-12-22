# Quality control

## Technical (automated)

| Check | Threshold | Tool |
|---|---|---|
| Published limits | no FAIL | `conform.py` |
| Shape and pixels | listed shape; 1080 px or more on the short side | `conform.py` |
| Frame timing | constant; progressive; square pixels | `conform.py` |
| Colour | BT.709 tagged, yuv420p, SDR | `conform.py` |
| Audio | stereo AAC, 48 kHz, true peak at most -1 dBTP (house) | `conform.py --analyse` |
| Container | no edit lists, `moov` first | `conform.py` |
| Static picture | at most 50 % frozen for TikTok | `conform.py --analyse` |
| Duration | within limit, container included | `conform.py` |
| Safe zone | every element clear | `safezone.py check` |
| Captions | cues inside the duration, no overlap, plain text | `preflight.py` |
| Copy | within listed character counts | `variants.py`, `preflight.py` |

The freeze detector treats very slow or tiny motion as still (noise threshold 0.001, minimum 1 s). Read a static-picture warning alongside the video.

## Creative (person)

- Muted on a phone at arm's length: what is it, who is it from, what should I do.
- Frame one, as a still: would it be understood as a poster?
- At 2 s the product or brand has been seen.
- Every super can be read twice in the time it is shown.
- One claim, one action.
- The end card holds for 2 s or more (1.5 s on a bumper).
- Nothing important within a few pixels of a zone edge; devices vary.

## Legal and policy (person; the report lists them unchecked until confirmed)

- Claims have evidence, and comparisons name their basis.
- Music and footage are licensed for paid advertising, not only organic posting.
- People shown have given releases; synthetic or AI-altered people are disclosed where the platform requires it.
- Restricted categories (finance, health, alcohol, gambling, political) have the needed approvals.
- Landing page matches the advert and works on the target network.

## Test readiness

- Hypothesis, metric formula, arms, sample per arm, days and stopping rule are written down.
- Arms differ in one factor (or the design is declared factorial).
- Names parse; the matrix file is stored with the campaign.
