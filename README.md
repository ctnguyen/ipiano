# Piano learning project

## Context

I teach myself piano by rote: I watch a falling-notes video of a song and read its sheet, and I
practise until I can play it. Videos found online rarely show fingering, and the sheets that do
exist are often a different arrangement. So for each song I collect what I can find (videos,
PDF sheets, recordings) and build my own version: one fingered PDF sheet and one falling-notes
video with a finger number on every note.

This repository keeps that work reusable:

- `songs/` holds one folder per finished song: a MusicXML file, the only input needed to
  regenerate the sheet and the video (notes, fingering, layout, the performance timing the video
  needs and a few metadata fields), and a README with the song's own notes (see
  [Songs](#songs)).
- `tools/` is a self-contained Python project:
  - `tools/pyproject.toml` declares the package, its dependencies and the `pk` command;
  - `tools/pianokit/` is the package, with two halves: the **generator** turns a song file into
    the fingered PDF sheet and the falling-notes MP4; the **utilities** analyse material found
    online: they read a falling-notes video, read a PDF sheet by optical music recognition
    (OMR), reconcile both into a song MusicXML, add fingering, transcribe audio, compare
    versions and verify a result against source audio;
  - `tools/tests/` holds the unit tests, a controlled round-trip test and opt-in full-song
    tests.

Everything else (generated files, downloads, analysis results) goes to `output/`, which is not
committed.

## Songs

Each finished song is a folder in `songs/`, named after the song in lower case with
underscores (`songs/<name>/`). It holds at least two files, both committed:

- **`<name>.musicxml`**, the song itself and the only input of the generator. It carries:
  - the notes, rhythm, voices, two staves (first staff right hand, second staff left hand) and
    a finger number on every note;
  - pedal marks, if the song uses the damper pedal;
  - the layout: system and page breaks, so that the regenerated sheet keeps the same lines;
  - optional `attack`/`release` attributes (in divisions) on notes whose performance timing in
    the video and audio differs from the notation;
  - metadata in `<identification><miscellaneous>`: `output-stem` (the name of the generated
    files), the source links (`source-video` and similar), and any field the generator needs
    for this song.
- **`README.md`**, the song's own notes. Recommended content:
  - **the arrangement:** title, which version or arrangement, key, time signature, tempo,
    structure (sections, inserted or transposed passages), number of measures and notes;
  - **sources:** links to the videos, sheets and recordings used, with SHA-256 hashes of the
    reference files kept locally;
  - **settled decisions:** hand splits, fingering choices and anything else decided on purpose,
    with the reason, so that nobody reopens them later;
  - **metadata and timing:** what the metadata fields and timing attributes in the file mean
    for this song;
  - **regenerate:** the exact `pk generate` command and the files it writes;
  - **where the file comes from:** which tools built it, and every manual correction;
  - **verification numbers:** how the regenerated sheet, video and audio compare with the
    references;
  - **tests:** which tests cover the song, its full-song test if it has one (command, duration,
    song-specific corrections), and any tool version an exact reproduction depends on;
  - **tooling gaps this song revealed** (see [Growing the tooling](#growing-the-tooling)).

Generated sheets and videos are never stored in the song folder (see
[Media files](#media-files)).

## Setup

Python 3.10 or later. From the project root, install the Python dependencies for the current
user (the same lists as `tools/pyproject.toml`):

```sh
# core
python3 -m pip install --user "music21>=9.9,<10" numpy pillow soundfile
# extras: analysis (verify-audio, compare, score-from-notes --audio),
# check (PDF checks of the full-song test), transcribe, download
python3 -m pip install --user librosa pymupdf scipy
python3 -m pip install --user piano-transcription-inference torch
python3 -m pip install --user yt-dlp bgutil-ytdlp-pot-provider
```

System packages:

```sh
sudo apt install ffmpeg fonts-dejavu-core poppler-utils fonts-noto-cjk
```

- **ffmpeg** (with ffprobe) encodes and decodes the videos. Reproducing an earlier video frame
  for frame needs the same x264 build; a song's README records which one when that matters.
- **DejaVu Sans** (`/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf`) draws the digits and the
  counter in the video.
- A **CJK font** (for example Noto Sans CJK) for titles with Chinese characters.
- **MuseScore 3** (3.6.2 AppImage) engraves the PDF. On WSL, extract the AppImage instead of
  running it through FUSE: `./MuseScore-3.6.2.AppImage --appimage-extract` creates
  `squashfs-root/`.
- **Audiveris** (5.10.2) reads PDF sheets. Its `.deb` can be unpacked without root:
  `dpkg-deb -x audiveris.deb ~/tools/audiveris-extract`.
- **YouTube downloads** need a PO token: the `bgutil-ytdlp-pot-provider` plugin (pip, above) plus
  one provider, either
  - script mode: clone the provider repository, run `npm install` and the build in `server/`,
    then `export PIANOKIT_POT_SCRIPT=…/server/build/generate_once.js`; or
  - a running provider server: `export PIANOKIT_POT_SERVER=http://127.0.0.1:4416` (the default
    when neither is set).

Programs are found on `PATH` (MuseScore as `mscore3`, `musescore3` or `mscore`; Audiveris as
`audiveris` or `Audiveris`; `ffmpeg`, `ffprobe`, `yt-dlp`). A program that is not on `PATH`
gets a symlink or an environment variable, which takes precedence over `PATH`:

```sh
ln -s ~/tools/squashfs-root/AppRun ~/.local/bin/mscore3
ln -s ~/tools/audiveris-extract/opt/audiveris/bin/Audiveris ~/.local/bin/audiveris
# or
export PIANOKIT_MUSESCORE=~/tools/squashfs-root/AppRun
export PIANOKIT_AUDIVERIS=~/tools/audiveris-extract/opt/audiveris/bin/Audiveris
```

The variables are `PIANOKIT_MUSESCORE`, `PIANOKIT_AUDIVERIS`, `PIANOKIT_FFMPEG`,
`PIANOKIT_FFPROBE` and `PIANOKIT_YT_DLP`. A missing program stops the command with a message
naming what to install. MuseScore needs a display; on WSL, WSLg sets `DISPLAY`.

Nothing is installed from this repository. Commands run from the project root:

```sh
alias pk='PYTHONPATH=tools python3 -m pianokit'
pk -h
pk COMMAND -h
```

## Media files

Video, audio, PDF, image and similar files are **never committed automatically**: `.gitignore`
excludes them, together with `output/` and `draft/`. The song's sheet and video are always
regenerated from its MusicXML file. Only the owner commits a media file, and only if it is
really necessary.

## Regenerate

```sh
pk generate songs/<name>/<name>.musicxml
```

This writes `output/<name>/<output-stem>_YYYYMMDD.pdf` and `.mp4`, dated today (each song's
README gives its exact command).

- `--date YYYYMMDD` sets the date, `--out DIR` the folder, `--pdf` or `--video` only one of the
  two.
- **No overwrite:** `generate` refuses to start when any requested file already exists. Every
  change gives new files with a new date; older versions stay for comparison, and the newest
  version is the one with the largest date.
- `pk events SONG` prints the note list as JSON; `pk preview SONG --frame N …` writes single
  video frames as PNG.
- The PDF is MuseScore's rendering of the unchanged song file. MuseScore engraves pedal marks
  itself.
- The audio is a simple additive piano synth over every note. A song with pedal marks gets
  sustain: a key released while the pedal is down rings until the pedal comes up.

## Editing a song

Open the song file in MuseScore 3 to fix notes or fingering. **Saving from MuseScore drops the
`attack`/`release` timing attributes and the metadata fields.** Save to a new file, then restore
them before replacing the song file:

```sh
pk merge EDITED.musicxml --timing-from songs/<name>/<name>.musicxml -o output/edited.musicxml
```

- The edited notes, rhythm, staves and fingering are kept as edited.
- Metadata is copied from the old file, and timing is copied for every note that has the same
  hand, pitch, notated onset and duration, unique in both files.
- Every timing key that could not be copied (a changed, added or removed note) is listed in
  `output/edited.report.json`. Reconcile those by hand in an XML editor, then copy the result
  over `songs/<name>/<name>.musicxml` and run the tests.

## Workflow for a new song

1. **Collect material:** `pk download URL [--audio-only]` (to `output/downloads/`),
   `pk extract-audio VIDEO`.
2. **Get the notes** from what is available:
   - a PDF sheet: `pk omr PDF`;
   - a falling-notes video: `pk read-video VIDEO`. Our own style is read exactly; another style
     needs `--generic CALIBRATION.json` (keyboard row, MIDI range, two reference key centres,
     fps, colours) and gives no hand when the video uses one colour, and never a finger;
   - audio or a performer video: `pk transcribe AUDIO`, then
     `pk score-from-notes EVENTS.json --tempo BPM` (or `--audio AUDIO` to track the beat).
3. **Reconcile and finish:** `pk merge SCORE.musicxml EVENTS.json` (or
   `pk reverse --pdf PDF --video VIDEO -o OUT.musicxml`) aligns notation and video: the video
   decides pitch, hand, finger and timing, the PDF decides rhythm, voices, spelling and layout.
   Unresolved items fail the merge; `--allow-unresolved` writes a draft with a report. Then
   `pk finger SCORE` (fills missing fingers; `--replace` refingers all),
   `pk compare A B` to compare two versions, correct in MuseScore, and restore timing with
   `merge --timing-from`.
4. **Save** as `songs/<name>/<name>.musicxml` (with an `output-stem` metadata field), write
   `songs/<name>/README.md` (see [Songs](#songs)), run `pk generate`, and check the result against the source audio:
   `pk verify-audio SOURCE output/<name>/<stem>_<date>.mp4` (`--cut START-END` removes a passage
   from the test audio, `--section START-END` compares one window of both).
5. **Answer the closing question: What tooling gap did this song reveal?** Record the answer in
   the song's README.

Utilities write to `output/analysis/<input stem>/` by default, never beside their input or in
`songs/`, and never overwrite a file.

## Growing the tooling

Future songs will bring inputs the current utilities cannot fully analyse: another video style,
a scanned sheet, ornaments, pedal, more than two staves. Whenever work on a song reveals a gap,
a recurring manual fix or a tool that could do better, propose adding or improving a utility,
with a test, in preference to a one-off workaround. Corrections made by hand during a song are
listed in that song's README, so that the next improvement can remove them.

Known gaps so far (details in the song READMEs):

- **OMR:** Audiveris misses whole-note chords at the end of a piece, tempo marks, fast
  multi-voice runs and some tied chords, and mis-splits irregular measures; it exports no
  fingering, so fingering comes from the video or the PDF text. The manual corrections listed
  in the song READMEs are the concrete targets.
- **Merge:** a raw OMR with wrong measure lengths stops the alignment with an ambiguity report
  rather than proposing corrections.
- **Generic video reading:** only calibrated, flat, single-row scans; no reliable reading of
  arbitrary third-party videos.
- **Pedal** is never read from a video; it reaches a song only through the notation.

## Reading the video

- **Green = right hand, blue = left hand**; notes on black keys use a darker shade. The legend
  "RH LH" is at the top left.
- The number on a falling note is the finger: 1 thumb, 2 index, 3 middle, 4 ring, 5 little.
  Notes shorter than about 0.13 s have no room for it; read those fingers in the PDF.
- A pressed key lights in its hand's colour and shows the finger.
- Top left: **"Nhip m/N"** is the current measure out of N, matching the measure numbers of the PDF.
  **"Ped"** appears next to it while the damper pedal is down (only in songs with pedal marks).
- The music starts after a 3.5 s lead-in, so that the first note falls from the top. A note
  takes about 2.24 s to fall to the red hit line above the keyboard.

## Tests

Run the tests from the `tools/` folder:

```sh
cd tools
python3 -m unittest discover -s tests -t .
```

The default suite (`unittest`; `pytest` is not used) runs in about 75 seconds. It needs no older files
and no reference media:

- the score model (onsets, ties, pedal intervals, timing attributes, and for each committed
  song its measure count, events and event hash), frame hashes of the video renderer (fixtures
  and frames of the committed songs), the audio synth and pedal sustain, the video reader on
  lossless fixtures, merge and timing restoration, audio verification, the fingering engine's golden values, score building,
  transcription with a mocked model, and the external command lines;
- `test_roundtrip_fixture.py`, a **controlled round trip** on a hand-written 4-measure fixture
  (`tools/tests/data/roundtrip.musicxml`: two hands, a tied chord, a repeated pitch, the same pitch in
  both hands, a note with `attack`/`release`, a system break, fingering on every note): generate
  the PDF and MP4, run `reverse`, and compare rhythm, hands, fingering, measures, breaks and the
  recovered note times. It needs MuseScore, Audiveris and ffmpeg and skips with a message
  without them. Its files (and those of the full-song tests) are kept for diagnosis in
  `output/tests/roundtrip-*/` at the repository root.

**Full-song tests** are opt-in and live in `tools/tests/integration/`, outside the default suite. One
runs a committed song through the whole loop: generate its PDF and MP4, read them back (`omr`,
`read-video`, `merge`), and require every note event, the notation and the PDF's noteheads,
finger digits, systems and pages to match, with zero unresolved items. They need the `check`
extra (`pymupdf`, `scipy`). A song's README says whether it has one, how to run it, how long it
takes and which song-specific corrections it applies:

```sh
cd tools
python3 -m unittest tests.integration.<module>
```

What the tests prove: the generator and the reverse step are consistent with each other, so
what the generator writes, the tools read back. What they do not prove:

- how well the generic mode reads third-party videos (check those against the source audio
  with `verify-audio`);
- OMR quality: the PDF leg depends on Audiveris, and a full-song test may need corrections
  listed for its song;
- full automation: a song may still need manual corrections (listed in its README), so the
  reverse step is not yet fully automatic.

If `librosa` cannot write its cache in a restricted environment, set `NUMBA_CACHE_DIR` to a
writable folder, for example `NUMBA_CACHE_DIR=../output/numba` when running from `tools/`.
