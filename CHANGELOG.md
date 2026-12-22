# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [1.0.0] - 2026-12-22

### Added

- Skill manual covering placement selection, sound-off design, ad structures, delivery export, creative testing and pre-flight.
- Dated placement specification database: 18 video placements on Meta, TikTok, YouTube, LinkedIn, Snapchat, Pinterest and X, with source URLs and required and recommended rules kept apart.
- `conform.py`: ffprobe and MP4 box checks against placements, with optional loudness, silence and frozen-picture analysis.
- `safezone.py`: overlays, proof frames, combined safe rectangle and element box checks.
- `variants.py`: one-factor and full factorial creative matrices with parseable asset names and copy length checks.
- `abtest.py`: sample size, duration and cost planning, and a corrected two-proportion readout.
- `preflight.py`: delivery-level report with captions, copy, safe zones and manual sign-offs.
- Basic, intermediate and advanced examples with a fictional advertiser, templates and tests.
