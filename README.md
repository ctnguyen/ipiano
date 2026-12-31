# Piano learning project

## Context

I teach myself piano by rote: I watch a falling-notes video of a song and read its sheet, and I
practise until I can play it. Videos found online rarely show fingering, and the sheets that do
exist are often a different arrangement. So for each song I collect what I can find (videos,
PDF sheets, recordings) and build my own version: one fingered PDF sheet and one falling-notes
video with a finger number on every note.

This repository keeps that work reusable:

- `songs/` holds one folder per finished song: a MusicXML file with notes, fingering, layout,
  performance timing and metadata, and a README with the official title and the song's own notes (see
  [Documentation](#documentation)).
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

## Documentation

Read in this order; each document covers one level and links to the next:

1. **This README:** the project, its installation, the `pk` commands, how to read the video, tests.
2. **[`songs/README.md`](songs/README.md):** everything common to all songs: what a `.musicxml`
   file must contain, the methods recommended for notes, hands, fingering and pedal, how to
   reverse-engineer a new song, how to edit one, and what its README records. Read it before
   creating or changing any song.
3. **`songs/<name>/README.md`:** what is particular to one song: its arrangement, sources, settled
   decisions, exceptions to the common methods, and verification numbers. **Always read the
   song's own README before touching that song.** Each folder in [`songs/`](songs/) is one song.

Write each fact at one level only: general to songs in `songs/README.md`, particular to one song in
its own README, about the tools here.

## Setup

Python 3.10 or later. From the project root, install the Python dependencies for the current
user (the same lists as `tools/pyproject.toml`):

```sh
# core
python3 -m pip install --user "music21>=9.9,<10" numpy pillow soundfile
# extras: analysis (verify-audio, compare, score-from-notes --audio),
# check (PDF checks of the full-song test), transcribe
python3 -m pip install --user librosa pymupdf scipy
python3 -m pip install --user piano-transcription-inference torch
# player of the recorded pianos (see Voices); --no-deps skips an unused dependency
python3 -m pip install --user --no-deps tinysoundfont
```

System packages:

```sh
sudo apt install ffmpeg fonts-dejavu-core poppler-utils fonts-noto-cjk
```

- **ffmpeg** (with ffprobe) encodes and decodes the videos. Reproducing an earlier video frame
  for frame needs the same x264 build; a song's README records which one when that matters.
- **DejaVu Sans** (`/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf`) draws the digits, the
  counter and the song title in the video. It has no Chinese, Japanese or Korean characters: in a
  title they show as empty boxes behind the falling notes.
- Optional: install `fonts-dejavu-extra` for the oblique pedal **UP** label. The regular face is used when it is absent.
- A **CJK font** (for example Noto Sans CJK) for titles with Chinese characters on
  the engraved sheet. The title in the video does not use it.
- **MuseScore 3** (3.6.2 AppImage) engraves the PDF. On WSL, extract the AppImage instead of
  running it through FUSE: `./MuseScore-3.6.2.AppImage --appimage-extract` creates
  `squashfs-root/`.
- **Audiveris** (5.10.2) reads PDF sheets. Its `.deb` can be unpacked without root:
  `dpkg-deb -x audiveris.deb ~/tools/audiveris-extract`.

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

**YouTube downloads** use yt-dlp 2026.11.23 or later and Deno on `PATH` for YouTube's
JavaScript challenges. With Python 3.11 or later, install or update yt-dlp with
`python3 -m pip install --user -U yt-dlp`.

With Python 3.10, use the [official standalone release](https://github.com/yt-dlp/yt-dlp/releases),
which bundles its own Python. On x86-64 Linux, download the executable and checksum list from
the same release. For example, with 2026.12.12:

```sh
release=https://github.com/yt-dlp/yt-dlp/releases/download/2026.12.12
curl -fLO "$release/yt-dlp_linux" &&
curl -fLO "$release/SHA2-256SUMS" &&
grep ' [ *]yt-dlp_linux$' SHA2-256SUMS | sha256sum -c - &&
mkdir -p ~/.local/bin &&
install -m 755 yt-dlp_linux ~/.local/bin/yt-dlp &&
export PIANOKIT_YT_DLP=~/.local/bin/yt-dlp
```

`pk download` uses yt-dlp's default YouTube clients. To use an optional PO-token provider,
install `bgutil-ytdlp-pot-provider` with `python3 -m pip install --user bgutil-ytdlp-pot-provider`
using the same Python that runs `pk`. Match the plugin's major version to the provider's.
When a provider is configured and the user site-packages directory contains plugins,
`pk` passes its parent directory to yt-dlp so the standalone executable can load them. Configure either:

- Script mode. Clone the [provider repository](https://github.com/Brainicism/bgutil-ytdlp-pot-provider)
  at the matching tag (for example, `1.3.1`). With Node.js 20+ and npm 9+, run
  `npm ci && npx tsc` in its `server/` directory, then pass the absolute path to
  `server/build/generate_once.js` with `--pot-script` or set `PIANOKIT_POT_SCRIPT`.
- Server mode. Start the provider and pass `--pot-server http://127.0.0.1:4416` or set
  `PIANOKIT_POT_SERVER` to its URL.

Nothing is installed from this repository. Commands run from the project root:

```sh
alias pk='PYTHONPATH=tools python3 -m pianokit'
pk -h
pk COMMAND -h
```

### Voices

The soundtrack can be played by several pianos, chosen with `pk generate --voice NAME`:

| `--voice` | Sound | Loudness of the notes | To install |
|---|---|---|---|
| `ydp` (default) | recorded Yamaha Disklavier Pro grand piano | melody louder than the accompaniment | 36 MB download, 113 MB on disk |
| `salamander` | recorded Yamaha C5 concert grand piano | all equal | 296 MB download, 1.2 GB on disk, about 4 GB of memory while generating |
| `synth` | computed tone | all equal | nothing |

A recorded voice needs the `tinysoundfont` package (above) and its sound file. Install only the ones
you want; without `ydp`, pass `--voice synth`.

```sh
VOICES=~/.local/share/pianokit/voices
SITE=https://freepats.zenvoid.org/Piano
mkdir -p "$VOICES/ydp" "$VOICES/salamander"

# ydp
curl -fL "$SITE/YDP-GrandPiano/YDP-GrandPiano-SF2-20160804.tar.bz2" -o /tmp/ydp.tar.bz2
echo "d243dc3e182a60df2a16e92828c1821cf3eb5748b45e2e2bdcfa9cf7af056026  /tmp/ydp.tar.bz2" | sha256sum -c
tar xf /tmp/ydp.tar.bz2 -C "$VOICES/ydp"

# salamander
curl -fL "$SITE/SalamanderGrandPiano/SalamanderGrandPiano-SF2-V3+20200602.tar.xz" -o /tmp/salamander.tar.xz
echo "15edb061d7ba60d58332f72dba8f8ce40988048cc703f935e6320f37d650e213  /tmp/salamander.tar.xz" | sha256sum -c
tar xf /tmp/salamander.tar.xz -C "$VOICES/salamander"
```

`pk` takes the `.sf2` file it finds in `~/.local/share/pianokit/voices/<name>/`. To keep it elsewhere,
set `PIANOKIT_VOICE_YDP` or `PIANOKIT_VOICE_SALAMANDER` to the file.

Both pianos are published by the FreePats project under
[Creative Commons Attribution 3.0](https://creativecommons.org/licenses/by/3.0/). Credit the authors
when sharing a video made with them: Zenph Studios (`ydp`), Alexander Holm (`salamander`).

How a recorded voice plays a song (`tools/pianokit/generator/voices.py`):

- A key released while the pedal is down keeps sounding until the pedal comes up, or until the same
  key is struck again.
- "Melody louder" means: the top note of each right-hand chord is the strongest, other right-hand
  notes are softer, and the left hand is softer still, with its low bass notes a little stronger. This
  is the rule for a song without dynamics.
- A song with dynamics (*p*, *mf*, *ff*, hairpins) is played with them by the "melody louder" voice, and
  a note with its own `dynamics` attribute is played at that loudness
  ([how to write them](songs/README.md#what-the-musicxml-file-must-contain)).
- To add a voice, add its line to `VOICES` in that file and its row to this table.

## Media files

Video, audio, PDF, image and similar files are **never committed automatically**: `.gitignore`
excludes them, together with `output/` and `draft/`. The song's sheet and video are always
regenerated from its MusicXML file. Only the owner commits a media file, and only if it is
really necessary.

## Regenerate

```sh
pk generate songs/<name>/<name>.musicxml
```

This writes `output/<name>/<Song Name>_YYYYmmDDThhmmss.pdf` and `.mp4`. Both
files use the same local generation timestamp. The first level-one heading in the song's
README supplies the name for repository songs. Standalone songs use MusicXML alone, choosing
the work title, movement title, legacy filename metadata or input file stem in that order.
You can remove the timestamp from finished files. What a song file must contain is in
[`songs/README.md`](songs/README.md#what-the-musicxml-file-must-contain).

- `--out DIR` changes the destination. Use `--pdf` or `--video` to request one file.
- **No overwrite:** `generate` refuses to start when any requested target already exists,
  including a repeat invocation in the same second. Older versions stay for comparison; the
  newest one has the latest timestamp.
- `pk events SONG` prints the note list as JSON; `pk preview SONG --frame N …` writes single
  video frames as PNG.
- The soundtrack and score cursor follow standard MusicXML tempo changes. The
  [song format](songs/README.md#what-the-musicxml-file-must-contain) defines the timing
  offsets and the system spacing needed for clean video strips.
- `--plain` (for `generate` and `preview`) leaves out the sheet, counter and pedal panel above the
  falling notes. The panel needs MuseScore, also with `--video`; a plain video does not.
- The PDF is MuseScore's rendering of the unchanged song file. MuseScore engraves pedal marks
  itself.
- `--voice ydp|salamander|synth` chooses the piano of the soundtrack; see [Voices](#voices). In
  every voice, a key released while the pedal is down rings until the pedal comes up.

## Tools for making a song

The process and the methods are in
[`songs/README.md`](songs/README.md#reverse-engineering-a-new-song). The commands:

| Command | Use |
|---|---|
| `pk download`, `pk extract-audio` | get a video or its soundtrack |
| `pk omr` | read a PDF sheet |
| `pk read-video` | read a falling-notes video |
| `pk transcribe`, `pk score-from-notes` | turn audio into notes, then into a draft score |
| `pk merge`, `pk reverse` | reconcile sheet and video; restore timing after an edit |
| `pk finger` | add fingering |
| `pk pedal` | replace the pedal marks by legato pedaling on the harmonies |
| `pk compare`, `pk compare-video`, `pk verify-audio` | compare versions, or a result with its source |

Utilities write to `output/analysis/<input stem>/` by default, never beside their input or in
`songs/`, and never overwrite a file.

- `pk read-video` reads our own style exactly. Another style needs `--generic CALIBRATION.json`
  (keyboard row, MIDI range, two reference key centres, fps, colours) and gives no hand when the
  video uses one colour, and never a finger.
- `pk merge` fails on unresolved items; `--allow-unresolved` writes a draft with a report.
- `pk pedal SONG --chords -o OUT` also prints the harmonies it found, to check them.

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
- **Pedal** is never read from a video. `pk pedal` places it by rule and marks only down or up: no
  half-pedal.
- **Fingering:** `pk finger` does not favour the same fingers when a passage repeats.

## Reading the video

- **Green = right hand, blue = left hand**; notes on black keys use a darker shade.
- Falling notes show the finger number on top and the written note name at the foot when there
  is room. Fingers run from 1 for the thumb to 5 for the little finger. Read any missing fingers
  in the PDF.
- A pressed key lights in its hand's colour and shows both labels, with the finger on top and
  the note name below. The free C keys carry a pale octave mark, from C1 to C8 (C4 is middle C).
- The [guided panel](#the-guided-panel) shows the engraved system on the left and playback
  information on the right. The smaller engraving keeps its proportions and gives falling notes
  more room at the same speed. The keyboard stays in the same position.
- With `--plain`, the top left shows "Nhip m/N" (measure m of N), the "RH LH" legend, and "Ped"
  while the pedal is down.
- The music starts after a 3.5 s lead-in, so that the first note falls from the top. A note
  takes about 2.24 s to fall to the red hit line in a plain video and about 2.90 s in the guided
  Aline video. Guided lookahead depends on the height of the engraved strip.

### The guided panel

| Field | What it shows |
|---|---|
| **Bar** | Current measure and total measures |
| **Beat** | Current step within the measure and the number of steps in that measure |
| **Step** | Current step and total steps in the song |
| **Note** | Notes struck so far and total notes. Each chord note counts, and a tied note counts once. |
| **Time** | Video time in minutes, seconds and hundredths, including the lead-in |

A step is the largest rhythmic unit that fits a whole number of times between all notated
note starts and barlines. With straight 32nd notes as the finest rhythm, a 4/4 measure has
32 steps. The counter follows the timing of the performance.

Under the staff, the pedal lane shows the whole system. Orange means down and gray means up.
The red playhead moves across it from the first note. A lift marks one note column gray for
its duration, even if the pedal goes back down during that column. The pedal word matches
the highlight. Songs without pedal marks show a blue cursor and omit the lane and word.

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
  and frames of the committed songs), the audio synth, the voices and pedal sustain, the video reader on
  lossless fixtures, merge and timing restoration, audio verification, the fingering engine's golden values,
  harmony analysis and pedaling (including that each song's marks are the ones `pk pedal` gives), score building,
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
