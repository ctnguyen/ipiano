"""Engraving, pedal lane and playback information above the falling notes."""
from bisect import bisect_right
from dataclasses import dataclass, replace
from fractions import Fraction
from functools import cached_property, lru_cache
from itertools import groupby
from math import lcm
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .sheet import export_layout
from .video import DEFAULT_STYLE, frame_count, render_frame

SHEET_WIDTH = 1240
LEGACY_STATUS_HEIGHT = 52
LANE_HEIGHT = 26
LANE_RIGHT = SHEET_WIDTH - 14
PANEL = (42, 43, 52)
TEXT = (236, 236, 240)
FAINT = (150, 154, 168)
PEDAL_ON = (255, 170, 60)
PEDAL_OFF = (176, 180, 190)
CURSOR = (150, 205, 245)


class Position:
    """Map video time to the notated position, following the real attacks.

    One step is the largest value that divides every notated attack position, so
    every note starts exactly on a step. Steps count from 1, within the measure and in the song.
    """

    def __init__(self, score, lead_in):
        self.spq = float(score.spq)
        self.score = score
        self.offsets = score.measure_offsets
        self.length = score.length
        grid = [a.q for a in score.attacks] + self.offsets + [self.length]
        self.step = Fraction(1, lcm(*(q.denominator for q in grid)))
        self.total = int(self.length / self.step)
        first = {}
        for attack in score.attacks:
            t = score.event(attack, lead_in)["t"]
            first[attack.q] = min(t, first.get(attack.q, t))
        # A note played before an earlier-notated one must not move the clock back.
        self.quarters, self.times = [], []
        for q in sorted(first):
            if not self.times or first[q] > self.times[-1]:
                self.quarters.append(q if score.tempo_changes else float(q))
                self.times.append(first[q])
        if not self.times:
            self.quarters, self.times = [0.0], [lead_in]
        self.nominal_times = ([float(score.seconds(q)) for q in self.quarters]
                              if score.tempo_changes else None)
        self.start = self.time(0.0)

    def time(self, q):
        if self.score.tempo_changes:
            return self._map(float(self.score.seconds(q)), self.nominal_times, self.times, 1)
        return self._map(q, self.quarters, self.times, self.spq)

    def quarter(self, now):
        if self.score.tempo_changes:
            seconds = self._map(now, self.times, self.nominal_times, 1)
            return float(self.score.quarter_at(seconds))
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

    def __init__(self, song, position, width, pedals, end, frame_duration):
        pages, columns = export_layout(song)
        self.systems = sorted({System(c.page, c.y, c.height) for c in columns},
                              key=lambda s: (s.page, s.y))
        step = float(position.step)         # the file rounds times to milliseconds
        def time(column):
            quarter = (position.score.quarter_at(column.seconds) if position.score.tempo_changes
                       else column.seconds / position.spq)
            return position.time(round(quarter / step) * step)

        # The cursor and lane both use the last column at a duplicate time.
        ordered = sorted(columns, key=time)
        timed = [(t, list(group)[-1]) for t, group in groupby(ordered, key=time)]
        self.times, self.columns = zip(*timed)
        self.lane_height = LANE_HEIGHT if pedals else 0
        self.end = max(end, self.times[-1])
        ink = [np.array(page.convert("L")) < 200 for page in pages]
        for number in range(1, len(pages)):
            box = page_number_box(ink[number])      # it could be taken for a measure number
            if box:
                ink[number][box] = False
                rows, side = box
                pages[number].paste("white", (side.start, rows.start - 2, side.stop, rows.stop + 2))
        used = np.flatnonzero(np.any([i.any(axis=0) for i in ink], axis=0))
        self.left, right = max(0, int(used[0]) - 30), int(used[-1]) + 30
        self.scale = SHEET_WIDTH / (right - self.left)
        crops = {}
        for number, page in enumerate(pages):
            systems = [s for s in self.systems if s.page == number]
            rows = ink[number].sum(axis=1)
            bounds = system_bounds(rows, [int(s.y) for s in systems],
                                   [int(s.y + s.height) for s in systems])
            for system, (top, bottom) in zip(systems, bounds):
                crops[system] = top, bottom, page
        tallest = max(bottom - top for top, bottom, _ in crops.values())
        legacy_scale = width / (right - self.left)
        self.legacy_height = round(tallest * legacy_scale) + 28
        self.legacy_height += self.legacy_height % 2
        # Match the old canvas proportions at the new width. Only padding absorbs rounding.
        self.height = 2 * round(self.legacy_height * SHEET_WIDTH / width / 2)
        self.panel_height = self.height + self.lane_height
        self.strips = {}
        self.maps = {}
        self.lift_tolerance = frame_duration / 2
        self.down = self.column_pedal(pedals)
        systems = (System(c.page, c.y, c.height) for c in self.columns)
        for system, group in groupby(enumerate(systems), key=lambda pair: pair[1]):
            indices = [i for i, _ in group]
            times = [self.times[i] for i in indices]
            xs = [self.column_x(self.columns[i], offset=19) for i in indices]
            last = indices[-1] + 1
            if last < len(self.times):
                end = self.times[last]
            else:
                # Keep the final column's centre even when playback ends there.
                end = max(self.end, times[-1] + frame_duration)
            times.append(end)
            xs.append(LANE_RIGHT)
            self.maps[system] = times, xs
            top, bottom, page = crops[system]
            strip = page.crop((self.left, top, right, bottom)).resize(
                (SHEET_WIDTH, max(1, round((bottom - top) * self.scale))),
                Image.Resampling.LANCZOS)
            canvas = Image.new("RGB", (SHEET_WIDTH, self.panel_height), "white")
            canvas.paste(strip, (0, (self.height - strip.height) // 2))
            if pedals:
                self.draw_lane(canvas, system, pedals)
            self.strips[system] = np.asarray(canvas)
        self._panel = lru_cache(maxsize=2)(self._draw)

    def column_x(self, column, offset=0):
        return (column.x - self.left + offset) * self.scale

    def lane_x(self, system, now):
        times, xs = self.maps[system]
        return float(np.interp(now, times, xs))

    def draw_lane(self, canvas, system, pedals):
        draw = ImageDraw.Draw(canvas)
        times, xs = self.maps[system]
        y0, y1 = self.height + 3, self.panel_height - 5
        draw.rectangle((xs[0], y0, LANE_RIGHT, y1), fill=PEDAL_OFF)
        for down, up in pedals:
            if up <= times[0] or down >= times[-1]:
                continue
            left, right = (self.lane_x(system, t) for t in (down, up))
            draw.rectangle((left, y0, max(left, right - 1), y1), fill=PEDAL_ON)

    def column_pedal(self, pedals):
        lifts, intervals = set(), []
        for down, up in pedals:
            i = bisect_right(self.times, up) - 1
            if i >= 0 and up - self.times[i] <= 1e-6:
                up = self.times[i]
            elif i + 1 < len(self.times) and self.times[i + 1] - up <= self.lift_tolerance:
                i += 1
                up = self.times[i]
            lifts.add(i)
            intervals.append((down, up))
        return tuple(i not in lifts and any(down < end <= up for down, up in intervals)
                     for i, end in enumerate((*self.times[1:], self.end)))

    def index(self, now):
        return bisect_right(self.times, now + 1e-9) - 1

    def panel(self, index):
        return self._panel(index)

    def _draw(self, index):
        column = self.columns[max(index, 0)]
        system = System(column.page, column.y, column.height)
        strip = self.strips[system]
        if index >= 0:
            colour = CURSOR
            if self.lane_height:
                colour = PEDAL_ON if self.down[index] else PEDAL_OFF
            strip = strip.copy()
            x0 = max(0, round(self.column_x(column) - 4))
            x1 = min(SHEET_WIDTH, round(self.column_x(column, offset=38) + 4))
            strip[8:self.height, x0:x1] = (strip[8:self.height, x0:x1]
                                            * (np.array(colour) / 255)).astype(np.uint8)
            if self.lane_height:
                strip[self.height:self.height + 4, x0:x1 + 1] = colour
        return strip, system


class Guide:
    """Compose the score panel with the falling-note frame below it."""

    def __init__(self, song, score, events, pedals=(), style=DEFAULT_STYLE):
        self.events, self.pedals = events, tuple(pedals)
        self.position = Position(score, style.lead_in)
        end = max((e["t"] + e["d"] for e in events), default=self.position.start)
        end = max(end, self.position.time(float(score.length)))
        self.sheet = Sheet(song, self.position, style.width, self.pedals, end, 1 / style.fps)
        total = style.height + self.sheet.legacy_height + LEGACY_STATUS_HEIGHT
        self.style = replace(style, height=total - self.sheet.panel_height)
        self.onsets = sorted(e["t"] for e in events)
        self.measures = len(score.measure_offsets)

    @cached_property
    def table_font(self):
        return ImageFont.truetype(self.style.font, 28)

    @cached_property
    def pedal_fonts(self):
        oblique = Path(self.style.font).with_name("DejaVuSans-Oblique.ttf")
        regular = ImageFont.truetype(self.style.font, 24)
        try:
            up = ImageFont.truetype(str(oblique), 24)
        except OSError:
            up = regular
        return regular, up

    @property
    def size(self):
        return self.style.width, self.sheet.panel_height + self.style.height

    def status(self, now):
        """Values for Bar, Beat, Step, Note and Time."""
        place = self.position.at(now)
        if place is None:
            bar, beat, step = f"–/{self.measures}", "–", f"–/{self.position.total}"
        else:
            number, inner, steps, index = place
            bar, beat, step = f"{number}/{self.measures}", f"{inner}/{steps}", f"{index}/{self.position.total}"
        played = bisect_right(self.onsets, now)
        cs = round(now * 100)
        return bar, beat, step, f"{played}/{len(self.onsets)}", f"{cs // 6000:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"

    def panel(self, now):
        sheet = self.sheet
        index = sheet.index(now)
        strip, system = sheet.panel(index)
        image = Image.new("RGB", (self.style.width, sheet.panel_height), PANEL)
        image.paste(Image.fromarray(strip), (0, 0))
        draw = ImageDraw.Draw(image)
        last = sheet.panel_height - 4
        if self.pedals:
            down = sheet.down[index] if index >= 0 else any(a <= now < b for a, b in self.pedals)
            regular, oblique = self.pedal_fonts
            draw.text((14, last), "DOWN" if down else "UP", font=regular if down else oblique,
                      fill=PEDAL_ON if down else PEDAL_OFF, anchor="ls")
            if index >= 0:
                x = sheet.lane_x(system, now)
                draw.rectangle((x - 1, sheet.height, x + 2, last + 2), fill=(200, 40, 40))
        font = self.table_font
        first = 14 - font.getbbox("H", anchor="ls")[1]
        spacing = (last - first) / 5
        for row, (label, value) in enumerate(zip(("Bar", "Beat", "Step", "Note", "Time"), self.status(now))):
            y = last - (4 - row) * spacing
            draw.text((SHEET_WIDTH + 28, y), label, font=font, fill=FAINT, anchor="ls")
            draw.text((self.style.width - 28, y), value, font=font, fill=TEXT, anchor="rs")
        return np.asarray(image)

    def frame(self, index):
        return np.concatenate([self.panel(index / self.style.fps),
                               render_frame(self.events, index, style=self.style, legend=False)])

    def __len__(self):
        return frame_count(self.events, self.style)
