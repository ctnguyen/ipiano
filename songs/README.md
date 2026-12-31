# Songs: common rules and methods

This document covers what is **common to all songs**. The project, its installation and the `pk`
commands are in the [root README](../README.md). What is particular to one song is in that song's
own README, `<name>/README.md`, and only there. **This file never names a song**, except to link to
one as the worked example of a process.

**Before working on a song, read this file, then the song's own README.** When the two differ, the
song's README wins for that song, because it records decisions made on purpose.

## Keeping this document useful

- **A better method belongs here.** If a change to a method makes songs better in general, update
  this file in the same change: the rule, the reason, and the tool or setting that applies it.
  Then check whether the existing songs should be updated too.
- **An exception belongs in the song.** If a method or choice only suits one song, write it in
  `songs/<name>/README.md` and not here.
- When unsure, start in the song's README. Move the note here once a second song needs it.

## What a song folder holds

`songs/<name>/`, named in lower case with underscores, holds two committed files:

- **`<name>.musicxml`**, the song itself: everything the generator needs except the official title;
- **`README.md`**, the official title and the song's own notes ([contents below](#what-a-songs-readme-records)).

Generated sheets and videos are never stored here (see
[Media files](../README.md#media-files)).

## What the musicxml file must contain

The video shows the sheet, the position, the pedal and the falling notes together, and takes all of
them from this file. Only the title behind the notes comes from the song's README (item 7). A song is
finished only when it has:

1. **Notes:** exact rhythm, two staves (first staff right hand, second staff left hand), each note
   on the staff of the hand that plays it, with a finger number on every note.
2. **Measures, key, time signature and tempo.** The Bar and Step counters of the video are computed
   from them ([how](../README.md#the-guided-panel)). Write tempo changes as numeric MusicXML
   metronome marks or `sound tempo` marks. The pulse changes at the direction's cursor.
   A direction offset moves playback only with `sound="yes"`. An offset inside `sound`
   overrides the direction offset and is measured from the same cursor. If both marks
   occur in one direction, their effective positions and numeric tempos must agree.
   Before the first mark, the default is quarter note = 120.
3. **Pedal marks** for the whole song: `<pedal type="start"/>` and `<pedal type="stop"/>` at every
   press and release, written by [`pk pedal`](#pedal). Only a song really meant to be played without
   pedal has none, and its README says so.
4. **System and page breaks**, since the running sheet shows one system at a time and the
   regenerated sheet must keep the same lines. Increase the MusicXML `system-distance`
   first if strips are crowded. Leave clear vertical space between the lowest
   symbol on one system and the highest symbol on the next. The video cuts at a low-ink row
   between staves and stops searching at a blank band of 36 pixels at 300 dpi. Keep chord labels
   close to their notes and check each strip. Use page breaks between systems when the engraver
   packs them too tightly.
5. **`attack` and `release` attributes** (in divisions) on every note whose performance timing
   differs from the notation. Add each offset to its notated endpoint in quarters before
   converting through the tempo map. A tied duration or an offset that crosses a tempo boundary
   uses the relevant pulse on each side. These attributes move the note in the video and audio,
   not in the sheet. The automatic fingering, pedaling and merge utilities require a constant tempo.
6. **Dynamics**, recommended: the usual marks (*p*, *mf*, *ff*) and hairpins, which show on the sheet and
   set the loudness of the video. For a single note that must differ from its passage, such as a soft
   ornament, use the standard `dynamics` attribute of the note: a percentage of MIDI strength 90, so
   `<note dynamics="50">` is played at 45. It does not show on the sheet.
7. **Official song title** in the first `# Title` heading of the song's UTF-8 `README.md`.
   For `songs/<slug>/<slug>.musicxml`, generation preserves the heading's case, spaces and
   diacritics in the video backdrop and in `<Song Name>_YYYYmmDDThhmmss.pdf` and `.mp4`.
   Both files use the same local generation timestamp, which you can remove afterward.
   Keep the MusicXML title elements in sync for engraving and standalone use. Standalone
   generation uses MusicXML alone. Keep source links and any song-specific fields in
   `<identification><miscellaneous>`.

**Stay within standard MusicXML**, so that other programs can use the file. Anything that changes how
the song looks or sounds is written with a standard element or attribute, never with a metadata field
of our own when a standard way exists. Other programs show or play what they support and skip the rest.

**Write all text in the sheet in standard international notation or English**: section names, technical
terms and notes to the player. Only the song title keeps its own language.

## Methods

These are recommendations that start from established practice. They make a good first version; the
final judge is the player, at the keyboard and by ear.

### Notes

- **Every note must be explained by the music.** Automatic transcription also reports overtones and
  strings that still ring. Suspect a very short note, a note one octave (or octave and fifth) above
  a stronger one, and a repeated note with no new attack in the sound. Compare a suspected overtone
  with the natural overtone level of the same key struck alone.
- **Compare parallel passages.** The same phrase elsewhere in the song shows whether an odd note is
  real.
- **Thin what sounds noisy.** Remove first the notes struck again while they still ring, then octave
  doublings inside thick chords, then clashing seconds. Never remove the melody or the bass. More
  than four notes starting together is a warning sign.
- **Keep the ornaments** that give a performance its character, written as playable notes.

### Hands

- Melody in the right hand, bass and accompaniment in the left, unless the reach decides otherwise.
- One hand spans at most a ninth; roll a wider chord or give a note to the other hand.
- A hand needs time to jump. Shorten a note held by the pedal to free the hand, or move a note to
  the other hand.
- No key is played by both hands at once, and no finger holds two keys.

### Fingering

**Method:** the ergonomic model of Parncutt, Sloboda, Clarke, Raekallio and Desain (1997), "An
ergonomic model of keyboard fingering for melodic fragments", *Music Perception* 14(4), 341–382
([text](https://static.uni-graz.at/fileadmin/_Persoenliche_Webseite/parncutt_richard/Pdfs/PaSlClRaDe97_FingeringModel.pdf)).
The model covers right-hand melodic fragments. `pk finger` extends it to the left hand, to chords
and to whole pieces, and picks the sequence with the lowest total difficulty. The weights are our
own.

1. Keep the thumb and the little finger off black keys where an alternative exists.
2. Keep each pair of fingers within its comfortable span.
3. Pass the thumb under as in scales, landing on a white key if possible.
4. Do not use one finger for two different notes in a row in a smooth passage.
5. Spare the weaker fourth finger slightly.
6. After a rest or a leap wider than the hand, choose freely.

Then review by hand:

- the lowest note of a wide left-hand figure usually takes the little finger, so that the thumb
  stays free for the top;
- give a repeated passage the same fingering each time (the tool does not do this);
- change a finger that feels wrong after a few slow tries, then keep it.

### Pedal

**Method:** legato pedaling, also called syncopated or overlapping pedaling, the standard technique
for connecting harmonies (see Joseph Banowetz, *The Pianist's Guide to Pedaling*, Indiana University
Press, and Yamaha's [introduction to pedaling](https://hub.yamaha.com/music-educators/instruments/piano/piano-pedagogy-pedaling)).
The pedal is **placed by rule from the notes, not copied from what a recording seems to do**:
estimates from audio are noisy, and they miss changes.

1. **Change with the harmony.** The foot goes up exactly when the first note of the new harmony is
   struck, and down again just after.
2. **Catch the bass.** Press while the new bass note is still held, so that it keeps ringing.
3. **Refresh at least once per measure**, even when the harmony stays.
4. **Lift in silence:** when no key is held for more than a beat, and when the last note ends.

`pk pedal` applies these rules: down 0.15 s after the change, sooner if the bass is short. It finds
the harmonies with chord templates over groups of beats, after Pardo and Birmingham (2002),
"Algorithms for Chordal Analysis", *Computer Music Journal*, and prefers changes that arrive with a
new bass at the start or in the middle of a measure. Rules 3 and 4, the times and the weights are
our own.

Then review:

- `pk pedal SONG --chords -o OUT` prints the harmonies: check them against the chords you know;
- listen for mud, mostly low notes and stepwise melodies in the low register, and add a change there;
- half-pedal cannot be marked: treat every mark as a starting point and trust your ear.

Run `pk pedal` again after any change of notes. A pedal mark set by hand is an exception: list it in
the song's README, and adapt `test_songs_use_the_method` in `tools/tests/test_pedaling.py`, which
expects each song's marks to be the ones the tool gives.

### Sheet

- One voice per staff where possible, at the cost of writing notes shorter than they sound: the
  pedal holds them.
- Right-hand fingers above the notes, left-hand fingers below when the space allows it.
- Use 8va or a clef change for long passages far outside the staff.

## Reverse-engineering a new song

1. **Collect material:** `pk download URL [--audio-only]` (to `output/downloads/`),
   `pk extract-audio VIDEO`.
2. **Get the notes** from what is available:
   - a PDF sheet: `pk omr PDF`;
   - a falling-notes video: `pk read-video VIDEO`
     ([other video styles](../README.md#tools-for-making-a-song) need a calibration);
   - audio or a filmed performance: `pk transcribe AUDIO`, then
     `pk score-from-notes EVENTS.json --tempo BPM` (or `--audio AUDIO` to track the beat). This gives
     a draft, not a playable song: follow [From a filmed performance](#from-a-filmed-performance).
3. **Reconcile:** `pk merge SCORE.musicxml EVENTS.json` (or
   `pk reverse --pdf PDF --video VIDEO -o OUT.musicxml`) aligns notation and video. The video decides
   pitch, hand, finger and timing; the PDF decides rhythm, voices, spelling and layout.
4. **Review [notes](#notes) and [hands](#hands)**, correcting in MuseScore
   ([how to keep the timing](#editing-a-song)). `pk compare A B` compares two versions.
5. **Add the [fingering](#fingering):** `pk finger SCORE` fills missing fingers; `--replace`
   refingers everything. Review it.
6. **Add the [pedal](#pedal):** `pk pedal SCORE --chords -o OUT.musicxml`. Review it.
7. **Save** as `songs/<name>/<name>.musicxml` with
   [everything it must contain](#what-the-musicxml-file-must-contain), and write its README.
8. **Generate and check:** `pk generate`, then
   `pk verify-audio SOURCE "output/<name>/<Song Name>_YYYYmmDDThhmmss.mp4"` (`--cut START-END` removes a passage from
   the test audio, `--section START-END` compares one window of both). Similarity with the source is
   a guide, not a goal: false notes can raise it. Then listen to the whole song.
9. **Ask what the song taught:** a better method goes into this file; a tooling gap goes into the
   song's README and, if it is general, into
   [Growing the tooling](../README.md#growing-the-tooling).

## From a filmed performance

For a video of a real player, with no sheet and no falling notes. The aim is an arrangement that is a
pleasure to practise: a clear tune, a comfortable left hand, and the character of the performance.

**Worked example:** [Aline](aline/README.md#where-the-song-file-comes-from) was made this way. Read it
before starting: it gives each step in detail, with the measurements, the tools to write and the mistakes.

1. **Collect** the video, its `pk transcribe` events, and a plainer version of the song to check the tune.
2. **Place the bar lines** on the source, then write down the sections and the harmony.
3. **Write the score again** from that evidence; do not thin the transcription. The right hand is one
   clear line, the left hand a few steady figures with the bass on the first beat.
4. **Let the player listen** to this clean version.
5. **Add the ornaments** that the sound proves, one at a time and softer than the tune.
6. **Read the keys in the picture** to settle octaves and chords. Check the map of the keyboard on
   notes that are certain first.
7. **Repair what sounds cut off**, mostly where the left hand stops at the end of a phrase.
8. **Add** dynamics, breathing, fingering and pedal, and let the player listen again.

**This process is young: it comes from one song.** Whenever another song shows a better way, or a step
that does not hold, update this section in the same change.

## Editing a song

Open the song file in MuseScore 3 to fix notes or fingering. **Saving from MuseScore drops the
`attack`/`release` timing attributes and the metadata fields.** Save to a new file, then restore
them before replacing the song file:

```sh
pk merge EDITED.musicxml --timing-from songs/<name>/<name>.musicxml -o output/edited.musicxml
pk pedal output/edited.musicxml -o output/pedaled.musicxml
```

- The edited notes, rhythm, staves and fingering are kept as edited.
- Metadata is copied from the old file, and timing is copied for every note that has the same
  hand, pitch, notated onset and duration, unique in both files.
- Every timing key that could not be copied (a changed, added or removed note) is listed in
  `output/edited.report.json`. Reconcile those by hand in an XML editor before running `pk pedal`,
  then copy the result over `songs/<name>/<name>.musicxml` and run the tests.

## What a song's README records

- **the arrangement:** title, version, key, time signature, tempo, structure (sections, inserted or
  transposed passages), number of measures and notes;
- **sources:** links to the videos, sheets and recordings used, with SHA-256 hashes of the reference
  files kept locally;
- **settled decisions:** hand splits, fingering choices and anything else decided on purpose, with
  the reason, so that nobody reopens them later;
- **exceptions** to the methods of this file, with the reason;
- **metadata and timing:** what the metadata fields and timing attributes mean for this song;
- **regenerate:** the exact `pk generate` command and the files it writes;
- **where the file comes from:** which tools built it, and every manual correction;
- **verification numbers:** how the regenerated sheet, video and audio compare with the references;
- **tests:** which tests cover the song, its full-song test if it has one (command, duration,
  song-specific corrections), and any tool version an exact reproduction depends on;
- **tooling gaps this song revealed.**
