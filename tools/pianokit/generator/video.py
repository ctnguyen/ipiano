"""Falling-note frames and video encoding."""
from dataclasses import dataclass
from functools import cached_property, lru_cache
import math
from pathlib import Path
import subprocess
import tempfile
import unicodedata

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
    title: str = ""
    octave_mark: tuple = (150, 150, 150)

    @property
    def fall_height(self):
        return self.height - self.keyboard_height

    @property
    def hit_top(self):
        return self.fall_height - 3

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
    def digit_ink(self):
        return {f: Image.fromarray(glyph).getbbox() for f, glyph in self.glyphs.items()}

    @cached_property
    def counter_font(self):
        return ImageFont.truetype(self.font, self.counter_size)

    @cached_property
    def backdrop(self):
        fall = self.fall_height
        canvas = np.tile(np.array(self.background, dtype=np.uint8), (fall, self.width, 1))
        if self.title and self.width > 64:
            title = unicodedata.normalize("NFC", self.title)
            for size in range(128, 0, -1):
                glyph = name_glyph(self.font, title, size)
                if not glyph.size:
                    break
                h, w = glyph.shape
                if w <= self.width - 64 and h <= fall * 0.6:
                    paste_mask(canvas, glyph, (self.width - w) // 2, (fall - h) // 2,
                               (36, 36, 36))
                    break
        for pitch, (x0, _, _) in self.geometry.items():
            if pitch % 12 == 0:
                canvas[:, x0:x0 + 1] = 34
        return canvas


DEFAULT_STYLE = Style()
PITCH_NAMES = ("C", "C♯", "D", "D♯", "E", "F", "F♯", "G", "G♯", "A", "A♯", "B")


@dataclass(frozen=True)
class DigitLayout:
    bar_top: bool
    black_inset: int
    white_inset: int

    def key_row(self, style, black):
        return (style.black_height - self.black_inset if black
                else style.keyboard_height - self.white_inset)

    def bar_row(self, top, bottom):
        return top + 13 if self.bar_top else bottom - 13


LEGACY_LAYOUT = DigitLayout(False, 28, 34)
CURRENT_LAYOUT = DigitLayout(True, 44, 39)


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
    paste_mask(canvas, glyph, x0, y0, color)


def paste_mask(canvas, glyph, x0, y0, color=(255, 255, 255)):
    gh, gw = glyph.shape
    region = canvas[y0:y0 + gh, x0:x0 + gw]
    a = (glyph / 255.0)[..., None]
    region[:] = (region * (1 - a) + np.asarray(color) * a).astype(np.uint8)


@lru_cache(maxsize=8)
def name_font(path, size):
    return ImageFont.truetype(path, size)


@lru_cache(maxsize=256)
def name_glyph(path, name, size):
    font = name_font(path, size)
    left, top, right, bottom = font.getbbox(name)
    img = Image.new("L", (right - left, bottom - top))
    ImageDraw.Draw(img).text((-left, -top), name, font=font, fill=255)
    bounds = img.getbbox()
    return np.asarray(img.crop(bounds)) if bounds else np.zeros((0, 0), dtype=np.uint8)


def key_name_glyph(path, name, width):
    for size in (14, 13, 12):
        glyph = name_glyph(path, name, size)
        if glyph.shape[1] <= width:
            return glyph
    return narrow_name_glyph(path, name, width)


@lru_cache(maxsize=256)
def narrow_name_glyph(path, name, width):
    img = Image.fromarray(name_glyph(path, name, 12))
    img = img.resize((width, img.height), Image.Resampling.LANCZOS)
    return np.asarray(img.crop(img.getbbox()))


def intersects(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def draw_bar_names(canvas, bars, style):
    hit_top = style.hit_top
    speed = style.fall_height / style.lookahead
    digit_height = style.glyphs[1].shape[0]
    for i, (body, _, name, start, _) in enumerate(bars):
        if name is None:
            continue
        left, top, right, bottom = body
        foot = min(bottom, hit_top) - 4
        # Project later spans relative to the owner's foot. Round outward to
        # cover both pixel phases without changing font as the bars fall.
        blockers = []
        for other, finger, _, onset, release in bars[i + 1:]:
            if other[0] < right and left < other[2]:
                blockers.append((other[0], math.floor((start - release) * speed),
                                 other[2], math.ceil((start - onset) * speed)))
            if finger and finger[0] < right and left < finger[2]:
                offset = (start - release) * speed
                blockers.append((finger[0], math.floor(offset) + finger[1] - other[1],
                                 finger[2], math.ceil(offset) + finger[3] - other[1]))
        for size in (14, 13, 12):
            glyph = name_glyph(style.font, name, size)
            h, w = glyph.shape
            if w > right - left - 2:
                continue
            x = (left + right - w) // 2
            if any(intersects((x, -4 - h, x + w, -4), rect) for rect in blockers):
                continue
            y = foot - h
            ink = (x, y, x + w, foot)
            if y >= int(top + 13 - digit_height / 2) + digit_height and not any(
                    intersects(ink, other) or (finger and intersects(ink, finger))
                    for other, finger, _, _, _ in bars[i + 1:]):
                paste_mask(canvas, glyph, x, y)
            break


def build_keyboard(pressed, style=DEFAULT_STYLE, layout=None):
    layout = CURRENT_LAYOUT if layout is None else layout
    kb = np.full((style.keyboard_height, style.width, 3), 245, dtype=np.uint8)
    colors = {"R": np.array(style.rh), "L": np.array(style.lh)}
    for m, (x0, x1, blk) in style.geometry.items():
        if blk:
            continue
        if m in pressed:
            kb[:, x0:x1] = colors[pressed[m][0]]
        elif m % 12 == 0:
            # A pale octave mark; the pressed key shows its own labels instead.
            glyph = name_glyph(style.font, f"C{m // 12 - 1}", 12)
            h, w = glyph.shape
            if 0 <= x0 and x1 <= style.width and w <= x1 - x0 - 2:
                paste_mask(kb, glyph, (x0 + x1 - w) // 2 + 1, style.keyboard_height - 9 - h,
                           style.octave_mark)
        kb[:, x1:x1 + 1] = 120
    kb[0:3, :] = 60
    for m, (x0, x1, blk) in style.geometry.items():
        if not blk:
            continue
        col = np.rint(colors[pressed[m][0]] * 0.72).astype(np.uint8) if m in pressed else np.array([25, 25, 28], np.uint8)
        kb[:style.black_height, x0:x1] = col
        kb[style.black_height - 4:style.black_height, x0:x1] = (col * 0.6).astype(np.uint8)
    for m, (_, finger, *names) in pressed.items():
        x0, x1, blk = style.geometry[m]
        name_center = style.black_height - 18 if blk else style.keyboard_height - 16
        cy = layout.key_row(style, blk)
        color = (255, 255, 255) if blk else (10, 10, 10)
        paste_glyph(kb, style.glyphs[finger], (x0 + x1) / 2, cy, color)
        if names and 0 <= x0 < x1 <= style.width:
            width = x1 - x0
            glyph = key_name_glyph(style.font, names[0], width - 2 if width > 2 else width)
            h, w = glyph.shape
            if glyph.size:
                paste_glyph(kb, glyph, (x0 + x1) / 2, name_center + (h % 2) / 2, color)
    return kb


def render_frame(events, frame_index, measure_times=(), pedal_intervals=(), style=DEFAULT_STYLE,
                 legend=True):
    """Return an RGB uint8 frame from canonical, time-sorted events."""
    now = frame_index / style.fps
    fall = style.fall_height
    hit_top = style.hit_top
    look = style.lookahead
    speed = fall / look
    canvas = style.backdrop.copy()
    pressed = {}
    bars = []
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
        pitch = event["p"]
        name = event.get("name", PITCH_NAMES[pitch % 12])
        if t0 <= now <= t0 + d:
            pressed[pitch] = (event["hand"], event["f"], name)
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
        digit = None
        if yb - yt >= 26:
            glyph = style.glyphs[event["f"]]
            cx, cy = (x0 + x1) / 2, CURRENT_LAYOUT.bar_row(yt, yb)
            paste_glyph(canvas, glyph, cx, cy)
            h, w = glyph.shape
            x, y = int(cx - w / 2), int(cy - h / 2)
            if 0 <= x <= style.width - w and 0 <= y <= fall - h:
                l, t, r, b = style.digit_ink[event["f"]]
                digit = (x + l, y + t, x + r, y + b)
        bars.append(((x0 + 2, yt, x1 - 2, yb), digit,
                     name if digit and d * speed >= 44 - 1e-9
                     and (yt > 0 and yb <= hit_top or min(yb, hit_top) - yt >= 44)
                     else None, t0, t0 + d))
    draw_bar_names(canvas, bars, style)
    canvas[hit_top:fall, :] = (154, 96, 94)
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

    score.require_constant_tempo("The counter-splice override")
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
    comment = "pianokit-layout=2"
    if guide:
        comment += f";field-height={guide.style.fall_height}"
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
                        "-c", "copy", "-metadata", f"comment={comment}",
                        "-movflags", "+faststart", str(out_path)], check=True, timeout=120)
