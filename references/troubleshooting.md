# Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `error: ffprobe not found` | FFmpeg not on PATH | Add it, or set `FFMPEG` and `FFPROBE` |
| `error: drawing needs Pillow` | Pillow missing | `python -m pip install pillow` |
| `edit_list` warning after export | MP4 muxer writes `elst` by default | `-movflags +faststart+negative_cts_offsets -use_editlist 0` |
| Video starts two frames late after removing edit lists | `-use_editlist 0` without negative composition offsets leaves the B-frame delay as a start offset | Add `negative_cts_offsets` |
| `colour primaries are not tagged` despite `-color_primaries bt709` | On FFmpeg 9.1 the output option did not reach a filtered source | End the filter chain with `setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709` |
| AAC output is 96 kHz | `loudnorm` works at 192 kHz | `aresample=48000` after it |
| Bumper reads 6.02 s | Audio longer than picture | `atrim=end=5.95` after all other audio filters |
| `frame_rate: variable frame rate` | Screen or phone recording | Add `fps=30` to the video filter |
| `video_bitrate` FAIL on TikTok | Flat graphics compress below 516 kbps at a constant quality setting | Constant rate: `-b:v 2M -minrate 2M -maxrate 2M -bufsize 4M -x264-params nal-hrd=cbr` in place of `-crf` |
| `audio_bitrate` warning at the requested bitrate | The average of simple or quiet audio falls below the encoder target | Raise `-b:a`, or accept: it is a recommendation |
| `aspect_ratio` warning on a 9:16 file | Rotation metadata or non-square pixels | Re-encode upright with `setsar=1` |
| `NOT CHECKED ... no safe zone recorded` | Nothing published for that canvas | Preview in the ad manager; optionally `--zones` with your measurement |
| `elements were measured on` another size | One elements file reused for a different shape | Give each shape its own boxes |
| `variants.py`: code used twice | Two factors share a code | Make codes unique across factors |
| `read` says "not finished" | Sample below the plan | Wait; do not lower `--planned` to force a call |
| Platform rejects a file that passes here | Limit changed, account-specific rule, or policy (not a technical spec) | Read the rejection text, re-verify the source, update the database |
| Meta shows a different crop in feed | Placement asset customisation or automatic cropping | Supply a per-placement asset and preview each |
