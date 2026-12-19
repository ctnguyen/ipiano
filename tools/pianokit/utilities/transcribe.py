"""Transcribe piano audio or video to timed note events."""
import json
import subprocess
from pathlib import Path

from ..external import find_program
from ..outputs import analysis_dir, refuse_existing


def load_audio(source, sample_rate):
    import numpy as np
    raw = subprocess.run([find_program("ffmpeg"), "-v", "error", "-i", str(source),
                          "-map", "0:a:0", "-ac", "1", "-ar", str(sample_rate),
                          "-f", "f32le", "-"], capture_output=True,
                         check=True, timeout=300).stdout
    return np.frombuffer(raw, dtype="<f4").copy()


def transcribe(source):
    from piano_transcription_inference import PianoTranscription, sample_rate
    model = PianoTranscription(device="cpu", checkpoint_path=None)
    result = model.transcribe(load_audio(source, sample_rate), None)
    events = [dict(t=round(float(n["onset_time"]), 4),
                   d=round(float(n["offset_time"] - n["onset_time"]), 4),
                   p=int(n["midi_note"]), velocity=int(n["velocity"]), hand=None, f=None)
              for n in result["est_note_events"]]
    return sorted(events, key=lambda n: (n["t"], n["p"]))


def run(args):
    out = Path(args.out or analysis_dir(args.audio) / "events.json")
    refuse_existing([out])
    events = transcribe(args.audio)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("x") as stream:
        json.dump(events, stream, indent=2)
    print(out)
