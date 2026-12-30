# Happy Birthday

`happy_birthday.musicxml` joins two complete piano renditions of “Happy Birthday” in C major at a
written quarter note = 120. The score has 18 measures, including the opening pickup and the link,
178 played notes (96 right hand, 82 left hand), 20 pedal presses, and five systems across two
pages. Measure numbers below are the printed numbers, beginning with pickup measure 0.

## Arrangement and sources

| Section | Measures | Source timing | Source metre and pulse | Notes and register |
| --- | --- | --- | --- | --- |
| Average Piano Joe, Toms Mucenieks | 0–8 | Audio pickup 27.187 s, last attack 38.713 s. First lit key at frame 1625 (27.083 s), final key clears at frame 2366 (39.433 s). | 3/4, about ♩ = 123 over the first four downbeat intervals, with a ritardando. The pickups are uneven. | 53 notes, C2–G5 |
| Veteran, Erik C | 9–17, with the pickup in the link at 9 | Audio pickup 19.753 s, last attack 37.562 s, final key release about 37.65 s from bar lengths. The first falling bar reaches the keyboard area around 19.73 s. | 4/4, about ♩ = 116 over the first four downbeat intervals. Eighths are generally straight, with a freer ending. | 125 notes, C2–C6 |

The last preceding detected attack and first following detected attack were 26.024 s and 39.990 s
in the first clip, and 15.946 s and 41.323 s in the second. The cuts follow the played pickups and
cadences. Titles and sustain tails can continue beyond those boundaries.

- `source-video`, Average Piano Joe. <https://www.youtube.com/watch?v=pgPRR41BkgA&list=PLRBpcVfCQAcA&index=18>
- `source-video-2`, Veteran. <https://www.youtube.com/watch?v=o3tAWjEpbO0&list=PLRBpcVfCQAcA&index=19>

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

## Source reconciliation and checks

The falling bars were sampled at multiple heights and checked against the keyboard and hand frames.
`pk transcribe` ran on local audio windows starting at 22 s and 14 s. Four audio-only detections
were removed after visual review: G2 at 33.344 s and a new F2 at 36.030 s in clip 1, and G5 at
29.072 s and D4 at 34.985 s in clip 2. In clip 2, the D4 at about 25.998 s and G4 at about
28.556 s were added from the visible bar and lit key, with onsets taken from their chord. The
first video’s counter advances from 59 to 112 across the selected rendition, agreeing with its
53 attacks. No other pitches were inserted. The two pickups and the final release in clip 2 were
checked separately from the on-screen label.

- The exported event list retains all 178 reconciled attacks. No key or finger is assigned to
  overlapping strikes. The largest difference between the planned and serialized onset is under
  0.11 ms, after the placement and tempo adjustment described above.
- Chroma similarity from `pk verify-audio` on per-section scratch audio with the `synth` voice was
  0.961 for Average Piano Joe and 0.934 for Veteran. The second reference excerpt was sped up by
  the same factor as the score. These comparisons stop at key release.
- MuseScore 3 exported the sheet for `pk preview`. Preview frames cover the pickup, join, second
  section, and cadence. The full PDF and video were
  generated on 2026-12-29, and the owner listened to the video and approved it.
- The canonical SHA-256 of compact, sorted-key `pk events` JSON is
  `d5c0ec558797fb1b7093c3c04d8efcde66949c3e527cf069519fb9c1d162d3b5`.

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
