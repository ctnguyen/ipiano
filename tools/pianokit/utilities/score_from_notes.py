"""Quantize timed events to a two-hand score."""
import json
import math
from fractions import Fraction as F
from pathlib import Path
from statistics import mean

from ..outputs import analysis_dir, refuse_existing
from ..score import read_score
from .finger import finger_score, set_finger

GRID = [F(0), F(1, 4), F(1, 3), F(1, 2), F(2, 3), F(3, 4), F(1)]
DURATIONS = [F(4), F(3), F(2), F(3, 2), F(1), F(3, 4), F(2, 3),
             F(1, 2), F(1, 3), F(1, 4), F(1, 6), F(1, 8)]


def normalize(events):
    def midpoint(value):
        if isinstance(value, list):
            bounds = [v for v in value if v is not None]
            if not bounds:
                raise ValueError("Note has no observable timing bound")
            return mean(bounds)
        return value

    result = []
    for item in events:
        t = midpoint(item.get("t", item.get("onset")))
        d = item.get("d")
        if d is None:
            d = midpoint(item.get("e", item.get("offset"))) - t
        if t is None or not math.isfinite(t) or t < 0 or not math.isfinite(d) or d <= 0:
            raise ValueError("Expected finite nonnegative onset and positive duration")
        pitch = item.get("p", item.get("midi"))
        if not isinstance(pitch, int) or not 21 <= pitch <= 108:
            raise ValueError("Expected a piano MIDI pitch (21–108)")
        if item.get("hand") not in ("L", "R", None) or item.get("f") not in (1, 2, 3, 4, 5, None):
            raise ValueError("Invalid hand or finger")
        result.append(dict(t=t, d=d, p=pitch,
                           hand=item.get("hand"), f=item.get("f"),
                           velocity=item.get("velocity", 80)))
    return sorted(result, key=lambda n: (n["t"], n["p"]))


def split_hands(events):
    centers = {"L": 48., "R": 72.}
    clusters = []
    for item in events:
        if not clusters or item["t"] - clusters[-1][0]["t"] > .05:
            clusters.append([])
        clusters[-1].append(dict(item))
    for cluster in clusters:
        pitches = sorted(n["p"] for n in cluster)
        if pitches[-1] - pitches[0] > 14:
            def merit(k):
                lo, hi = pitches[:k], pitches[k:]
                return (2 * (hi[0] - lo[-1])
                        - .15 * (abs(mean(lo) - centers["L"]) + abs(mean(hi) - centers["R"]))
                        - 50 * (max(0, lo[-1] - lo[0] - 14) + max(0, hi[-1] - hi[0] - 14)))
            k = max(range(1, len(pitches)), key=merit)
            cut = (pitches[k-1] + pitches[k]) / 2
            for n in cluster:
                n["hand"] = n["hand"] or ("L" if n["p"] <= cut else "R")
        else:
            hand = min(centers, key=lambda h: abs(mean(pitches) - centers[h]))
            for n in cluster:
                n["hand"] = n["hand"] or hand
        for hand in centers:
            ps = [n["p"] for n in cluster if n["hand"] == hand]
            if ps:
                centers[hand] = .75 * centers[hand] + .25 * mean(ps)
    return [n for cluster in clusters for n in cluster]


def snap(position):
    whole = math.floor(position)
    return whole + min(GRID, key=lambda f: abs(f - (position - whole)))


def quantize(events, bpm, audio=None):
    if audio:
        import librosa
        import numpy as np
        from .transcribe import load_audio
        y = load_audio(audio, 22050)
        rate, frames = librosa.beat.beat_track(y=y, sr=22050)
        beats = librosa.frames_to_time(frames, sr=22050)
        if len(beats) < 2:
            raise ValueError("Could not track at least two beats")
        bpm = float(np.atleast_1d(rate)[0])
        def position(t):
            i = max(0, min(int(np.searchsorted(beats, t)) - 1, len(beats)-2))
            return i + (t - beats[i]) / (beats[i+1] - beats[i])
    else:
        if bpm is None or bpm <= 0:
            raise ValueError("Provide positive --tempo or --audio")
        def position(t):
            return t * bpm / 60
    notes = [dict(n, off=snap(position(n["t"])),
                  dur=max(F(1, 8), snap(position(n["t"] + n["d"])) - snap(position(n["t"]))))
             for n in events]
    if audio and notes:
        phase = max(range(4), key=lambda p: sum(n["velocity"] * (2 if n["p"] < 60 else 1)
                    for n in notes if n["off"] % 4 == p))
        shift = 4 * max(0, math.ceil((phase - min(n["off"] for n in notes))/4))
        for n in notes:
            n["off"] += shift - phase
    return notes, bpm


def build_score(events, bpm):
    from music21 import stream, note, chord, meter, tempo, clef, articulations
    score = stream.Score()
    end = 4 * max(1, math.ceil(max((n["off"] + n["dur"] for n in events), default=0)/4))
    for hand, clf in (("R", clef.TrebleClef()), ("L", clef.BassClef())):
        part = stream.Part(id=hand)
        part.append(clf)
        part.append(meter.TimeSignature("4/4"))
        if hand == "R":
            part.append(tempo.MetronomeMark(number=bpm))
        groups = {}
        for n in events:
            if n["hand"] == hand:
                groups.setdefault(n["off"], {})[n["p"]] = n
        offsets = sorted(groups)
        for i, off in enumerate(offsets):
            ns = [groups[off][p] for p in sorted(groups[off])]
            gap = offsets[i+1] - off if i+1 < len(offsets) else F(4)
            cap = min(gap, 4 - off % 4, max(n["dur"] for n in ns))
            duration = next((d for d in DURATIONS if d <= cap), cap)
            members = []
            for n in ns:
                el = note.Note(n["p"])
                if n["f"] is not None:
                    el.articulations.append(articulations.Fingering(n["f"]))
                members.append(el)
            el = members[0] if len(members) == 1 else chord.Chord(members)
            el.quarterLength = duration
            part.insert(off, el)
        part.makeMeasures(inPlace=True, refStreamOrTimeRange=[0, end])
        part.makeRests(fillGaps=True, inPlace=True, refStreamOrTimeRange=[0, end])
        score.append(part)
    return score


def run(args):
    import io
    from music21.musicxml.m21ToXml import GeneralObjectExporter
    out = Path(args.out or analysis_dir(args.events) / "score.musicxml")
    refuse_existing([out])
    events = split_hands(normalize(json.loads(Path(args.events).read_text())))
    if not events:
        raise ValueError("No note events")
    notes, bpm = quantize(events, args.tempo, args.audio)
    xml = GeneralObjectExporter(build_score(notes, bpm)).parse()
    score = read_score(io.BytesIO(xml), require_fingering=False)
    known = {(n["off"], n["hand"], n["p"]): n["f"] for n in notes}
    for attack in score.attacks:
        finger = known.get((attack.q, attack.hand, attack.pitch))
        if finger is not None:
            set_finger(attack, finger)
    finger_score(score)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("xb") as stream:
        score.tree.write(stream, encoding="utf-8", xml_declaration=True)
    print(out)
