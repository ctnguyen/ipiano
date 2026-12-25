"""Panel above the falling notes: position counter and pedal on top, then the running sheet."""
from bisect import bisect_right
from dataclasses import dataclass
from fractions import Fraction
from functools import cached_property, lru_cache
from math import lcm

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .sheet import export_layout
from .video import DEFAULT_STYLE, frame_count, render_frame

BAR_HEIGHT = 52
LANE_SECONDS = 3.0          # pedal look-ahead shown in the lane
PANEL = (24, 24, 30)
TEXT = (236, 236, 240)
FAINT = (150, 150, 160)
PEDAL_ON = (240, 155, 40)
PEDAL_OFF = (62, 62, 72)
CURSOR = np.array([150, 205, 245], np.float64) / 255


class Position:
    """Map video time to the notated position, following the real attacks.

    One step is the largest value that divides every notated attack position, so
    every note starts exactly on a step. Steps count from 1, within the measure and in the song.
    """

    def __init__(self, score, lead_in):
        self.spq = float(score.spq)
        self.offsets = score.measure_offsets
        self.length = score.length
        grid = [a.q for a in score.attacks] + self.offsets + [self.length]
        self.step = Fraction(1, lcm(*(q.denominator for q in grid)))
        self.total = int(self.length / self.step)
        first = {}
        for attack in score.attacks:
            t = attack.event(score.spq, lead_in)["t"]
            first[attack.q] = min(t, first.get(attack.q, t))
        # A note played before an earlier-notated one must not move the clock back.
        self.quarters, self.times = [], []
        for q in sorted(first):
            if not self.times or first[q] > self.times[-1]:
                self.quarters.append(float(q))
                self.times.append(first[q])
        if not self.times:
            self.quarters, self.times = [0.0], [lead_in]
        self.start = self.time(0.0)

    def time(self, q):
        return self._map(q, self.quarters, self.times, self.spq)

    def quarter(self, now):
        return self._map(now, self.times, self.quarters, 1 / self.spq)

    @staticmethod
    def _map(value, xs, ys, slope):
        if value <= xs[0]:
            return ys[0] + (value - xs[0]) * slope
        if value >= xs[-1]:
            return ys[-1] + (value - xs[-1]) * slope
        i = bisect_right(xs, value) - 1
        return ys[i] + (value - xs[i]) * (ys[i + 1] - ys[i]) / (xs[i + 1] - xs[i])

    def at(self, now):
        """Return (measure, step in measure, steps in measure, step in song), or None before the music."""
        if now < self.start:
            return None
        index = min(self.total - 1, max(0, int(self.quarter(now) / float(self.step) + 1e-6)))
        q = index * self.step
        measure = bisect_right(self.offsets, q)
        begin = self.offsets[measure - 1]
        end = self.offsets[measure] if measure < len(self.offsets) else self.length
        return measure, int((q - begin) / self.step) + 1, int((end - begin) / self.step), index + 1


@dataclass(frozen=True)
class System:
    page: int
    y: float
    height: float


def system_bounds(ink, tops, bottoms, gap=36):
    """Row range of each system, from the ink per row and the staff extents of one page.

    Neighbouring systems are separated at the emptiest row between them. A blank band of
    `gap` rows ends a system earlier, which keeps the title and page numbers out.
    """
    def edge(row, stop, step):
        blank, best = 0, row
        for r in range(row, stop, step):
            if ink[r]:
                blank, best = 0, r
            else:
                blank += 1
                if blank >= gap:
                    break
        return best

    cuts = [0]
    for bottom, top in zip(bottoms, tops[1:]):
        middle = (bottom + top) / 2
        cuts.append(min(range(bottom, top), key=lambda r: (ink[r], abs(r - middle))))
    cuts.append(len(ink))
    return [(edge(top, lo - 1, -1), edge(bottom, hi, 1) + 1)
            for top, bottom, lo, hi in zip(tops, bottoms, cuts, cuts[1:])]


def page_number_box(ink, corner=150, gap=8):
    """Rows and columns of a page number: the topmost ink of the page, alone in a corner, or None."""
    rows = np.flatnonzero(ink.any(axis=1))
    columns = np.flatnonzero(ink.any(axis=0))
    if not len(rows):
        return None
    top = int(rows[0])
    left, right = int(columns[0]), int(columns[-1]) + 1
    for side in (slice(left, left + corner), slice(max(0, right - corner), right)):
        filled = ink[top:top + 80, side].any(axis=1)
        height = int(np.argmin(filled)) if not filled.all() else len(filled)
        if 15 <= height <= 60 and not filled[height:height + gap].any():
            return slice(top, top + height), side
    return None


class Sheet:
    """Engraved systems scaled to the video width, with one column per notated position."""

    def __init__(self, song, position, width):
        pages, columns = export_layout(song)
        self.columns = columns
        self.systems = sorted({System(c.page, c.y, c.height) for c in columns},
                              key=lambda s: (s.page, s.y))
        step = float(position.step)         # the file rounds times to milliseconds
        self.times = [position.time(round(c.seconds / position.spq / step) * step) for c in columns]
        ink = [np.array(page.convert("L")) < 200 for page in pages]
        for number in range(1, len(pages)):
            box = page_number_box(ink[number])      # it could be taken for a measure number
            if box:
                ink[number][box] = False
                rows, side = box
                pages[number].paste("white", (side.start, rows.start - 2, side.stop, rows.stop + 2))
        used = np.flatnonzero(np.any([i.any(axis=0) for i in ink], axis=0))
        self.left, right = max(0, int(used[0]) - 30), int(used[-1]) + 30
        self.scale = width / (right - self.left)
        crops = {}
        for number, page in enumerate(pages):
            systems = [s for s in self.systems if s.page == number]
            rows = ink[number].sum(axis=1)
            bounds = system_bounds(rows, [int(s.y) for s in systems],
                                   [int(s.y + s.height) for s in systems])
            for system, (top, bottom) in zip(systems, bounds):
                crops[system] = top, bottom, page
        pad = 14
        tallest = max(bottom - top for top, bottom, _ in crops.values())
        self.height = round(tallest * self.scale) + 2 * pad
        self.height += (self.height + BAR_HEIGHT) % 2
        self.strips = {}
        for system, (top, bottom, page) in crops.items():
            strip = page.crop((self.left, top, right, bottom)).resize(
                (width, max(1, round((bottom - top) * self.scale))), Image.LANCZOS)
            canvas = Image.new("RGB", (width, self.height), "white")
            offset = (self.height - strip.height) // 2
            canvas.paste(strip, (0, offset))
            self.strips[system] = np.asarray(canvas), offset - top * self.scale
        self._panel = lru_cache(maxsize=2)(self._draw)

    def panel(self, now):
        """The system being played, with the current column highlighted."""
        return self._panel(bisect_right(self.times, now + 1e-9) - 1)

    def _draw(self, index):
        column = self.columns[max(index, 0)]
        strip, shift = self.strips[System(column.page, column.y, column.height)]
        if index < 0:
            return strip
        strip = strip.copy()
        x = (column.x - self.left) * self.scale
        x0, x1 = max(0, round(x - 5)), round(x + 38 * self.scale + 5)
        y0 = max(0, round(column.y * self.scale + shift - 44))
        y1 = round((column.y + column.height) * self.scale + shift + 44)
        strip[y0:y1, x0:x1] = (strip[y0:y1, x0:x1] * CURSOR).astype(np.uint8)
        return strip


class Guide:
    """Compose the panel with the falling-note frame below it."""

    def __init__(self, song, score, events, pedals=(), style=DEFAULT_STYLE):
        self.style, self.events, self.pedals = style, events, pedals
        self.position = Position(score, style.lead_in)
        self.sheet = Sheet(song, self.position, style.width)
        self.onsets = sorted(e["t"] for e in events)
        self.measures = len(score.measure_offsets)

    @cached_property
    def font(self):
        return ImageFont.truetype(self.style.font, 24)

    @property
    def size(self):
        return self.style.width, self.sheet.height + BAR_HEIGHT + self.style.height

    def status(self, now):
        """Text fields of the counter: measure, position in the song, notes played."""
        played = bisect_right(self.onsets, now)
        place = self.position.at(now)
        if place is None:
            measure = f"Bar –/{self.measures}"
            step = f"Step –/{self.position.total}"
        else:
            number, inner, steps, index = place
            measure = f"Bar {number}/{self.measures} · {inner}/{steps}"
            step = f"Step {index}/{self.position.total}"
        return measure, step, f"Note {played}/{len(self.onsets)}"

    def bar(self, now):
        width = self.style.width
        image = Image.new("RGB", (width, BAR_HEIGHT), PANEL)
        draw = ImageDraw.Draw(image)
        for x, text in zip((16, 250, 510), self.status(now)):
            draw.text((x, 11), text, font=self.font, fill=TEXT)
        if not self.pedals:
            return np.asarray(image)
        down = any(a <= now < b for a, b in self.pedals)
        draw.rounded_rectangle((760, 6, 1000, BAR_HEIGHT - 7), 8, fill=PEDAL_ON if down else PEDAL_OFF)
        draw.text((880, BAR_HEIGHT // 2), "PEDAL: DOWN" if down else "PEDAL: UP", font=self.font,
                  anchor="mm", fill=(20, 20, 20) if down else TEXT)
        # Lane: what the foot does in the next seconds, moving left to the marker.
        x0, x1 = 1024, width - 16
        scale = (x1 - x0) / LANE_SECONDS
        draw.rectangle((x0, 16, x1, BAR_HEIGHT - 17), fill=(40, 40, 48))
        for a, b in self.pedals:
            if b <= now or a >= now + LANE_SECONDS:
                continue
            left = x0 + (a - now) * scale
            right = min(x1, x0 + (b - now) * scale - 4)
            if right >= max(x0, left):
                draw.rectangle((max(x0, left), 16, right, BAR_HEIGHT - 17),
                           fill=PEDAL_ON)
            if left >= x0:
                draw.rectangle((left, 8, left + 3, BAR_HEIGHT - 9), fill=TEXT)
        draw.rectangle((x0 - 3, 6, x0, BAR_HEIGHT - 7), fill=(230, 90, 85))
        return np.asarray(image)

    def frame(self, index):
        now = index / self.style.fps
        return np.concatenate([self.bar(now), self.sheet.panel(now),
                               render_frame(self.events, index, style=self.style, legend=False)])

    def __len__(self):
        return frame_count(self.events, self.style)
