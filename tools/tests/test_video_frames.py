from dataclasses import replace
import hashlib
from pathlib import Path
import unicodedata
import unittest
from unittest.mock import patch

import numpy as np

from pianokit.generator import video
from pianokit.generator.video import counter_times, render_frame
from pianokit.score import read_score


class VideoFrameTests(unittest.TestCase):
    def setUp(self):
        self.score = read_score(Path(__file__).parent / "data/score.musicxml")
        self.events = self.score.video_events()

    def test_frame_hashes(self):
        hashes = {
            0: "82f85fdb511841883309b2052bcc8bf3409f6fdfe5e9a44d706465a979145251",
            100: "9fcda2717b4b83a247b30ed6158e4323470aea6a098de0136097a7b696ec0413",
            210: "35ca8b4171082e4561f59f3bb51850442882b074fe033f4617df45984ef49254",
            250: "f3130785e5309aef176241b7912e82b5eedf235f406b915dd13e3e4f486bdb44",
            400: "53d569d31b03f7456cdee40c4fb4660ce268d9f5eac29603aae2b93070c6496b",
        }
        for index, expected in hashes.items():
            with self.subTest(index=index):
                frame = render_frame(self.events, index, self.score.measure_starts)
                self.assertEqual(frame.shape, (600, 1600, 3))
                self.assertEqual(hashlib.sha256(frame.tobytes()).hexdigest(), expected)

    def test_title_ink_centering_fit_and_combining_marks(self):
        base = video.DEFAULT_STYLE
        title = "Nữ Nhi Tình"
        normal = replace(base, title=title)
        decomposed = replace(base, title=unicodedata.normalize("NFD", title))
        np.testing.assert_array_equal(normal.backdrop, decomposed.backdrop)
        for style in (normal, replace(base, title=(title + " ") * 4 + "Happy Birthday")):
            with self.subTest(title=style.title):
                y, x = np.nonzero(np.any(style.backdrop != base.backdrop, axis=2))
                self.assertGreater(y.size, 0)
                self.assertLessEqual(abs(x.min() + x.max() - (style.width - 1)), 1)
                self.assertLessEqual(abs(y.min() + y.max() - (style.fall_height - 1)), 1)
                self.assertGreaterEqual(x.min(), 32)
                self.assertLess(x.max(), style.width - 32)
                self.assertGreaterEqual(y.min(), int(style.fall_height * 0.2))
                self.assertLess(y.max(), style.fall_height * 0.8)

    def test_opaque_bar_covers_title_and_backdrop_is_cached(self):
        base = video.DEFAULT_STYLE
        style = replace(base, title="Nữ Nhi Tình")
        event = dict(t=0.6, d=1, p=67, hand="R", f=3)
        backdrop = style.backdrop
        untitled = render_frame([event], 0, style=base)
        titled = render_frame([event], 0, style=style)
        left, right, _ = style.geometry[event["p"]]
        ys, xs = slice(140, 310), slice(left + 2, right - 2)
        self.assertTrue(np.any(backdrop[ys, xs] != base.backdrop[ys, xs]))
        np.testing.assert_array_equal(titled[ys, xs], untitled[ys, xs])
        self.assertIs(style.backdrop, backdrop)
        self.assertIsNot(render_frame([event], 1, style=style), backdrop)

    def test_pedal_indicator(self):
        for index in (219, 222, 257, 258, 305, 306, 330, 402, 403):
            with self.subTest(index=index):
                pedals = self.score.pedal_intervals()
                plain = render_frame(self.events, index, self.score.measure_starts)
                pedal = render_frame(self.events, index, self.score.measure_starts, pedals)
                active = any(a <= index / 60 < b for a, b in pedals)
                self.assertEqual(not np.array_equal(plain, pedal), active)
                np.testing.assert_array_equal(plain[:, :180], pedal[:, :180])
                np.testing.assert_array_equal(plain[40:], pedal[40:])

    def test_bar_height_and_top_clipping(self):
        style = video.DEFAULT_STYLE
        fall = style.fall_height
        left, right, _ = style.geometry[70]
        for height, bottom, digit, name in (
                (25, 300, False, False), (26, 300, True, False),
                (43, 300, True, False), (44, 300, True, True),
                (80, 60, True, True)):
            with self.subTest(height=height, bottom=bottom):
                event = dict(t=style.lookahead * (1 - (bottom + 0.5) / fall),
                             d=style.lookahead * height / fall, p=70, hand="R", f=3,
                             name="B♭")
                frame = render_frame([event], 0)
                with patch.object(video, "draw_bar_names"):
                    baseline = render_frame([event], 0)
                changed = np.any(frame != baseline, axis=2)
                self.assertEqual(changed.any(), name)
                if name:
                    rows, cols = np.nonzero(changed)
                    self.assertEqual(rows.max(), bottom - 5)
                    self.assertGreaterEqual(rows.min(), max(0, bottom - height) + 22)
                    self.assertGreaterEqual(cols.min(), left + 3)
                    self.assertLess(cols.max(), right - 3)
                center = (left + right) // 2
                digit_crop = frame[max(0, bottom - height) + 4:max(0, bottom - height) + 22,
                                   center - 6:center + 6]
                self.assertEqual((digit_crop[:, :, 0] > 150).any(), digit)

    def test_competing_bars_protect_body_and_digit(self):
        style = video.DEFAULT_STYLE
        speed = style.fall_height / style.lookahead
        owner = ((100, 50, 115, 120), None, "B♭", 0, 70 / speed)
        l, t, r, b = style.digit_ink[1]
        for body, raster_x, shows in (
                ((110, 100, 125, 119), None, False),
                ((115, 100, 130, 119), 111, True),
                ((115, 100, 130, 119), 106, False)):
            with self.subTest(body=body, raster_x=raster_x):
                finger = (raster_x + l, 103 + t, raster_x + r, 103 + b) if raster_x else None
                other = (body, finger, None, (120 - body[3]) / speed, (120 - body[1]) / speed)
                canvas = np.zeros((style.fall_height, style.width, 3), np.uint8)
                video.draw_bar_names(canvas, [owner, other], style)
                self.assertEqual(canvas.any(), shows)

    def test_bar_names_are_stable_across_rounding_phases(self):
        style = video.DEFAULT_STYLE
        fall, look = style.fall_height, style.lookahead
        short = dict(t=3.5, d=43.5 * look / fall, p=70, hand="R", f=2)
        chord = [dict(t=3.5, d=0.6, p=63, hand="R", f=2, name="E♭"),
                 dict(t=3.7, d=0.331932773, p=64, hand="R", f=1)]
        for events, indices, shows in (([short], range(90, 95), False),
                                        (chord, range(120, 145), True)):
            first = events[0]
            left, right, _ = style.geometry[first["p"]]
            reference = None
            for index in indices:
                with self.subTest(index=index):
                    frame = render_frame(events, index)
                    with patch.object(video, "draw_bar_names"):
                        bare = render_frame(events, index)
                    foot = int(fall * (1 - (first["t"] - index / style.fps) / look))
                    area = np.s_[foot - 17:foot - 4, left + 2:right - 2]
                    ink = np.any(frame[area] != bare[area], axis=2)
                    self.assertEqual(ink.any(), shows)
                    if reference is None:
                        reference = ink
                    np.testing.assert_array_equal(ink, reference)

    def test_midi_only_names_and_narrow_keyboard(self):
        event = dict(t=3.5, d=0.6, p=70, hand="R", f=2)
        midi = render_frame([event], 210)
        sharp = render_frame([dict(event, name="A♯")], 210)
        flat = render_frame([dict(event, name="B♭")], 210)
        fall = video.DEFAULT_STYLE.fall_height
        np.testing.assert_array_equal(midi, sharp)
        self.assertFalse(np.array_equal(midi[:fall], flat[:fall]))
        self.assertFalse(np.array_equal(midi[fall:], flat[fall:]))
        narrow = render_frame([event], 210, style=video.Style(width=200))
        self.assertEqual(narrow.shape, (600, 200, 3))

    def test_digits_fit_shorter_keys(self):
        style = video.Style(keyboard_height=130, black_height=72)
        for pitch in (60, 61):
            with self.subTest(pitch=pitch):
                left, right, black = style.geometry[pitch]
                height = style.black_height if black else style.keyboard_height
                bare = video.build_keyboard({pitch: ("R", 2)}, style)
                with patch.object(video, "paste_glyph"):
                    background = video.build_keyboard({pitch: ("R", 2)}, style)
                rows, cols = np.nonzero(np.any(bare != background, axis=2))
                self.assertGreater(len(rows), 0)
                self.assertLess(rows.max(), height)

                labeled = video.build_keyboard({pitch: ("R", 2, "C")}, style)
                name_rows = np.nonzero(np.any(labeled != bare, axis=2))[0]
                self.assertGreater(name_rows.min(), rows.max())
                self.assertLess(name_rows.max(), height)
                self.assertGreaterEqual(cols.min(), left)
                self.assertLess(cols.max(), right)

    def test_octave_marks_only_on_free_c_keys(self):
        style = video.DEFAULT_STYLE
        for pressed in ({}, {60: ("R", 1, "C"), 62: ("L", 2, "D")}):
            with self.subTest(pressed=pressed):
                marked = video.build_keyboard(pressed)
                rows, cols = np.nonzero(np.any(
                    marked != video.build_keyboard(pressed, replace(style, octave_mark=(0, 0, 0))),
                    axis=2))
                # Clear of the finger row and of the rows that the reader samples.
                self.assertGreaterEqual(rows.min(), style.black_height + 32)
                keys = {p for p, (x0, x1, black) in style.geometry.items()
                        if not black and np.any((cols > x0) & (cols < x1))}
                self.assertEqual(keys, set(range(24, 109, 12)) - set(pressed))

    def test_pressed_winner_and_sample_isolation(self):
        style = video.DEFAULT_STYLE
        old = dict(t=1.0, d=2.0, p=61, hand="R", f=1, name="D♭")
        repeat = dict(t=1.5, d=0.5, p=61, hand="L", f=5, name="C♯")
        white = dict(t=1.0, d=2.0, p=60, hand="R", f=3, name="D" + "♭" * 12)
        events = [white, old, repeat]
        for index, winner in ((60, old), (90, repeat), (120, repeat), (121, old),
                              (180, old), (181, None)):
            with self.subTest(index=index):
                keys = render_frame(events, index, pedal_intervals=[(1, 4)])[style.fall_height:]
                pressed = ({e["p"]: (e["hand"], e["f"], e["name"]) for e in (white, winner)}
                           if winner else {})
                expected = video.build_keyboard(pressed)
                np.testing.assert_array_equal(keys, expected)
                plain = video.build_keyboard({p: pair[:2] for p, pair in pressed.items()})
                changed = np.any(keys != plain, axis=2)
                if winner:
                    self.assertTrue(changed[70:88].any())
                    self.assertTrue(changed[132:150].any())
                changed[70:88] = False
                changed[132:150] = False
                self.assertFalse(changed.any())

    def test_song_frame_hashes(self):
        song = read_score(Path(__file__).resolve().parents[2] / 'songs/nu_nhi_tinh/nu_nhi_tinh.musicxml')
        events = song.video_events()
        hashes = {
            438: 'ddb81e65ca6a50f221c4b98ee17e75ed6c72c83770a3eeaddb86a8b5ff4491d2',
            828: '92ed59cd3d6bf1c0833b48e1377c2ab92e94f745649aa0be3573c888f6678f7c',
            3100: '54365ef8b771352f6811c0688e531f58fb782628017402650bdef93a9e26e601',
            5538: 'a31663decc2f7c97b16eee1f4d46ec8b5016ff0b90f28a5f0af28c4d8e960d60',
            6200: '38ea405476668900922848d773ed579157a2007390f6d1809ace1e53015b272b',
            6978: '0f75462da1d48245d0903e9ed97f29af79e08188d0aebf665f3de2f7ebc93321',
            9000: '550cf1bbb0d3939b5a1585116675862f6b7d40e6e0500ed379db43e3da1436af',
            12400: '1826d0b9361cfac44056a1f8a32a6a9cf0b51283c5da1ae4f596f6eca6cb4952',
        }
        for index, expected in hashes.items():
            with self.subTest(index=index):
                frame = render_frame(events, index, counter_times(song))
                self.assertEqual(hashlib.sha256(frame.tobytes()).hexdigest(), expected)

    def test_spliced_counter_clock(self):
        song = read_score(Path(__file__).resolve().parents[2] / 'songs/nu_nhi_tinh/nu_nhi_tinh.musicxml')
        pickup_starts = [0.0] + [0.8 + 3.2 * i for i in range(8)]
        shift = pickup_starts[-1] + 0.8
        expected = ([3.2 * i for i in range(28)]
                    + [88.8 + t for t in pickup_starts]
                    + [3.2 * i + shift for i in range(28, 57)])
        self.assertEqual(counter_times(song), expected)
        self.assertEqual(counter_times(self.score), self.score.measure_starts)
        changed = [786, 1362, 1554, 2514, 2898, 3474, 3858, 4626, 4818, 7026,
                   7218, 7986, 8562, 8946, 9522, 10482, 10866, 11442, 11826, 12402]
        events = song.video_events()
        for index in changed:
            with self.subTest(index=index):
                reference = render_frame(events, index, expected)
                actual = render_frame(events, index, counter_times(song))
                self.assertTrue(np.array_equal(actual, reference))
                prior = render_frame(events, index, song.measure_starts)
                self.assertFalse(np.array_equal(actual, prior))
                self.assertTrue(np.array_equal(actual[50:], prior[50:]))
