from fractions import Fraction
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

from pianokit.generator.guide import BAR_HEIGHT, Guide, Position, page_number_box, system_bounds
from pianokit.generator.sheet import Column, read_columns
from pianokit.generator.video import render_frame
from pianokit.score import read_score

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = Path(__file__).parent / "data/score.musicxml"


class PositionTests(unittest.TestCase):
    def test_songs_fit_their_grid(self):
        for name, measures, steps, step in (
            ("aline", 83, 1992, Fraction(1, 8)),
            ("nu_nhi_tinh", 66, 2064, Fraction(1, 8)),
            ("happy_birthday", 18, 244, Fraction(1, 4)),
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
        with patch("pianokit.generator.guide.export_layout", return_value=([page], columns)):
            self.guide = Guide(FIXTURE, self.score, self.events, self.pedals)

    def test_falling_notes_are_unchanged(self):
        for index in (0, 210, 250, 400):
            frame = self.guide.frame(index)
            self.assertEqual((frame.shape[1], frame.shape[0]), self.guide.size)
            self.assertEqual(frame.shape[0] % 2, 0)
            np.testing.assert_array_equal(frame[:BAR_HEIGHT], self.guide.bar(index / 60))
            np.testing.assert_array_equal(frame[-600:], render_frame(self.events, index, legend=False))

    def test_highlight_follows_the_notes(self):
        plain = self.guide.sheet.panel(0)
        seen = []
        for t in self.guide.position.times:
            changed = np.flatnonzero((self.guide.sheet.panel(t) != plain).any(axis=(0, 2)))
            seen.append(changed[0])
        self.assertEqual(seen, sorted(set(seen)))

    def test_status_counts_notes(self):
        self.assertEqual(self.guide.status(0)[2], f"Note 0/{len(self.events)}")
        self.assertEqual(self.guide.status(1000)[2], f"Note {len(self.events)}/{len(self.events)}")

    def test_bar_draws_at_every_moment_of_a_press(self):
        self.guide.pedals = [(4.0, 4.05), (4.1, 5.0), (5.1, 9.0)]
        for index in range(0, 600):
            self.assertEqual(self.guide.bar(index / 60).shape, (BAR_HEIGHT, 1600, 3))

    def test_pedal_badge(self):
        def badge(now):
            return tuple(self.guide.bar(now)[10, 780])
        down, up = self.pedals[0]
        self.assertEqual(badge(down), badge((down + up) / 2))
        self.assertNotEqual(badge(down), badge(down - 0.01))
        self.guide.pedals = []
        self.assertEqual(badge(down), tuple(self.guide.bar(0)[BAR_HEIGHT - 1, 0]))
