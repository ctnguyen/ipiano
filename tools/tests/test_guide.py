from dataclasses import replace
from fractions import Fraction
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from pianokit.generator.guide import (CURSOR, LANE_HEIGHT, LANE_RIGHT, PEDAL_OFF, PEDAL_ON,
                                      SHEET_WIDTH, Guide, Position, Sheet, page_number_box, system_bounds)
from pianokit.generator.sheet import Column, read_columns
from pianokit.generator.video import DEFAULT_STYLE, render_frame
from pianokit.score import read_score

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = Path(__file__).parent / "data/score.musicxml"


class PositionTests(unittest.TestCase):
    def test_songs_fit_their_grid(self):
        for name, measures, steps, step in (
            ("aline", 83, 1992, Fraction(1, 8)),
            ("nu_nhi_tinh", 66, 2064, Fraction(1, 8)),
            ("happy_birthday", 39, 1716, Fraction(1, 12)),
        ):
            with self.subTest(name=name):
                score = read_score(ROOT / f"songs/{name}/{name}.musicxml")
                position = Position(score, 3.5)
                self.assertEqual(position.step, step)
                self.assertEqual(position.total, steps)
                self.assertIsNone(position.at(0))
                self.assertEqual(position.at(position.start)[3], 1)
                self.assertEqual(position.at(10000)[0], measures)
                self.assertEqual(position.at(10000)[3], steps)

    def test_counter_reaches_each_note_when_it_is_played(self):
        score = read_score(ROOT / "songs/aline/aline.musicxml")
        position = Position(score, 3.5)
        first = {}
        for attack in score.attacks:
            t = attack.event(score.spq, 3.5)["t"]
            first[attack.q] = min(t, first.get(attack.q, t))
        for q, t in zip(position.quarters, position.times):
            self.assertEqual(position.at(t)[3], int(Fraction(q) / position.step) + 1)
            self.assertEqual(t, first[Fraction(q)])

    def test_counter_crosses_the_jazz_tempo_boundary(self):
        score = read_score(ROOT / "songs/happy_birthday/happy_birthday.musicxml")
        position = Position(score, 3.5)
        boundary = position.time(Fraction(61))
        self.assertEqual(position.at(boundary - .001)[0], 18)
        self.assertEqual(position.at(boundary), (19, 1, 24, 733))
        self.assertEqual(position.at(score.events()[178]["t"]), (19, 13, 24, 745))
        self.assertAlmostEqual(position.quarter(position.time(Fraction(63))), 63.0)

    def test_counter_never_goes_back(self):
        for name in ("aline", "nu_nhi_tinh", "happy_birthday"):
            position = Position(read_score(ROOT / f"songs/{name}/{name}.musicxml"), 3.5)
            places = [position.at(i / 60) for i in range(210, 12600)]
            places = [p for p in places if p]
            self.assertEqual(places, sorted(places, key=lambda p: p[3]))
            for measure, inner, steps, _ in places:
                self.assertTrue(1 <= inner <= steps)


class SheetTests(unittest.TestCase):
    def test_columns(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "a.spos"
            path.write_text('<score><elements><element id="0" x="1200" y="2400" sx="0" sy="600" page="1"/>'
                            '</elements><events><event elid="0" position="1500"/></events></score>')
            self.assertEqual(read_columns(path), [Column(1.5, 1, 100, 200, 50)])
            path.write_text("<score/>")
            with self.assertRaises(ValueError):
                read_columns(path)

    def test_columns_straddle_the_pickup_tempo_mark(self):
        score = read_score(ROOT / "songs/happy_birthday/happy_birthday.musicxml")
        position = Position(score, 3.5)
        page = Image.new("RGB", (1200, 900), "white")
        page.paste("black", (100, 200, 1100, 210))
        columns = [Column(t, 0, x, 200, 110)
                   for t, x in [(30.958, 150), (31.000, 250), (31.037, 350)]]
        with patch("pianokit.generator.guide.export_layout", return_value=([page], columns)):
            sheet = Sheet("score.musicxml", position, 1920, [], 40, 1 / 60)
        self.assertEqual(list(sheet.columns), columns)
        for time, quarter, expected in zip(sheet.times,
                                           [Fraction(743, 12), Fraction(62), Fraction(745, 12)],
                                           [34.47468055555556, 34.5, 34.55070987654321]):
            self.assertAlmostEqual(time, expected)
            self.assertAlmostEqual(position.quarter(time), float(quarter))

    def test_system_bounds(self):
        ink = np.zeros(400, int)
        ink[5:15] = 9           # title
        ink[90:160] = 9         # first system, 100-150
        ink[170:180] = 1        # pedal line below it
        ink[230:300] = 9        # second system, 240-290
        self.assertEqual(system_bounds(ink, [100, 240], [150, 290]), [(90, 180), (230, 300)])

    def test_page_number(self):
        ink = np.zeros((500, 1000), bool)
        ink[200:400, 50:950] = True
        self.assertIsNone(page_number_box(ink))
        ink[50:80, 55:75] = True
        self.assertEqual(page_number_box(ink), (slice(50, 80), slice(50, 200)))


class GuideTests(unittest.TestCase):
    def setUp(self):
        self.score = read_score(FIXTURE)
        self.events = self.score.events()
        self.pedals = self.score.pedal_intervals()
        page = Image.new("RGB", (1200, 900), "white")
        page.paste("black", (100, 200, 1100, 210))
        page.paste("black", (100, 300, 1100, 310))
        seconds = [float(q * self.score.spq) for q in sorted({a.q for a in self.score.attacks})]
        columns = [Column(t, 0, 150 + 100 * i, 200, 110) for i, t in enumerate(seconds)]
        self.layout = [page], columns
        self.guide = self.make_guide(self.pedals)

    def make_guide(self, pedals):
        with patch("pianokit.generator.guide.export_layout", return_value=self.layout):
            return Guide(FIXTURE, self.score, self.events, pedals)

    def test_falling_notes_use_remaining_rows(self):
        guide = self.guide
        sheet, style = guide.sheet, guide.style
        self.assertEqual(sheet.height, 2 * round(sheet.legacy_height * 1240 / 1600 / 2))
        scale = 1240 / (1099 + 30 - 70)
        strip, _ = sheet.panel(-1)
        dark = strip[:sheet.height, :, 0] < 128
        rows = np.flatnonzero(dark[:, SHEET_WIDTH // 2])
        columns = np.flatnonzero(dark.any(axis=0))
        np.testing.assert_allclose(rows[-1] - rows[0], 109 * scale, atol=2)
        np.testing.assert_allclose(columns[-1] - columns[0], 999 * scale, atol=2)
        self.assertEqual(sheet.lane_height, 26)
        self.assertEqual(guide.size[1], sheet.legacy_height + 52 + DEFAULT_STYLE.height)
        self.assertEqual(sheet.panel_height + style.fall_height,
                         sheet.legacy_height + 52 + DEFAULT_STYLE.fall_height)
        self.assertAlmostEqual(style.lookahead / style.fall_height,
                               DEFAULT_STYLE.lookahead / DEFAULT_STYLE.fall_height)
        for index in (0, 210, 250, 400):
            frame = guide.frame(index)
            self.assertEqual(frame.shape, (guide.size[1], guide.size[0], 3))
            np.testing.assert_array_equal(frame[-style.height:],
                                          render_frame(self.events, index, style=style, legend=False))

    def test_title_is_centered_in_the_guided_falling_field(self):
        guide = self.make_guide(())
        baseline = guide.frame(0)
        guide.style = replace(guide.style, title="Nữ Nhi Tình")
        titled = guide.frame(0)
        y, _ = np.nonzero(np.any(baseline != titled, axis=2))
        self.assertGreater(y.size, 0)
        center = guide.sheet.panel_height + (guide.style.fall_height - 1) / 2
        self.assertAlmostEqual((y.min() + y.max()) / 2, center, delta=0.5)

    def test_system_transition_and_duplicate_column(self):
        page = Image.new("RGB", (1200, 900), "white")
        for y in (200, 300, 500, 600):
            page.paste("black", (100, y, 1100, y + 10))
        columns = [Column(0, 0, 150, 200, 110), Column(0, 0, 800, 200, 110),
                   Column(float(self.score.spq), 0, 150, 500, 110)]
        with patch("pianokit.generator.guide.export_layout", return_value=([page], columns)):
            position = self.guide.position
            end = position.time(1)
            frame_duration = 1 / DEFAULT_STYLE.fps
            sheet = Sheet(FIXTURE, position, DEFAULT_STYLE.width, self.pedals, end, frame_duration)
        before, after = sheet.times
        self.assertEqual(sheet.columns, tuple(columns[1:]))
        left, first = sheet.panel(sheet.index(after - 0.01))
        right, second = sheet.panel(sheet.index(after))
        self.assertIs(left, sheet.panel(0)[0])
        self.assertNotEqual(first, second)
        self.assertEqual(right.shape, (sheet.height + LANE_HEIGHT, SHEET_WIDTH, 3))
        self.assertEqual(sheet.lane_x(first, after), LANE_RIGHT)
        self.assertEqual(sheet.lane_x(second, before), sheet.column_x(columns[-1], offset=19))
        self.assertEqual(after, end)
        self.assertEqual(sheet.lane_x(second, after), sheet.column_x(columns[-1], offset=19))
        self.assertEqual(sheet.maps[second][0][-1], after + frame_duration)
        self.assertEqual(sheet.lane_x(second, after + frame_duration), LANE_RIGHT)

    def test_table_and_lead_in(self):
        self.assertEqual(self.guide.status(0), (f"–/{self.guide.measures}", "–", "–/" + str(self.guide.position.total),
                                                f"0/{len(self.events)}", "00:00.00"))
        self.assertEqual(self.guide.status(62.35)[-1], "01:02.35")
        self.assertEqual(self.guide.status(1000)[3], f"{len(self.events)}/{len(self.events)}")
        image = self.guide.panel(0)
        self.assertFalse((image == (200, 40, 40)).all(axis=2).any())

    def test_lane_and_cursor_on_lift_and_repress(self):
        sheet = self.guide.sheet
        a, b, c = sheet.times[:3]
        midpoint = (b + c) / 2
        # Include a following column to receive the next lift.
        pages, columns = self.layout
        last = columns[2]
        later = Column(last.seconds + float(self.score.spq), last.page,
                       last.x + 100, last.y, last.height)
        with patch("pianokit.generator.guide.export_layout",
                   return_value=(pages, [*columns[:3], later])):
            up = sheet.end + 10
            guide = Guide(FIXTURE, self.score, self.events, [(a, b), (midpoint, up)])
        sheet = guide.sheet
        self.assertEqual(sheet.column_pedal([(a, b - 0.0027), (midpoint, up)])[:3],
                         (True, False, True))
        self.assertEqual(sheet.column_pedal([(a, b - 0.020), (b, up)])[:3],
                         (False, True, True))
        self.assertEqual(sheet.column_pedal([(a, midpoint), (midpoint + 0.01, up)])[:3],
                         (True, False, True))
        _, system = sheet.panel(0)
        lane_y = sheet.height + 10
        lane_samples = [(int(sheet.lane_x(system, (a + b) / 2)), PEDAL_ON),
                        (int(sheet.lane_x(system, (b + midpoint) / 2)), PEDAL_OFF),
                        (int(sheet.lane_x(system, (3 * midpoint + c) / 4)), PEDAL_ON)]
        regular, oblique = guide.pedal_fonts
        for t, word, colour, font in ((a, "DOWN", PEDAL_ON, regular),
                                      (b, "UP", PEDAL_OFF, oblique),
                                      ((midpoint + c) / 2, "UP", PEDAL_OFF, oblique),
                                      (c, "DOWN", PEDAL_ON, regular)):
            with self.subTest(time=t):
                panel = guide.panel(t)
                column = sheet.columns[sheet.index(t)]
                x = int(sheet.column_x(column, offset=19))
                self.assertEqual(tuple(panel[8, x]), colour)
                playhead = int(sheet.lane_x(system, t))
                self.assertEqual(tuple(panel[lane_y, playhead]), (200, 40, 40))
                for sample, expected in lane_samples:
                    self.assertEqual(tuple(panel[lane_y, sample]), expected)
                expected_word = Image.new("RGB", (100, LANE_HEIGHT), "white")
                ImageDraw.Draw(expected_word).text((14, LANE_HEIGHT - 4), word,
                                                    font=font, fill=colour, anchor="ls")
                # The cursor connector can enter the left margin above the word.
                _, top, _, _ = font.getbbox(word, anchor="ls")
                text_top = LANE_HEIGHT - 4 + top
                np.testing.assert_array_equal(panel[sheet.height + text_top:, :100],
                                              np.asarray(expected_word)[text_top:])

    def test_lift_keeps_exact_or_immediate_next_onset_in_close_columns(self):
        sheet = self.guide.sheet
        sheet.times = (1.000, 1.005, 1.010, 1.025)
        sheet.end = 1.030
        for lift in (1.003, 1.005 - 0.5e-6, 1.005, 1.005 + 0.5e-6):
            with self.subTest(lift=lift):
                self.assertEqual(sheet.column_pedal([(0.9, lift), (1.008, 1.04)]),
                                 (True, False, True, False))

    def test_pedal_word_falls_back_when_oblique_is_missing(self):
        load = ImageFont.truetype

        def without_oblique(path, size):
            if Path(path).name == "DejaVuSans-Oblique.ttf":
                raise OSError("missing oblique face")
            return load(path, size)

        guide = self.make_guide([(3.5, 4.0)])
        with patch.object(ImageFont, "truetype", side_effect=without_oblique):
            panel = guide.panel(0)
        regular, up = guide.pedal_fonts
        self.assertIs(up, regular)
        word = panel[guide.sheet.height:, :100]
        self.assertTrue((word == PEDAL_OFF).all(axis=2).any())

    def test_no_pedal_uses_blue_cursor_and_no_lane(self):
        # Reuse the fixture layout while constructing the pedal-free guide.
        page = Image.new("RGB", (1200, 900), "white")
        page.paste("black", (100, 200, 1100, 310))
        columns = list(self.guide.sheet.columns)
        with patch("pianokit.generator.guide.export_layout", return_value=([page], columns)):
            guide = Guide(FIXTURE, self.score, self.events)
        sheet = guide.sheet
        self.assertEqual(sheet.panel_height, sheet.height)
        strip, system = sheet.panel(0)
        x = int(sheet.lane_x(system, sheet.times[0]))
        self.assertEqual(tuple(strip[8, x]), CURSOR)
        self.assertFalse((guide.panel(sheet.times[0]) == (200, 40, 40)).all(axis=2).any())
