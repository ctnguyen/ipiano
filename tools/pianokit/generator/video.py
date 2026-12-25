"""Falling-note frames and video encoding."""
from dataclasses import dataclass
from functools import cached_property
import math
from pathlib import Path
import subprocess
import tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from ..external import find_program


@dataclass(frozen=True)
class Style:
    width: int = 1600
    height: int = 600
    keyboard_height: int = 156
    black_height: int = 96
    fps: int = 60
    lead_in: float = 3.5
    tail: float = 3.0
    rh: tuple = (87, 183, 117)
    lh: tuple = (98, 158, 214)
    background: tuple = (16, 16, 20)
    font: str = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    digit_size: int = 16
    counter_size: int = 21
    low: int = 21
    high: int = 108

    @property
    def fall_height(self):
        return self.height - self.keyboard_height

    @property
    def lookahead(self):
        return self.fall_height / (238 * self.width / 1920)

    @cached_property
    def geometry(self):
        return key_geometry(self)

    @cached_property
    def glyphs(self):
        return digit_glyphs(self.digit_size, self)

    @cached_property
    def counter_font(self):
        return ImageFont.truetype(self.font, self.counter_size)


DEFAULT_STYLE = Style()


def key_geometry(style=DEFAULT_STYLE):
    """Map MIDI pitches to (left, right, black key)."""
    black = (1, 3, 6, 8, 10)
    whites = [m for m in range(style.low, style.high + 1) if m % 12 not in black]
    indices = {m: i for i, m in enumerate(whites)}
    ww = style.width / len(whites)
    geometry = {}
    for m in range(style.low, style.high + 1):
        if m % 12 in black:
            center = (indices[m - 1] + 1) * ww
            bw = ww * 0.62
            geometry[m] = (int(center - bw / 2), int(center + bw / 2), True)
        else:
            x = indices[m] * ww
            geometry[m] = (int(x) + 1, int(x + ww) - 1, False)
    return geometry


def digit_glyphs(size, style=DEFAULT_STYLE):
    font = ImageFont.truetype(style.font, size)
    glyphs = {}
    for digit in "12345":
        bbox = font.getbbox(digit)
        w, h = bbox[2] - bbox[0], bbox[3] - bbox[1]
        img = Image.new("L", (w + 8, h + 8), 0)
        draw = ImageDraw.Draw(img)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                draw.text((4 + dx, 4 - bbox[1] + dy), digit, font=font, fill=135)
        draw.text((4, 4 - bbox[1]), digit, font=font, fill=255)
        glyphs[int(digit)] = np.array(img)
    return glyphs


def paste_glyph(canvas, glyph, cx, cy, color=(255, 255, 255)):
    gh, gw = glyph.shape
    x0, y0 = int(cx - gw / 2), int(cy - gh / 2)
    if x0 < 0 or y0 < 0 or x0 + gw > canvas.shape[1] or y0 + gh > canvas.shape[0]:
        return
    region = canvas[y0:y0 + gh, x0:x0 + gw]
    a = (glyph / 255.0)[..., None]
    region[:] = (region * (1 - a) + np.asarray(color) * a).astype(np.uint8)


def build_keyboard(pressed, style=DEFAULT_STYLE):
    kb = np.full((style.keyboard_height, style.width, 3), 245, dtype=np.uint8)
    colors = {"R": np.array(style.rh), "L": np.array(style.lh)}
    for m, (x0, x1, blk) in style.geometry.items():
        if blk:
            continue
        if m in pressed:
            kb[:, x0:x1] = colors[pressed[m][0]]
        kb[:, x1:x1 + 1] = 120
    kb[0:3, :] = 60
    for m, (x0, x1, blk) in style.geometry.items():
        if not blk:
            continue
        col = np.rint(colors[pressed[m][0]] * 0.72).astype(np.uint8) if m in pressed else np.array([25, 25, 28], np.uint8)
        kb[:style.black_height, x0:x1] = col
        kb[style.black_height - 4:style.black_height, x0:x1] = (col * 0.6).astype(np.uint8)
    for m, (hand, finger) in pressed.items():
        x0, x1, blk = style.geometry[m]
        cy = style.black_height - 28 if blk else style.keyboard_height - 34
        color = (255, 255, 255) if blk else (10, 10, 10)
        paste_glyph(kb, style.glyphs[finger], (x0 + x1) / 2, cy, color)
    return kb


def render_frame(events, frame_index, measure_times=(), pedal_intervals=(), style=DEFAULT_STYLE,
                 legend=True):
    """Return an RGB uint8 frame from canonical, time-sorted events."""
    now = frame_index / style.fps
    fall = style.fall_height
    look = style.lookahead
    canvas = np.tile(np.array(style.background, dtype=np.uint8), (fall, style.width, 1))
    for m, (x0, _, _) in style.geometry.items():
        if m % 12 == 0:
            canvas[:, x0:x0 + 1] = 34
    pressed = {}
    for event in events:
        t0, d = event["t"], event["d"]
        if t0 > now + look:
            break
        if t0 + d < now:
            continue
        x0, x1, blk = style.geometry[event["p"]]
        col = np.array(style.rh if event["hand"] == "R" else style.lh, dtype=np.uint8)
        if blk:
            col = (col * 0.72).astype(np.uint8)
        if t0 <= now <= t0 + d:
            pressed[event["p"]] = (event["hand"], event["f"])
        yb = fall * (1 - (t0 - now) / look)
        yt = fall * (1 - (t0 + d - now) / look)
        yb = int(min(fall, yb))
        yt = int(max(0, yt))
        if yb - yt < 4:
            yt = yb - 4
        if yb <= 0 or yt >= fall:
            continue
        yt = max(0, yt)
        canvas[yt:yb, x0 + 2:x1 - 2] = col
        canvas[yt:min(yt + 1, yb), x0 + 2:x1 - 2] = (col * 0.5).astype(np.uint8)
        canvas[max(yb - 1, yt):yb, x0 + 2:x1 - 2] = (col * 0.5).astype(np.uint8)
        if yb - yt >= 26:
            paste_glyph(canvas, style.glyphs[event["f"]], (x0 + x1) / 2, yb - 13)
    canvas[fall - 3:fall, :] = (154, 96, 94)
    img = Image.fromarray(np.concatenate([canvas, build_keyboard(pressed, style)], axis=0))
    draw = ImageDraw.Draw(img)
    music_time = now - style.lead_in
    if music_time >= 0 and len(measure_times):
        total = len(measure_times)
        measure = max(1, sum(1 for mt in measure_times if mt <= music_time))
        draw.text((16, 12), f"Nhip {measure}/{total}", font=style.counter_font, fill=(150, 150, 160))
    if any(start <= now < end for start, end in pedal_intervals):
        draw.text((180, 12), "Ped", font=style.counter_font, fill=(150, 150, 160))
    if legend:
        draw.text((16, 48), "RH", font=style.counter_font, fill=style.rh)
        draw.text((80, 48), "LH", font=style.counter_font, fill=style.lh)
    return np.asarray(img)


def counter_times(score):
    """Keep the floating-point clock of a score with an inserted passage.

    The optional counter-splice field gives its start and end in quarters.
    The pickup and regular bar lengths are read from the score itself.
    Ordinary scores use their exact musical offsets directly.
    """
    splice = score.metadata.get("counter-splice")
    if splice is None:
        return score.measure_starts

    from fractions import Fraction

    start, end = map(Fraction, splice.split())
    offsets = score.measure_offsets
    inside = [q for q in offsets if start <= q < end]
    if len(inside) < 3 or inside[0] != start or not offsets[0] < start < end <= offsets[-1]:
        raise ValueError("Invalid counter-splice boundaries")
    bar = offsets[1] - offsets[0]
    pickup = inside[1] - start
    step = inside[2] - inside[1]
    if any(q != start + pickup + i * step for i, q in enumerate(inside[1:])):
        raise ValueError("Counter splice requires evenly spaced interior bars")
    bar_seconds = float(bar * score.spq)
    local = [0.0] + [float(pickup * score.spq) + float(step * score.spq) * i
                     for i in range(len(inside) - 1)]
    inserted = local[-1] + float((end - inside[-1]) * score.spq)
    return ([bar_seconds * float(q / bar) for q in offsets if q < start]
            + [float(start * score.spq) + t for t in local]
            + [bar_seconds * float((q - (end - start)) / bar) + inserted
               for q in offsets if q >= end])


def frame_count(events, style=DEFAULT_STYLE):
    end = max((e["t"] + e["d"] for e in events), default=style.lead_in)
    return int((end + style.tail) * style.fps)


def render_video(events, measure_times, pedal_intervals, audio_path, out_path, style=DEFAULT_STYLE,
                 guide=None):
    """Stream frames to the pinned encoder, then remux for fast playback.

    With a guide, its panel (counter, pedal, sheet) is drawn above every falling-note frame.
    """
    width, height = guide.size if guide else (style.width, style.height)
    ffmpeg = find_program("ffmpeg")
    out_path = Path(out_path)
    frames = frame_count(events, style)
    # Round up past the video end to accommodate the audio track timescale.
    audio_duration = (math.ceil(frames * 1000 / style.fps) + 1) / 1000
    with tempfile.TemporaryDirectory(dir=out_path.parent) as directory:
        encoded = Path(directory) / "encoded.mp4"
        cmd = [ffmpeg, "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
               "-s", f"{width}x{height}", "-r", str(style.fps), "-i", "-",
               "-i", str(audio_path), "-c:v", "libx264", "-preset", "veryfast",
               "-crf", "17", "-x264-params", "threads=19:lookahead-threads=4",
               "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
               "-af", f"apad,atrim=duration={audio_duration:.3f}", str(encoded)]
        with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
            try:
                for index in range(frames):
                    frame = (guide.frame(index) if guide else
                             render_frame(events, index, measure_times, pedal_intervals, style))
                    proc.stdin.write(frame.tobytes())
                proc.stdin.close()
                if proc.wait():
                    raise subprocess.CalledProcessError(proc.returncode, cmd)
            except BaseException:
                proc.kill()
                raise
        subprocess.run([ffmpeg, "-v", "error", "-n", "-i", str(encoded),
                        "-c", "copy", "-movflags", "+faststart", str(out_path)], check=True, timeout=120)
