# SPEED — one continuous 9:16 race

A Hidden Systems shorts format: four real speeds on one start line, raced in one second, then
measured three ways (log ladder → own-length stack → 100 m drag). 1080×1920, 30 fps,
20 s, one continuous world, no captions.

```
python3 -m shortform_speed.build shortform_speed/episodes/hs_speed_race_9x16.json \
    --out /workspace/downloads
```

Outputs `hs_speed_race.mp4` and a 0.4 s contact strip `hs_speed_race_sheet_0.4s.jpg`.

## Why it is built this way

**The voice is the clock.** `voice.py` synthesises each line with Supertonic (three takes at
different sampling steps, median spoken length wins), then recovers word timings from the winning
take with `faster-whisper` and aligns them onto the script tokens. Every cut, lane launch, number
landing and marker drop is placed on those measured times — `film.plan()` derives the six beats
from the line starts, `voice.cue()` returns the time of a phrase inside a line. Nothing is timed
by hand, so re-recording a line re-times the film.

**One stage, no card swaps.** The six beats are camera positions on the same stage:

| beat | picture | what moves |
|---|---|---|
| 01 HOOK | four racers arrive, `560,000×` rolls up | per-lane entrances, speed count-up, slow push |
| 02 ONE SECOND | the four race for one second at each real ground speed | motion-blurred ground scroll, live distance |
| 03 SCALE | the four distances drop onto one log ladder, 1 mm → 10 km | markers falling, ladder drawing |
| 04 LENGTH | the rocket measured at 110.6 m, then stacked 22 times | dimension line, 22 stamps |
| 05 DRAG | 100 m drag, same start and finish | three finish, the snail does not |
| 06 CLOSE | back on the line, the number lands | count-up, end stamp |

**Numbers carry the race, not the drawing.** Every silhouette is scaled to read at phone size; the
labels and counters are the measurement. The sources:

- snail 1.2 mm/s, cheetah 31 m/s (112 km/h), F-22 Mach 2.2 ≈ 670 m/s, Saturn V max 2,400 m/s
  (8,640 km/h)
- 670 ÷ 0.0012 = 558,333×, shown rounded as 560,000× with the exact ratio printed under it
- 100 m: 23 h / 3.2 s / 0.15 s / 0.04 s
- Saturn V 110.6 m long, 10.1 m wide; 22 × 110.6 m = 2,433 m ≈ 2.4 km in one second

**Sound.** `music.py` writes the bed itself (a 100 BPM minor loop: kick, 808, clap, hats, pad), so
the file carries no third-party rights, and places every SFX on the same beat grid the picture
uses. The mix is bus-compressed (crest ~10 dB) and mastered two-pass with `loudnorm` to
**-14.5 LUFS, TP ≤ -2.0 dBTP**, delivered as AAC 48 kHz stereo.

## Files

| file | role |
|---|---|
| `config.py` | paths, fonts, palette, 1080×1920 contract |
| `voice.py` | Supertonic takes, word alignment, the clock (`clock.json`) |
| `art.py` | silhouettes (snail, cheetah, F-22, Saturn V) as vectors; articulation, not sprite swaps |
| `film.py` | beat plan + per-frame renderer + ffmpeg-free frame iterator |
| `music.py` | bed, SFX, mix, loudness master |
| `build.py` | end-to-end build, encode, 0.4 s sheet |
| `episodes/*.json` | the script: lines in English, gaps, voice |

Run state lands in `runs/shortform_speed/<id>/` (`clock.json`, takes, stems, `build_log.json`);
nothing in `runs/` or `cache/` is committed.

## Checks

```
python3 -m pytest tests/test_shortform_speed.py -q
```

- silhouettes render with real ink and no detached fragments
- beat plan is contiguous and ends on the clock
- every cue lies inside its line
- a rendered frame carries ink at 1 s, 5 s, 10 s, 14 s (no empty frame in the film)
