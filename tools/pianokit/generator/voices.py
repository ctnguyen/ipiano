"""Voices of the generated soundtrack: the computed tone, or recorded grand pianos (SF2 files)."""
from dataclasses import dataclass
import os
from pathlib import Path

from .loudness import key

SAMPLE_RATE = 44100
CHORD = .03                 # seconds; notes of one hand this close are one chord


@dataclass(frozen=True)
class Voice:
    description: str
    sampled: bool = True
    melody_first: bool = False      # melody louder than the accompaniment


VOICES = {
    "ydp": Voice("Yamaha Disklavier Pro grand piano, melody louder than the accompaniment", melody_first=True),
    "salamander": Voice("Yamaha C5 concert grand piano, all notes equally loud"),
    "synth": Voice("computed tone, nothing to install", sampled=False),
}
DEFAULT_VOICE = "ydp"
FOLDER = Path("~/.local/share/pianokit/voices")


class VoiceNotFound(FileNotFoundError):
    """The files or the player of a recorded voice are not installed."""


def find_voice(name):
    """Return the SF2 file of a recorded voice, honoring PIANOKIT_VOICE_<NAME>."""
    variable = f"PIANOKIT_VOICE_{name.upper()}"
    folder = FOLDER.expanduser() / name
    if variable in os.environ:
        found = [Path(os.environ[variable]).expanduser()]
    else:
        found = sorted(folder.rglob("*.sf2"))
    if not found or not found[0].is_file():
        raise VoiceNotFound(f"Cannot find the {name} voice. Install it in {folder} (see Voices in "
                            f"README.md), set {variable} to its .sf2 file, or use --voice synth.")
    return found[0]


def check_voice(name):
    """Fail early, before any slow work, when a voice cannot be used."""
    if not VOICES[name].sampled:
        return
    find_voice(name)
    try:
        import tinysoundfont  # noqa: F401
    except ImportError as error:
        raise VoiceNotFound("Install the player of recorded voices (python3 -m pip install --user "
                            "--no-deps tinysoundfont), or use --voice synth.") from error


def velocity(event, events, melody_first):
    """MIDI strength of a note: the top of the right hand leads, the bass supports."""
    if not melody_first:
        return 80
    if event["hand"] == "R":
        top = max(e["p"] for e in events if e["hand"] == "R" and abs(e["t"] - event["t"]) < CHORD)
        return 88 if event["p"] == top else 68
    return 66 if event["p"] < 48 else 58


def key_actions(events, pedal_intervals, melody_first=False, strengths=None):
    """Timed (seconds, kind, pitch, velocity) actions, "off" before "on" at the same time.

    A key released while the pedal is down sounds until the pedal comes up, or until the
    same key is struck again. The strengths written in the score win over the rule of the voice.
    """
    actions, struck, strengths = [], {}, strengths or {}
    for event in events:
        struck.setdefault(event["p"], []).append(event["t"])
    for event in events:
        end = event["t"] + event["d"]
        for down, up in pedal_intervals:
            if down <= end < up:
                end = up
                break
        again = min((t for t in struck[event["p"]] if t > event["t"]), default=end)
        strength = strengths.get(key(event)) or velocity(event, events, melody_first)
        actions.append((event["t"], "on", event["p"], strength))
        actions.append((min(end, again), "off", event["p"], 0))
    return sorted(actions, key=lambda a: (a[0], a[1] == "on", a[2]))


def render(events, duration, pedal_intervals, path, melody_first, strengths=None):
    """Play the events on one SF2 piano; return stereo samples."""
    import numpy as np
    import tinysoundfont

    synth = tinysoundfont.Synth(gain=-6, samplerate=SAMPLE_RATE)
    font = synth.sfload(str(path))
    synth.program_select(0, font, 0, 0)
    parts, position = [], 0

    def advance(to):
        nonlocal position
        if to > position:
            parts.append(np.frombuffer(bytes(synth.generate(to - position)), np.float32))
            position = to

    for t, kind, pitch, strength in key_actions(events, pedal_intervals, melody_first, strengths):
        advance(round(t * SAMPLE_RATE))
        if kind == "on":
            synth.noteon(0, pitch, strength)
        else:
            synth.noteoff(0, pitch)
    advance(int(np.ceil(duration * SAMPLE_RATE)))
    sound = np.concatenate(parts).reshape(-1, 2)
    peak = np.abs(sound).max(initial=0)
    return sound * (.9 / peak) if peak else sound


def write_voice(name, events, duration, path, pedal_intervals=(), strengths=None):
    voice = VOICES[name]
    if not voice.sampled:
        from .audio import write_audio
        write_audio(events, duration, path, pedal_intervals)
        return
    import soundfile as sf
    sound = render(events, duration, pedal_intervals, find_voice(name), voice.melody_first,
                   strengths if voice.melody_first else None)
    sf.write(path, sound, SAMPLE_RATE)
