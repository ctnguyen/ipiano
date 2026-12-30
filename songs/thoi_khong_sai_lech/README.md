# Thời Không Sai Lệch

`thoi_khong_sai_lech.musicxml` transcribes the Grey Tracks Piano solo of 錯位時空. It uses C minor, 4/4 and ♩ = 66. There are 55 measures, 1,190 attacks (721 right hand and 469 left hand), 105 pedal intervals and five A4 pages.

| Measures | Section |
| --- | --- |
| 1–4 | Introduction |
| 5–12 | Verse I |
| 13–20 | Refrain I |
| 21–25 | Interlude |
| 26–33 | Verse II |
| 34–42 | Refrain II and its cadence |
| 43–46 | Bridge |
| 47–50 | Final refrain |
| 51–55 | Coda |

The recurring bass cycle starts on C, G, A♭ and E♭. The refrains use F minor, D♭ and G major in their second half. The interlude at measure 21 and the cadence at measure 42 include E natural over C. The final refrain starts low and returns to the introduction's register in the coda.

## Sources

- [Grey Tracks Piano cover](https://www.youtube.com/watch?v=FeiS4ESIeeM) supplies the performed notes and timing. Local `cover.mkv` SHA-256 is `0ff1aed75400641721280c7ba83d4ee9950c56cfda8d1cd87935c581e4d23dc0`. The mono `cover.wav` SHA-256 is `08678d874fd569b43159b2b55e3f8fd1ecbae24ee07a8676f5939de73621df16`.
- [艾辰 recording](https://www.youtube.com/watch?v=P9mqCv1yhBE) supplies the melody and phrase cross-check. Local `original.mkv` SHA-256 is `7ec28973e52ad4b106f8cc0e5cfbcaa4481a3b9c174ed56f9321a58f323c035e`. The mono `original.wav` SHA-256 is `84e0e0f932f4908debb69ef41736aadaa7cb4144c6ffcef4b29031347d11e70f`.

## Notation and performance

The measured pulses and bass changes place the bars. Most strokes fall on a sixteenth-note grid. The short passing notes and rolled attacks at the ends of measures 2, 3, 52 and 54 retain their finer spacing. One voice per hand keeps the engraving readable. Written durations can be shorter than the recorded decay: the key is released where the written note ends, and the pedal carries the sound.

Beat 3 of measures 15, 19, 36, 40, 45 and 49 is one gesture, G–G–E♭, written the same way each time: dotted sixteenth, dotted sixteenth, sixteenth over two left-hand eighths. The second and third notes fall at 0.34–0.39 and 0.69–0.72 of the beat. An eighth-note triplet fits measures 19, 45 and 49 better, this spelling fits 15, 36 and 40 better, and it keeps the video counter at 32 steps per measure. The exact times are in `attack`.

### Hands

The video shows the lower register in the foreground and the upper register farther from the camera. The opening C4 is assigned to the left hand and C5 to the right. Elsewhere the distribution uses register, pitch continuity and hand spans. No hand plays more than an octave at once. Settled on purpose:

- Measures 13, 17 and 34, beat 4: the left hand takes G4 with D4 (fingers 1 and 2), then G3 with 5. In the right hand, G4 would make a tenth with B♭5. Measure 38 has no G4: its fundamental falls there and rises in the other three.
- Measure 24, F4 on the second beat, and measure 48, D4 in the second beat: right hand, as part of its octaves. The left hand does not move at those strokes in the picture.
- Measure 53, C4 on beat 2: left hand, as in measure 3.

### Fingering

Fingering starts from `pk finger` and was then reviewed figure by figure. The fingers of the recording are not known.

- The left little finger plays the lowest note that starts a figure. The figure then opens towards the thumb. Octaves are 5–1.
- Exception: in measures 13, 17, 34 and 38 the little finger also plays the G3s around G2. There is a dotted eighth to move from G2 to G3, and the hand is then in place for D4 and G4. Between measures 31 and 32 it moves from B♭2 to F2, where a new figure starts.
- In measures 47–50, right-hand octaves are 1–5 on white keys and 1–4 on black keys. In the quiet measures 23 and 24, F4–F5 is 1–4, to connect the top line with the G octaves.
- Parallel measures use the same fingers. Where measures 5, 6, 9, 26, 27 and 31 differ, the notes before or after the shared note differ.

### Pedal

The pedal follows the generated settings with these exceptions. The final chord remains on the preceding pedal until cover 201.35 s. One press holds the whole harmony in measures 4, 25, 50 and 54, where the generated lift fell inside it and cut the ringing notes once the keys were released at their written ends.

`source-video` and `melody-reference` store the links above. The `attack` attributes preserve the measured attack times relative to the first note at cover time 1.716 s. The `release` attributes end each key press at the next stroke of the same hand, which is where the written note ends in played time. Before the same key is struck again, up to 25 ms are left free. The recorded decay is not used: it made 564 falling bars more than one and a half times as long as the written note. Standard dynamics and hairpins mark the main changes in touch. Note-level `dynamics` comes from the event velocities.

## Build and verification

`pk transcribe` produced 1,237 candidate notes. A semitone-shifted pass, a four-partial stroke check, comparison across repeated sections and picture controls guided the edit. The first A♭ at 5.367 s was placed at A♭3. The final review removed 20 attacks without convincing evidence of a new stroke, restored one melody note, moved six notes to the other hand and revised the fingering.

Against the cover, the rendered score has a mean spectral cosine of 0.914 and a level error of 3.03 dB. These figures barely react to single notes, so they do not establish note accuracy. The original-recording chroma comparison checks phrase placement and transposition in seven sections.

A structural check found a finger on every attack, no infeasible same-hand chords and no overlapping presses of one key or uses of one finger. The reconstructed onsets match the measured event times within 0.05 ms at MusicXML precision. The international-or-English text test in tools/tests/test_score.py discovers this score by glob. No song-specific unit test was added. The event list SHA-256 from sorted-key compact JSON of `pk events` is `542601e59dd633fce503473e1dc23b86648eba42a770c58ff881f6f88fa30d4d`.

A search of the whole cover for hammer noise without a written note found four strokes, all in verse I and all on the sixteenth grid. They were added: B♭4 in measure 5 (19.68 s), G4 in measure 9 (32.51 s), G4 in measure 10 (37.05 s) and G4 in measure 11 (38.83 s). The strongest remaining peak, 0.189, is close to the 0.202 of the weakest addition, the G4 of measure 10.

### Verse I and verse II

Measures 5–12 and 26–33 share the melody, but the accompaniment is played differently. Do not copy one onto the other. Clear strokes in the cover show these differences:

- Measure 5 plays G4 then B♭4 around beat 3; measure 26 plays B♭4 then G4. Measures 9 and 30 differ in the same way.
- Measure 7 ends with F4 under C5; measure 28 has C4 and G3 in the left hand.
- Measure 8 is mostly a single line; measure 29 has a second voice under it.
- Measure 10 closes with D4 and C4; measure 31 descends B♭3–G3–E♭3–B♭2.

## Regenerate

```bash
export PYTHONPATH=tools PYTHONDONTWRITEBYTECODE=1
export PIANOKIT_MUSESCORE="$HOME/tools/squashfs-root/AppRun"
python3 -m pianokit generate songs/thoi_khong_sai_lech/thoi_khong_sai_lech.musicxml --voice ydp
```

MuseScore 3.6.2 engraves the PDF. The MP4 uses the YDP voice by Zenph Studios. The command writes both files under `output/thoi_khong_sai_lech/` with the title from this README and one generation timestamp.

## Tooling gaps

The recognizer can report ringing notes again and choose the wrong octave when the upper partials dominate. A per-pitch comparison against measured lower-key spectra would help triage those cases. The acoustic offset is an estimate of decay and is unreliable as a key-release measurement in pedaled passages.

## Uncertain notes

The melody and notes were approved by ear on 2026-12-30, before key releases and four pedal lifts were changed and five notes were added in verse I. These notes are kept because the phrase or a parallel measure supports them, while the sound alone does not prove a new stroke. Times are in the cover.

| Measure | Time | Note | Reason to keep, reason to doubt |
| --- | --- | --- | --- |
| 6 | 21.927 s | F4 | Measures 27 and 31 have it. |
| 6 | 22.365 and 22.593 s | E♭3 and repeated G4 | The repeated-note gesture recurs in measures 5, 9, 26 and 27. The G4 partials fall. |
| 10 | 36.366 s | G4 | Can be the fifth partial of the E♭2 struck with it. |
| 10 | 37.049 s | G4 | Measure 6 repeats it at the same place. Weakest of the four added strokes. |
| 11 | 40.846 s | E♭5 | The partials match measure 32, which has E♭4 and E♭5, within 2 dB. They can also come from E♭4. |
| 22 | 78.895 and 80.655 s | E♭3 and B♭2 | Bass of the figure, weak fundamental. |
| 34 | 123.175 and 123.869 s | G3 | The figure recurs in measures 13, 17 and 38. Both fundamentals fall. |
| 46 | 167.255 s | D1 | Completes the octaves G, F, D. The little finger reaches below the picture. Two measurements of its fundamental disagree. |
| 47 | 168.404, 169.304 and 169.746 s | G5 | Inner doublings that share partials with lower notes. |
| 47 | 168.843 s | G5 | Restored for the melody: measures 13, 17, 34 and 38 have G5 there and octaves surround it. The hand is blurred in the picture. |
| 48 | 173.527 s | E♭2–E♭3 | Weak rise, the octave is still ringing. |
| 49 | 176.785 s | G5 | Inner doubling. |
| 54 | 197.364 s | C4 | The note is clear, the hand is not. |
