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

- `source-video` and `melody-reference` are the links above.
- **Loudness is written only in standard MusicXML:** the dynamics and hairpins of the sheet, and a
  `dynamics` attribute on 74 single notes that must be softer than their passage: ornaments, the
  octave at the end of measure 61, and the left-hand notes that bridge the cadences.
- Every note has an `attack` and a `release` attribute: the video and audio keep a steady tempo
  that eases into each new section and slows down from measure 81, while the sheet shows a regular 6/8.
- Pedal marks come from `pk pedal`, following the [common method](../README.md#pedal) with no
  exception. The harmony changes in the middle of the measure only in measures 74 and 75.

## Regenerate

```sh
pk generate songs/aline/aline.musicxml
```

This writes `output/aline/Aline_YYYYmmDDThhmmss.pdf` and `.mp4`,
using this README's title and one shared local timestamp. You can remove the timestamp afterward.

## Where the song file comes from

This section tells how the present version was reached, so that the next person can continue from it
instead of starting again. It is also a worked example for other filmed performances. The general
method is in [From a filmed performance](../README.md#from-a-filmed-performance).

The versions, and what the player said after listening:

| Version | What it was | Verdict |
|---|---|---|
| first | thinned transcription, 1049 notes | noisy, the tune is covered |
| A | tune rewritten, one left-hand pattern per section, 900 notes | very clear, but the ornaments that made it attractive are gone |
| B | tune and form of the melody reference, with the register of the source | clean, but academic and even |
| A2 | A with about 20 proved ornaments, 913 notes | much better; a few passages sound slightly cut off |
| A3 | A2 with the cuts repaired and the octaves read from the picture, 927 notes | approved |
| present | A3 with its touch written in standard MusicXML | approved |

**Lesson:** start from A, not from the first version, and add only what is proved.

Three small one-off scripts did the measuring: the **stroke test**, the **key map** and the **cut
finder**. They are not kept, because they were fitted to this video;
[The three scripts](#8-the-three-scripts) says how to write them again.

### 1. From the source to the notes

1. `pk transcribe` on the source gave the raw notes. They hold many false ones: a key's overtones
   reported as keys an octave or more above it, and strings still ringing reported as new strokes.
2. The bar lines were placed on the source, one time per measure, so that every sound has a measure and
   an eighth. In the first version they were an eighth late from measure 58 on, which put the bass at
   the end of the measure before: check that the bass and the new harmony arrive on the first beat.
3. The harmony is regular (verse: two measures each of C, E7, F, G; chorus: one measure each), so each
   passage could be compared with its parallels: verse 1 with verse 2, chorus with chorus.
4. **The first version kept too much.** A thinned transcription was still noisy and hard to play. What
   worked was to stop thinning and write the score again, one line for the tune and one pattern for
   the left hand, using the transcription only as evidence.

### 2. The tune (right hand)

Each doubtful note was measured in the sound with the stroke test. It compares the spectrum before a stroke
with the next 0.1 s, at the first three partials of the key (window of 0.09 s):

| What rises | What it usually means |
|---|---|
| the first partial, by 10 dB or more | the key was struck |
| only the second or third partial | another, lower key was struck |
| nothing | the string still rings from before |

Two keys an octave apart share partials, so this test alone can choose the wrong octave. A short event
above a long note an octave lower is the typical overtone. The picture or a parallel passage has to
decide.

The melody reference was then used to check the phrases, not to replace notes.

### 3. The left hand

It is composed, not transcribed: a few figures of six eighths, bass on the first beat, always the same
fingering. A calm wave (such as C2 G2 C3 E3 C3 G2) for the verses, the same wave an octave higher for
the intro, a denser one for chorus 1, and a low octave followed by a rise for chorus 3. The bass
harmony follows the source; the exact inner notes do not claim to.

### 4. The ornaments

Removing all quick notes made the tune clean but lifeless. They were put back one at a time, each only
if (a) its stroke is proved in the sound, by the order and the moment of the attacks a few hundredths
of a second apart (the stroke test again), and (b) it does not lie over the tune or rub against the left
hand. They are played softer than the next tune note. That softness is what lets them stay without
making noise.

### 5. The passages that sounded cut off

They were searched for with numbers (the cut finder): the level of the last 0.2 s of each measure against
the median of that measure, and every gap of two eighths or more between left-hand strokes. The cause was a left hand
that stopped in the middle of a cadence measure (8, 16, 33, 41, 73, 81, 82). Three soft notes continuing
the arpeggio repaired most of them: measures 8 and 41 ended 9 dB below their median before, 2 dB after.

### 6. Reading the keys in the picture

The camera hardly moves, so one map of the keyboard serves the whole video:

1. Undo the mirror for the frames from 111.700 s until 142.233 s.
2. Count the black-key groups **from the treble end**: the first complete pair beside the cheek block is
   C♯7–D♯7. Counting from anywhere else gave a map several keys off, and wrong conclusions.
3. Fit the tips of the black keys to a projective line (81.75 s is a good reference frame), register
   the other frames to it on the piano case, and draw the key names on the picture (the key map).
4. A pressed white key shows a dark line at its near edge. Look at a few frames around the stroke.
5. Check the map on known notes: E6 at 2.60 s, G5 at 98.10 s, G4 at 17.88 s.

The first map was several keys off and its readings looked consistent, so have the map checked a second
time by someone who did not make it.

The right hand is often readable, the left is mostly hidden behind it. Counted by measure: 15 sure, 56
likely, 12 unreadable (4, 6, 14, 30, 31, 36, 53, 68–72). "Sure" and "likely" are about the key named at
that moment, not about every note of the measure.

### 7. Finishing

Fingers come from the fixed left-hand figures and from `pk finger`, corrected by hand. The pedal comes
from `pk pedal`. The timing is even, with a breath of 0.1–0.2 s into each new section, given back within
two measures, and a slowing ending.

The loudness follows the dynamics of the sheet (`tools/pianokit/generator/loudness.py`), except for the
notes with their own `dynamics` attribute. The last chord is held longer than written, so that it dies
away by itself.

### 8. The three scripts

Each is 40 to 100 lines of Python with `numpy`; `ffmpeg` decodes the media, and the key map also needs
OpenCV. The control values let you check that a new version works.

**Stroke test.** Input: the recording, a time, some key names. Output: which keys were struck.

1. Decode the sound to mono at 44100 Hz.
2. The level of a partial is the highest value, in dB, of the spectrum within ±1.2 % of its frequency
   (key frequency × 1, 2 or 3). Use a Hann window of 4096 samples, padded with zeros to four times that.
3. The rise is the best level of the windows starting 0.01, 0.04 and 0.07 s after the time, minus the
   level of the window starting 0.13 s before it. Print it for partials 1, 2 and 3, and the level of each
   key against the loudest one asked for.
4. For the order of quick notes: windows of 2048 samples every 0.004 s, and for each key the moments
   where its first partial grows most over 0.04 s. Ignore growth under 6 dB.

Control, on the source: at 21.66 s, G♯4 rises by about +31/+23/+21 dB, so it is struck. At 23.06 s, G♯5
rises by only +6/+1/+1, so it is not proved. Between 67.2 and 67.8 s, E4 comes at 67.34, G4 at 67.48 and
C5 at 67.61: a run.

**Key map.** Input: the video and some times. Output: pictures with the names of the white keys.

1. Give every key a place on a line, counted in white keys: 7 × octave + 0 for C, 1 for D … 6 for B. The
   tips of the black keys lie at +0.95 (C♯), 2.08 (D♯), 3.92 (F♯), 5.0 (G♯) and 6.08 (A♯).
2. On one sharp reference frame, enlarge the keyboard and note the pixel of about 14 black-key tips.
3. Fit x = (a·s + b)/(1 + e·s) and y = (c·s + d)/(1 + e·s) by least squares, where s is the place minus 40.
   The shared bottom part is the perspective.
4. For another frame, undo the mirror if needed, match SIFT features taken from a part of the piano that
   does not move, and estimate a shift, turn and zoom with RANSAC. This follows small camera moves.
5. Draw a short line and the name at the middle of every white key (place + 0.5), and enlarge that part
   of the picture. Then read it by eye: a program did not recognize the pressed keys reliably.

Control: the largest error of the fit is 1.5 pixels, and the known notes of step 6 fall on their keys.

**Cut finder.** Input: the song file and its generated video. Output: the measures to check.

1. A measure starts when its left-hand bass is played: `Attack.event()` of `pianokit.score` gives that
   time, with the 3.5 s of lead-in of the video.
2. The drop is the level of the last 0.2 s of the measure minus the median level of its 0.025 s slices.
3. The wait is the longest distance, in eighths, between two left-hand strokes or to the end of the
   measure.
4. Suspect a measure with a drop beyond 6 dB **and** a wait of 3 eighths or more. A drop alone is often
   only a note dying away.

Control: version A2 gave exactly three suspects, measures 8 (−8.6 dB), 41 (−9.4) and 81 (−7.4), each with
a wait of 4 eighths. Compare with the same places in the source, and look at milder cases by hand.

## Where it can still improve

Most promising first. The player's ear decides: the measurements show what was struck, not what is
beautiful.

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
  for the first version. Removing notes lowers it slightly by design.
- No key is struck by both hands at once and no finger holds two keys.

Canonical event list SHA-256 (sorted-key compact JSON of `pk events`):
`e31b1d703c9727de082c5b2936d7f59be21254610906b10228c86888fbd9e7f8`.

## Tests for this song

The default suite checks its measures, notes, pedal presses and event hash
(`tools/tests/test_score.py`) and its position counter (`tools/tests/test_guide.py`). It has no
full-song test.

## Tooling gaps this song revealed

- `pk transcribe` reports overtones and ringing strings as notes. A filter calibrated on each
  key's natural overtone level would remove most of them.
- `pk score-from-notes` does not produce playable hands, ornaments or a layout from a free live
  performance.
