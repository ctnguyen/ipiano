# Happy Birthday

`happy_birthday.musicxml` joins three piano renditions of “Happy Birthday” in C major. The first two use
quarter note = 120 and the jazz rendition uses quarter note = 135. The score has 39 measures,
445 strikes, 22 pedal presses and ten systems across four pages. Measure numbers below are the
printed numbers, beginning with pickup measure 0.

## Arrangement and sources

| Section | Measures | Source timing | Source metre and pulse | Notes and register |
| --- | --- | --- | --- | --- |
| Average Piano Joe, Toms Mucenieks | 0–8 | Audio pickup 27.187 s, last attack 38.713 s. First lit key at frame 1625 (27.083 s), final key clears at frame 2366 (39.433 s). | 3/4, about ♩ = 123 over the first four downbeat intervals, with a ritardando. The pickups are uneven. | 53 notes, C2–G5 |
| Veteran, Erik C | 9–17, with the pickup in the link at 9 | Audio pickup 19.753 s, last attack 37.562 s, final key release about 37.65 s from bar lengths. The first falling bar reaches the keyboard area around 19.73 s. | 4/4, about ♩ = 116 over the first four downbeat intervals. Eighths are generally straight, with a freer ending. | 125 notes, C2–C6 |
| Jazz, Hiroshi Nakamura | 18–38 | First pickup at 2.849 s, final chord at about 37.86 s. | 4/4 with a 2/4 pickup link, swing at about ♩ = 135. | 267 strikes |

The last preceding detected attack and first following detected attack were 26.024 s and 39.990 s
in the first clip, and 15.946 s and 41.323 s in the second. The cuts follow the played pickups and
cadences. Titles and sustain tails can continue beyond those boundaries.

- `source-video`, Average Piano Joe. <https://www.youtube.com/watch?v=pgPRR41BkgA&list=PLRBpcVfCQAcA&index=18>
- `source-video-2`, Veteran. <https://www.youtube.com/watch?v=o3tAWjEpbO0&list=PLRBpcVfCQAcA&index=19>
- `source-video-3`, “Happy Birthday in Jazz Style”, arranged and played by Hiroshi Nakamura. <https://www.youtube.com/watch?v=VTbf4H1URd8>

Local references live in `output/happy_birthday/sources/`. SHA-256:

| File | SHA-256 |
| --- | --- |
| `video1_first60s.mp4` | `c9cc0cb61a07333920e64a12ee92f765f583e5002d3345525f7acfdfed25b9c6` |
| `video2_first49s.mp4` | `b5e8dd6c9f1f9b35f9260500bfa196ca5c5074f31415d5138151dedcb4fd00d5` |
| `audio1.wav` | `542d57411b91e1c7d2f44edf859fff0fa79e11e05cacb0696b7ca89e6b064770` |
| `audio2.wav` | `e06de82d012e455df49103f772668dd51c01823377124f4ff51ad21ca64209f3` |

## Join, notation, and performance

- Both sections stay in their original key and register. Measure 9 is a 2/4 link with a quarter
  rest and Veteran’s two eighth-note pickups. The next bar starts in 4/4. The score’s final key
  release in the first section is at 12.338 s and the second pickup starts at 13.000 s, leaving
  about 0.662 s with keys and pedal up. These times exclude the generator’s lead-in.
- Average Piano Joe retains its measured attack times. Veteran is uniformly about 3.2% faster
  than its source clip so its steady quarter notes agree with the written pulse. Relative
  timing within each rendition is preserved, including the uneven pickups, rolled chords, and
  ritardandos. A final 6/4 measure gives Veteran’s closing arpeggio and high chord room within
  the written score. The right-hand rests show the beat subdivisions and midpoint, and the
  printed “rit.” describes the slowing already present in the measured attacks.
- The sheet uses one voice per staff, with regular note values. `attack` reconstructs the
  audio onsets, and `release` follows the estimated falling-bar lengths. The G4 at 30.425 s
  in the first source uses its estimated 233 ms key duration. The right hand plays G4–A4–G4
  with fingers 2–3–2, matching the opening move and return. Short release estimates and the
  extent of the recorded pedal tails remain less certain than attacks.
- `pk pedal` supplied all pedal marks. The first source shows “Sustain: No” at 29.07 s and
  “Sustain: Yes” at 31.00 s, with sustain still indicated at 39.45 s. The score uses its own
  harmony-based pedal changes and lifts at the join and at the final key release. Veteran’s
  recording remains audible after the last keys release around 37.65 s. The score follows the
  project’s pedal rule at that cutoff, and the recording’s closing decay falls outside the audio
  comparison.
- Hand assignments follow the filmed hands, including Veteran’s alternating left-hand
  accompaniment around middle C and its right-hand lower chord tones there. Visible fingering
  anchors include the first player’s left thumb on the upper C3 around 33.04 s and Veteran’s
  right thumb and little finger on the F4–F5 octave around 32.35 s and 32.68 s. The inner
  fingers of that octave chord use 2 and 3. Other fingers are practice choices based on the
  visible hand shapes, the `pk finger` pass, and an ergonomic review. Similar bass figures
  and each pair of repeated pickup notes use consistent fingering.

## Jazz rendition

Veteran resolves to C major. The jazz pickups are G4 and the opening C dominant begins a
chromatic descent through B7 and B-flat7 to A7 and D minor. Altered dominants and diminished
chords lead back through ii–V motion in C. The chromatic tag ends D-flat7 to C6(9).
No transition chord or transposition is needed. Measure 18 repeats the 2/4 link pattern
from measure 9. The quarter rest is at 120 and the two pickups start at 135.

The swung eighths put sampled offbeats near two thirds of the beat. Printed tuplets remain
explicit, including the triplets in measure 37 with played spacing around 135–165 ms.
At measure 38 beat 2 the recorded RH chord follows the bass by 185–200 ms. The final tonic
uses a modeled release from the video fade, so the exact physical release remains uncertain.

The printed score takes precedence over performance differences. The performance adds B3 to
the D-flat dominant in measure 21, favors E-flat3 over E3 in measure 28, and substitutes
A-flat4 and G4 for B4 and A4 respectively in the final two chords of measure 29. Measure 30
has an early F-sharp4. Measure 36 has A4 and C5 in place of A-flat4 and B4 in its opening chord,
a bass reattack within a written tie, and no separate A4 in its last chord. Fifteen printed
strikes have estimated timing. An estimated chord-tone release follows the corresponding played
tone or its chord partners where possible.

Of the jazz fingering assignments, 23 are readable from the filmed contacts, 229 are inferred
from hand shape and 15 have no visible contact for the printed attack. Editorial choices
include the LH descents in measures 22 and 37 (1–2–3–4 and 2–3–4), the measure 27 bass
(1–3–4–3), the matching 2–2–2–3–2 figures in measures 20 and 28, and finger 4 on the
measure 31 C3 after D3 on 3. The closing RH E3–G3–A3–D4 uses 1–2–3–5. The closing LH
C3 remains inferred. No confirmed filmed finger was deliberately changed.

The jazz is almost dry. Catch the tonic at the end of measure 21 after the D-flat bass releases,
and lift before the chromatic entry in measure 22. Hold the tied tonic into measure 26 and the
chord in measure 35 with the fingers, keeping the bass clear. Delay the last press by about 36 ms
after the measure 38 tonic attack, once the split dominant has cleared, and lift at the modeled
key release. The first two sections retain their generated pedaling.

## Source reconciliation and checks

The falling bars were sampled at multiple heights and checked against the keyboard and hand frames.
`pk transcribe` ran on local audio windows starting at 22 s and 14 s. Four audio-only detections
were removed after visual review: G2 at 33.344 s and a new F2 at 36.030 s in clip 1, and G5 at
29.072 s and D4 at 34.985 s in clip 2. In clip 2, the D4 at about 25.998 s and G4 at about
28.556 s were added from the visible bar and lit key, with onsets taken from their chord. The
first video’s counter advances from 59 to 112 across the selected rendition, agreeing with its
53 attacks. No other pitches were inserted. The two pickups and the final release in clip 2 were
checked separately from the on-screen label.

**First two renditions.** Their 178 events are unchanged. The reconciliation error was
under 0.11 ms. The chroma comparisons with the synth voice reached 0.961 for Average Piano
Joe and 0.934 for Veteran, measured through key release. The two-rendition PDF and video
were rendered and approved on 2026-12-29.

**Combined score.** With the video lead-in, Veteran's last key releases at 33.837500 s,
the pedal lifts at 33.838542 s, and the first jazz G4 starts at 34.500000 s. This gives
**0.661458 s with all keys and pedal up**. Recorded-piano release decay occupies part
of that interval. After a 29.666667 s shift, the 267 jazz events match the approved
performance within 1.1 × 10⁻¹⁴ s, with identical note durations and both pedal intervals
shifted by the same amount. No key or finger overlaps were found.

The score keeps 6.2 mm scaling. The first two pages retain their original system breaks.
Page 3 contains systems starting at 18, 22 and 26, and page 4 starts systems 30 and 34.
The 440-tenths spacing applies across the score. The larger Jazz heading clears the page 3
number from the final chord labels in the first jazz strip.
The canonical SHA-256 of compact, sorted-key `pk events` JSON is
`81ed3a29151df9090d859f6d627e10848f6d8842f6bdedbb89cdc221ae1a07b8`.

Local evidence under `output/happy_birthday/analysis/` includes `audio1.json` and `audio2.json`
(raw transcriptions), `verified-bars1.json` and `verified-bars2.json` (visual candidates),
`trace-report.txt` (alignment), `hands*.jpg` and `detail*.jpg` (hands and keys),
`counter-pedal1.jpg`, `boundaries.txt`, `score-source-map.json`, `events.json`,
`harmonies.txt`, `audio-check*.json`, and revised `preview_f455.png` and `preview_f2023.png`.
The visual candidates include some split bars and particle spill. The score-source map records
the reconciled attacks and the release review is recorded in `release-adjustments.json`.

The generic video reader’s single scan row is sensitive to particles and spill into adjacent keys
in these clips. Sampling along the trajectory of each falling bar and comparing multiple heights
made it easier to distinguish those effects from new attacks.

## Regenerate

```sh
PYTHONPATH=tools python3 -m pianokit generate songs/happy_birthday/happy_birthday.musicxml
```

This writes `output/happy_birthday/Happy Birthday_YYYYmmDDThhmmss.pdf` and `.mp4`,
using this README's title and one shared local timestamp. You can remove the timestamp afterward.

The default suite has checks for the score counts and event hash in `test_score.py`, the pedal
method in `test_pedaling.py`, and the position counter in `test_guide.py`. There is no full-song test.
