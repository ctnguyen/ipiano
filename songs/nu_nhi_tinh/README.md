# Nữ Nhi Tình

`nu_nhi_tinh.musicxml`, title "Nữ Nhi Tình – Bản kết hợp" (the combined version). Rules and methods common to all songs
are in [`songs/README.md`](../README.md); this file only holds what is particular to this one.

## The arrangement

- **Main part:** the "hard" arrangement of Maiden's Love (女兒情), E♭ major, 4/4, ♩ = 75.
- **Intro:** the first 28.6 s (0:00–0:28.6) of the YouTube video `FMsClFnrwnI`, transposed up
  3 semitones and inserted at the start of beat 4 of measure 28. Measure 28 becomes a 3/4
  measure, measure 29 is the 1/4 pickup of the inserted passage ("Đoạn chèn"), measures 30–36
  are the intro in 4/4, and measure 37 (2/4) holds its final chord and the pickup back into the
  main part. 66 measures in all, 1171 played notes (1090 main, 81 intro), 7 pages, 30 systems.
- **Pedal:** 84 presses (see [Pedal marks](#pedal-marks)).

## Decisions (settled, not to be reopened)

- Measures 2 and 4: the arpeggio runs are played by **both hands in cascade**, groups of 3–4
  notes passed from hand to hand (the score shows them on the staff of the hand that plays
  them).
  - Measure 2, B♭2 → E♭6: LH B♭2-E♭3-F3 (4-2-1), RH B♭3-C4-E♭4-F4 (1-2-3-4), LH B♭4-C5-E♭5
    (3-2-1), RH E♭5-F5-B♭5-C6-E♭6 (1-2-3-4-5).
  - Measure 4, C3 → B♭5: LH C3-E♭3-F3 (5-3-1), RH G3-B♭3-C4-E♭4 (1-2-3-4), LH F4-G4-B♭4-C5
    (4-3-2-1), RH E♭5-F5-G5-B♭5 (1-2-3-4).
  - The longer fourth note of each run (B♭3, G3) is where the hands change; in measure 2 the
    E♭5 is struck twice, the left thumb releasing it and the right thumb striking it again.
- Measures 16, 18, 45 and 47 (45 and 47 were 36 and 38 before the intro was inserted): the
  runs stay in the **left hand alone**, as the reference performer plays them.
- The intro's fingering was chosen by hand. The main part's fingering elsewhere comes from the
  Parncutt-style fingering engine (`pk finger`): thumb and little finger avoid black keys where
  an alternative exists, comfortable spans per finger pair, scale-style thumb crossings, no
  repeated finger in fast legato, free repositioning on leaps beyond an octave.

## Metadata and timing in the file

- **Metadata** in `<identification><miscellaneous>`:
  - `source-video`: <https://www.youtube.com/watch?v=ZGA75MPMIH8> (the falling-notes video of
    the main part);
  - `source-intro`: `FMsClFnrwnI, 0:00–0:28.6, transposed +3`;
  - `output-stem`: `NuNhiTinh_Kethop` (the name of the generated files);
  - `counter-splice`: `111 141`, the inserted passage in quarters. The original video's measure
    counter was computed with floating-point splice arithmetic; this field lets the generator
    reproduce that clock exactly.
- **Timing:** 107 notes carry an `attack` and 110 a `release` attribute (in divisions, 10080
  per quarter). They shift the note's start or end in the video and audio where the
  performance differs from the notation; the PDF is unaffected. 76 attacks and 79 releases are
  on intro notes, which follow the source performance; the other 31 of each are main-part notes
  after the join (131.7–154.7 s of video), whose times keep the original splice arithmetic
  exactly.

## Pedal marks

The reference sheet has no pedal marks. They were added on 2026-12-25 with `pk pedal`, following the
[common method](../README.md#pedal) with no exception. No note, fingering or timing changed: the event
hash below is the same as before.

The harmonies found agree with the chord labels printed above the inserted passage (measures 30–37).
As a comparison only, 65 of the 84 releases fall within 0.25 s of a release estimated from the
source recordings.

## Regenerate

```sh
pk generate songs/nu_nhi_tinh/nu_nhi_tinh.musicxml
```

This writes `output/nu_nhi_tinh/NuNhiTinh_Kethop_YYYYMMDD.pdf` and `.mp4`, dated today.

## Where the song file comes from

The reference files are `NuNhiTinh_Kethop_20261213.pdf` (7 pages) and
`NuNhiTinh_Kethop_20261213.mp4` (1600×600, 60 fps, 12773 frames, 212.883 s), made on
2026-12-13 by earlier one-off scripts:

| File | SHA-256 |
|---|---|
| `NuNhiTinh_Kethop_20261213.pdf` | `a6a7091810adc1d17f531ba38fc33d21c9bccca5347101e5c3715761be8fcdd6` |
| `NuNhiTinh_Kethop_20261213.mp4` | `4421ffa0ad36c0f2fdd4e60c893540ebabfa39952f1dff03d45500a8f2dbde39` |

The song file was **reverse-engineered from these two files only**, with the utilities of this
repository: `read-video` read every note of the MP4, `omr` read the PDF, and the two were
reconciled. Older working files (the verified 2026-07-16 score of the main part and its note
list) served only as independent checks afterwards, never as input.

The reverse step was **not fully automatic** for this song:

- Audiveris 5.10.2 read 65 of the 66 measures of the original PDF: it missed the final
  whole-note chord (measure 66) and the tempo mark, mis-timed the two-hand cascades, several
  tied bass chords and voice shifts, and mis-split measure 28. The raw OMR gave 1123 attacks
  against 1171, with 48 of 66 measures exactly right. `pk reverse` therefore stopped on an
  alignment ambiguity.
- The song was then rebuilt measure by measure from the video intervals, the recognised notes,
  the note positions in the vector PDF and targeted visual checks of PDF crops. Manual
  corrections, all checked against the PDF:
  - the tempo mark ♩ = 75 and the 3/4 + 1/4 split of measures 28–29;
  - the final whole-note chord of measure 66, recovered from the video and seen on page 7;
  - the rhythm of the cascades in measures 2 and 4 and of the bass chords in measures 1 and 3;
  - tied bass chords (dotted eighth tied to quarter) in measures 12, 13, 14, 20, 41, 42, 43
    and 49, a double-dotted eighth tied to quarter in measure 64, and the right-hand E♭5
    (dotted quarter tied to quarter) in measures 28, 57 and 63;
  - intro rhythms in measures 30–35 (page 4, systems at measures 29 and 33);
  - engraving: title, intro label, chord labels, final barline, redundant naturals and hidden
    secondary-voice rests.
- The video reader flagged 40 of 1171 notes with 44 observable conflicts (6 short cascade
  notes whose bar order is ambiguous, 18 undecided onset and 20 undecided end frames where two
  notes touch). All were resolved from the notation and recorded.

## Verification numbers

Regenerated outputs against the two reference files (2026-12-19, before the pedal marks and the
panel above the falling notes were added). The reference video has neither, so compare it with a
`--plain --voice synth` video of the song file without its pedal marks:

| Check | Result |
|---|---|
| Note events | 1171/1171 notes match the notes read from the reference MP4 in pitch, hand and finger; every regenerated start and end lies inside its read interval; no hidden note |
| Video frames | 0 of 12773 decoded frames differ (`pk compare-video`) |
| Audio (chroma DTW, `pk verify-audio`) | against the reference soundtrack: whole 0.9997, worst of 10 segments 0.9988, intro window 0.9949; main part against the YouTube source audio 0.9264 (the 2026-07-16 version reached 0.926); audio 212.885 s ≥ video 212.883 s |
| Musical content | every note's pitch, spelling, onset, duration, tie, hand and fingering equals the reference sheet (main part: 1132/1132 note elements against the 2026-07-16 score; intro: 81/81 notes); same key, tempo and time signatures |
| PDF content | 66 measures with the same time signatures; 1215/1215 noteheads on the same staff, measure, pitch position and head type; 1213/1213 printed finger digits on the same notes; 30 systems starting at the same measures on the same pages; 7 pages |
| PDF rendering | 0/7 pages pixel-identical: page size, staff grouping, some beams and the splitting of some rests differ; not a goal |
| Source audio | the archived YouTube soundtrack equals the audio extracted from the downloaded video, correlation 0.99999999 |

The audio is not bit-identical: the original soundtrack was a one-off splice of an older
recording with re-synthesised notes, which the generator does not reproduce. The video is
identical frame by frame, but the MP4 file differs because its audio differs.

Canonical event list SHA-256 (sorted-key compact JSON of `pk events`):
`d97fc2260a3292ca74197e44a47c6d5b3dfd2c22cd8e3c80e2d9c3354f1ac4f5`.

## Tests for this song

- **Default suite** (from `tools/`: `python3 -m unittest discover -s tests -t .`): checks this
  song's 66 measures, its 1171 note events, its 84 pedal presses and the event hash above
  (`tools/tests/test_score.py`), and 8 golden video frames of the song
  (`tools/tests/test_video_frames.py`).
- **Full-song test** (opt-in, about 8 minutes, needs the `check` extra):

  ```sh
  cd tools
  python3 -m unittest tests.integration.roundtrip_song
  ```

  It generates the song's PDF and MP4, reads them back with `omr` and `read-video`, applies a
  reviewed, fingerprint-guarded list of corrections for this PDF
  (`tools/tests/data/song_omr_corrections.json`, 15 measures: 78 note elements removed, 96 added,
  1119 kept), then runs the normal strict `merge`. It requires all 1171 note events, the
  notation, 1215 noteheads, 1213 finger digits, 30 systems and 7 pages to match, with zero
  unresolved items. The corrections list is the current gap between OMR and the score: the
  test passes only with it, so the reverse step is not yet fully automatic for this song.
- **Exact video reproduction:** the reference video was made with the static ffmpeg 7.0.2
  build; the 0-frame difference depends on that x264 build.

## Tooling gaps this song revealed

- **OMR:** Audiveris misses whole-note chords at the end of a piece, tempo marks, fast
  multi-voice runs and some tied chords, and mis-splits irregular measures; it exports no
  fingering. The 15 measures of `tools/tests/data/song_omr_corrections.json` are the concrete
  targets.
- **Merge:** a raw OMR with wrong measure lengths stops the alignment with an ambiguity report
  rather than proposing corrections.
