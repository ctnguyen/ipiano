# Aline

`aline.musicxml`, title "Aline": a piano solo of Christophe's song, C major, 6/8, ♩. = 61.5.
Rules and methods common to all songs are in [`songs/README.md`](../README.md); this file only holds
what is particular to this one.

## The arrangement

- 83 measures, 1049 played notes (626 right hand, 423 left hand), 110 pedal presses, 4 pages.
- Structure: intro (measures 1–8), verse 1 (9–24), chorus 1 (25–32), interlude (33–41), verse 2
  (42–57), chorus 2 (58–65), repeated chorus (66–73), ending (74–83). The harmony turns on
  C – E7 – F – G.
- At most four notes start together, except in the final chord.

## Sources

- `source-video`: <https://www.youtube.com/watch?v=0nbpKz_O7p8>, 0:02–2:48, a filmed live
  performance without falling notes. It is the only source of the notes and the timing.

## Decisions (settled, not to be reopened)

- **This is a thinned arrangement, not a note-for-note transcription.** The close transcription
  had 1152 notes; 103 were removed because dense passages sounded noisy: sounding notes written
  as struck again, doubled octaves in thick chords, and clashing seconds. About 24 of them may
  really be played in the source.
- **Opening (measures 1–2):** the right hand holds E5-G5-E6 while the left hand alone plays the
  arpeggio.
- **Fast ornaments** kept from the performance are written as playable notes: the grace-like
  B–C in measures 6 and 14, the octave tremolos in measures 30 and 68–69, and the repeated
  pick-up note just before many downbeats.
- **Hands:** the camera angle does not show every key, so the hand of an accompaniment note is a
  choice made for comfort. Ninths in measures 52 and 69 are rolled.
- **One voice per staff:** many notes are written shorter than they sound; the pedal holds them.

## Metadata and timing in the file

- `output-stem` is `Aline`; `source-video` is the link above.
- Every note has an `attack` and a `release` attribute: the video and audio follow the timing of
  the performance, while the sheet shows a regular 6/8. The ending slows down, so near
  measures 82–83 the notation is only a reasonable reading of free time.
- Pedal marks come from `pk pedal`, following the [common method](../README.md#pedal) with no
  exception. The harmonies found have the expected root in 80 of 83 measures (the others are
  measures 21, 46 and 54). As a comparison only, 44 of the 110 releases fall within 0.25 s of a
  release estimated from the source recording, whose player holds the pedal longer.
- From measure 57 to 67 and in parts of 74–80 the harmony arrives in the middle of the written
  measure, so the pedal changes there.

## Regenerate

```sh
pk generate songs/aline/aline.musicxml
```

This writes `output/aline/Aline_YYYYMMDD.pdf` and `.mp4`, dated today.

## Where the song file comes from

`pk transcribe` gave the raw notes; rhythm, hands, fingering and layout were then built
with one-off scripts and reviewed passage by passage. The manual work was mostly **removing false
notes**: overtones and ringing strings that the transcription reported as keys. A suspected
overtone was compared with the natural overtone level of the same key when struck alone.

## Verification numbers

- Audio similarity with the source (chroma DTW, `pk verify-audio`, `synth` voice): 0.907. The unthinned
  transcription reached 0.915; removing notes lowers it slightly by design.
- No key is struck by both hands at once and no finger holds two keys.

Canonical event list SHA-256 (sorted-key compact JSON of `pk events`):
`7ce636ea750a853f90c9fd197bf121c1cc47991c5998f9fff1b92d117ce1e51e`.

## Tests for this song

The default suite checks its measures, notes, pedal presses and event hash
(`tools/tests/test_score.py`) and its position counter (`tools/tests/test_guide.py`). It has no
full-song test.

## Tooling gaps this song revealed

- `pk transcribe` reports overtones and ringing strings as notes. A filter calibrated on each
  key's natural overtone level would remove most of them.
- `pk score-from-notes` does not produce playable hands, ornaments or a layout from a free live
  performance.
