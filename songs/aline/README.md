# Aline

`aline.musicxml`, title "Aline": a piano solo of Christophe's song, C major, 6/8, ♩. = 61.5.
Rules and methods common to all songs are in [`songs/README.md`](../README.md); this file only holds
what is particular to this one.

## The arrangement

- 83 measures, 927 played notes (435 right hand, 492 left hand), 85 pedal presses, 4 pages.
- Structure: intro (measures 1–8), verse 1 (9–24), chorus 1 (25–33), interlude (34–41), verse 2
  (42–57), chorus 2 (58–65), chorus 3 (66–74), ending (75–83). The harmony turns on C – E7 – F – G.
- The left hand plays one steady arpeggio pattern per section, with the bass on the first beat of the
  measure. The tune is always on top.
- At most four notes start together, except at six places in choruses 2 and 3 and in the final
  chord.
- The sheet carries dynamics, from *p* in the verses to *ff* in chorus 3 and *pp* at the end.

## Sources

- `source-video`: <https://www.youtube.com/watch?v=0nbpKz_O7p8>, 0:02–2:48, a filmed live
  performance without falling notes. It gives the notes, the tempo, the ornaments and the register.
  The picture is mirrored between 1:52 and 2:22; the left hand is always the one on the wall side.
- `melody-reference`: <https://www.youtube.com/watch?v=sjXALI3Adn8>, a plainer version, used to
  check the tune and the phrases.

## Decisions (settled, not to be reopened)

- **This is an arrangement, not a note-for-note transcription.** The first version (1049 notes) was
  noisy: accompaniment notes mixed into the tune, a left hand without a pattern, and hands in each
  other's way. The right hand was cleaned note by note against the sound of the source, and the left
  hand was written again.
- **Ornaments** of the performance are kept only where the source proves them and they do not cover
  the tune: rolls, pick-ups, quick notes such as the B–C of measures 6 and 14, the run of measure 34,
  and the octave tremolos of measures 30 and 69. They are written as playable notes.
- **The left hand does not stop inside a phrase.** It keeps its arpeggio in measures 8, 16, 33, 41, 73
  and 81–82, where a pause made the music sound cut off.
- **Register from the picture.** Where the keys can be read in the video, the octave follows the hand,
  not the transcription, which often reports an overtone. This lowered the right hand by an octave in
  passages of measures 7–9, 16–17, 40–42, 46–48, 62 and 73–79.
- **Measure 57** holds G4–D5; the two high chords of the transcription were dropped because the hand
  does not play them.
- **Hands and fingers:** many keys and most left-hand fingers are hidden in the video, so the
  fingering is a choice made for comfort. No held chord is wider than an octave.
- **One voice per staff:** many notes are written shorter than they sound; the pedal holds them.

## Metadata and timing in the file

- `output-stem` is `Aline`; `source-video` and `melody-reference` are the links above.
- `ornaments` lists the ornament notes as `BAR:EIGHTH=AMOUNT`, the place counted from the bar line and
  how much softer than the tune the note is meant to be. `lower-led` lists the octave whose lower key
  leads. The generator does not read these two fields.
- Every note has an `attack` and a `release` attribute: the video and audio keep a steady tempo
  that eases into each new section and slows down from measure 81, while the sheet shows a regular 6/8.
- Pedal marks come from `pk pedal`, following the [common method](../README.md#pedal) with no
  exception. The harmony changes in the middle of the measure only in measures 74 and 75.

## Regenerate

```sh
pk generate songs/aline/aline.musicxml
```

This writes `output/aline/Aline_YYYYMMDD.pdf` and `.mp4`, dated today.

## Where the song file comes from

This section tells how the present version was reached, so that the next person can continue from it
instead of starting again.

### 1. From the source to the notes

1. `pk transcribe` on the source gave the raw notes. They hold many false ones: a key's overtones
   reported as keys an octave or more above it, and strings still ringing reported as new strokes.
2. The bar lines were placed on the source, so that every sound has a measure and an eighth.
3. The harmony is regular (verse: two measures each of C, E7, F, G; chorus: one measure each), so each
   passage could be compared with its parallels: verse 1 with verse 2, chorus with chorus.
4. **The first version kept too much.** A thinned transcription was still noisy and hard to play. What
   worked was to stop thinning and write the score again, one line for the tune and one pattern for
   the left hand, using the transcription only as evidence.

### 2. The tune (right hand)

Each doubtful note was measured in the sound: how much its first three partials rise at the moment of
the stroke.

- The **first** partial rising by about 10 dB or more normally means that the key was struck.
- Only the **upper** partials rising usually means that another, lower key was struck.
- Two keys an octave apart share partials, so this test alone can choose the wrong octave. The
  picture or a parallel passage has to decide.

The melody reference was then used to check the phrases, not to replace notes.

### 3. The left hand

It is composed, not transcribed: a few figures of six eighths, bass on the first beat, always the same
fingering. A calm wave (such as C2 G2 C3 E3 C3 G2) for the verses, the same wave an octave higher for
the intro, a denser one for chorus 1, and a low octave followed by a rise for chorus 3. The bass
harmony follows the source; the exact inner notes do not claim to.

### 4. The ornaments

Removing all quick notes made the tune clean but lifeless. They were put back one at a time, each only
if (a) its stroke is proved in the sound, by the order and the moment of the attacks a few hundredths
of a second apart, and (b) it does not lie over the tune or rub against the left hand. They are played
softer than the next tune note. That softness is what lets them stay without making noise.

### 5. The passages that sounded cut off

They were searched for with numbers: the level of the last 0.2 s of each measure against the median of
that measure, and every gap of two eighths or more between left-hand strokes. The cause was a left hand
that stopped in the middle of a cadence measure (8, 16, 33, 41, 73, 81, 82). Three soft notes continuing
the arpeggio repaired most of them.

### 6. Reading the keys in the picture

The camera is fixed, so one map of the keyboard serves the whole video:

1. Undo the mirror for the frames from 111.700 s until 142.233 s.
2. Count the black-key groups **from the treble end**: the first complete pair beside the cheek block is
   C♯7–D♯7. Counting from anywhere else gave a map several keys off, and wrong conclusions.
3. Fit the tips of the black keys to a projective line (81.75 s is a good reference frame), register
   the other frames to it on the piano case, and draw the key names on the picture.
4. A pressed white key shows a dark line at its near edge. Look at a few frames around the stroke.
5. Check the map on known notes: E6 at 2.60 s, G5 at 98.10 s, G4 at 17.88 s.

The right hand is often readable, the left is mostly hidden behind it. Counted by measure: 15 sure, 56
likely, 12 unreadable (4, 6, 14, 30, 31, 36, 53, 68–72). "Sure" and "likely" are about the key named at
that moment, not about every note of the measure.

### 7. Finishing

Fingers come from the fixed left-hand figures and from `pk finger`, corrected by hand. The pedal comes
from `pk pedal`. The timing is even, with a slight breath at each new section and a slowing ending.

The approved soundtrack followed the dynamics. MIDI strength of the tune: 88 at *mf*, changed by −34 at
*pp*, −24 at *p*, −12 at *mp*, +12 at *f*, +26 at *ff*, and evenly through hairpins. Inner right-hand notes
start from 66 (74 for the lower note of an octave) and take 0.8 of that change; the left hand starts from
66 below C3 and 56 above, and takes 0.75 of it. The added cadence notes are 9 softer. The last chord
fades over 0.85 s.

## Where it can still improve

Most promising first. The player's ear decides: the measurements show what was struck, not what is
beautiful.

- **The sound of `pk generate`.** Its soundtrack is flat compared with the approved one. Making it read
  dynamics, `ornaments` and `lower-led` as described above would help every song.
- **More breathing.** The timing is regular by choice. The source is freer inside the phrases, and a
  little rubato measured from it may be the largest musical gain left.
- **The left hand** could follow the real player more closely. Its patterns repeat a lot, and the source
  varies them. For example, measure 36 may start on D3 rather than E2.
- **Register, where the picture did not decide:** the unreadable measures above, the E4 under measure 62,
  the C4 of measure 9, and the inner note at the start of measure 76. These rest on sound and parallels.
- **Ornaments with weaker proof:** the repeated A of measure 47 and the low D of measure 73. Remove them if
  they disturb.
- **Measures 4, 44 and 81** still die away faster at the end than in the source.
- **Hard spots:** the tremolos of measures 30 and 69 and the jump up to the octave in measure 34 could have
  an easier variant.

## Verification numbers

- Audio similarity with the source (chroma DTW, `pk verify-audio`, `ydp` voice): 0.931, against 0.936
  for the first version. Removing notes lowers it slightly by design. It was measured on a rendering
  that follows the dynamics (see the tooling gaps).
- No key is struck by both hands at once and no finger holds two keys.

Canonical event list SHA-256 (sorted-key compact JSON of `pk events`):
`219b39f5a80ee09dba4573cc3b0c677b64b4fb60a9790586ccb20b0f0da763a0`.

## Tests for this song

The default suite checks its measures, notes, pedal presses and event hash
(`tools/tests/test_score.py`) and its position counter (`tools/tests/test_guide.py`). It has no
full-song test.

## Tooling gaps this song revealed

- `pk transcribe` reports overtones and ringing strings as notes. A filter calibrated on each
  key's natural overtone level would remove most of them.
- `pk score-from-notes` does not produce playable hands, ornaments or a layout from a free live
  performance.
- `pk generate` ignores dynamics, the softer touch of ornaments and slow releases, so its soundtrack is
  more even than the version that was listened to and approved.
