"""Uniform additive piano synthesis."""
import math

import numpy as np
import soundfile as sf

SR = 22050


def synth_note(freq, dur, velocity=90):
    n = int(dur * SR)
    if n <= 0:
        return np.zeros(0)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for h, amp in [(1, 1.0), (2, 0.5), (3, 0.25), (4, 0.12), (5, 0.06), (6, 0.03)]:
        f = freq * h
        if f > SR / 2 - 100:
            break
        out += amp * np.sin(2 * np.pi * f * t)
    env = np.exp(-t * 3.5) * (1 - np.exp(-t * 800))
    out *= env * (velocity / 127.0)
    return out


def note_duration(event, pedal_intervals=()):
    release = event["t"] + event["d"]
    for start, end in pedal_intervals:
        if start <= release < end:
            return end - event["t"] + 0.6
    return min(event["d"] + 0.6, 4.0)


def synthesize(events, video_duration, pedal_intervals=()):
    """Mix notes into a mono waveform with sufficient silence for the video."""
    durations = [note_duration(e, pedal_intervals) for e in events]
    length = math.ceil(video_duration * SR)
    for event, duration in zip(events, durations):
        length = max(length, int(event["t"] * SR) + int(duration * SR))
    buf = np.zeros(length)
    for event, duration in zip(events, durations):
        freq = 440.0 * 2 ** ((event["p"] - 69) / 12.0)
        sig = synth_note(freq, duration)
        i = int(event["t"] * SR)
        if i < 0:
            sig = sig[-i:]
            i = 0
        buf[i:i + len(sig)] += sig
    peak = np.max(np.abs(buf), initial=0)
    if peak > 0:
        buf = buf / peak * 0.9
    return buf


def write_audio(events, video_duration, path, pedal_intervals=()):
    sf.write(path, synthesize(events, video_duration, pedal_intervals), SR)
