import unittest
import json
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np

from pianokit.generator import video
from pianokit.generator.video import DEFAULT_STYLE, render_frame, frame_count
from pianokit.score import read_score
from pianokit.utilities import media
from pianokit.utilities.read_video import (build_notes, exact_intervals, finish_note, generic_frames,
                                           read_own_frames, read_video, resolve_onset_touch, yb_of, yt_of)


def read_events(events, layout=video.CURRENT_LAYOUT, *, geometry=DEFAULT_STYLE):
    frames = ((i, render_frame(events, i, style=geometry))
              for i in range(frame_count(events, geometry)))
    return read_own_frames(frames, layout, geometry=geometry)


@contextmanager
def legacy_rendering():
    build_keyboard = video.build_keyboard

    def legacy_keyboard(pressed, style=DEFAULT_STYLE, layout=None):
        return build_keyboard({p: labels[:2] for p, labels in pressed.items()}, style, layout)

    with (patch.object(video, "CURRENT_LAYOUT", video.LEGACY_LAYOUT),
          patch.object(video, "build_keyboard", legacy_keyboard),
          patch.object(video, "draw_bar_names")):
        yield


class ReaderTests(unittest.TestCase):
    def test_foot_border_immediately_above_strike_line(self):
        geometry = replace(DEFAULT_STYLE, height=712)
        source_onset = 104.79348739495798
        note = dict(p=89,
                    pcs=[dict(fi=6286, bot=549, bot_kind="edge", top_kind="clip", hand="R")],
                    extra=[dict(fi=6287, foot_hidden=True, top_kind="clip")])
        finish_note(geometry, note, {6287: {}})
        self.assertLessEqual(note["t_lo"], source_onset)
        self.assertGreaterEqual(note["t_hi"], source_onset)

    def test_unconfirmed_onset_touch_keeps_source_inside_window(self):
        geometry = replace(DEFAULT_STYLE, height=712)
        source = 104.88312324929971
        touch = 104.88319327731092
        onset_bounds = [(104.88305322128852, touch)] * 2 + [(touch, 104.88823529411764)]
        note = dict(p=87, pcs=[dict(fi=6198, bot=240, bot_kind="edge", top_kind="clip",
                                   hand="R", finger=3, finger_margin=500)], extra=[])
        with patch("pianokit.utilities.read_video.exact_intervals", return_value=onset_bounds):
            finish_note(geometry, note, {})
        resolve_onset_touch(note, [note])
        self.assertLessEqual(note["t_lo"], source)
        self.assertGreaterEqual(note["t_hi"], source)

    def test_frame_confirmed_chord_keeps_common_exact_onset(self):
        geometry = replace(DEFAULT_STYLE, height=712)
        onset = 13.1
        pitches = (48, 63, 67, 72)
        keyboard = {786: {pitch: ("R", 3, 500) for pitch in pitches}}
        for pitch in pitches:
            with self.subTest(pitch=pitch):
                piece = dict(fi=780, bot=530, bot_kind="edge", top_kind="clip",
                             hand="R", finger=3, finger_margin=500)
                note = dict(p=pitch, pcs=[piece], extra=[])
                bounds = [(13.09986, onset)] * 2 + [(onset, 13.10014)]
                with patch("pianokit.utilities.read_video.exact_intervals", return_value=bounds):
                    finish_note(geometry, note, keyboard)
                resolve_onset_touch(note, [note])
                self.assertEqual((note["t_lo"], note["t_hi"]), (onset, onset))

    def test_build_notes_resolves_touch_before_retention_and_refinement(self):
        geometry = replace(DEFAULT_STYLE, height=712)

        def observations(onset, end, frames):
            pieces = []
            for fi in frames:
                now = fi / geometry.fps
                top = yt_of(geometry, end, now)
                bot = yb_of(geometry, onset, now) - 1
                pieces.append(dict(fi=fi, m=87, a=top, b=bot, top=top, bot=bot,
                                   top_kind="edge", bot_kind="edge", hand="R", finger=3,
                                   finger_margin=500))
            return pieces

        for onset, touch, lower, target_frames, competitor in (
                (104.88312324929971, 104.88319327731092, 104.88305322128852,
                 range(6195, 6198), False),
                (13.1, 13.1, 13.099859943977593, range(750, 753), True)):
            with self.subTest(competitor=competitor):
                pieces = observations(onset, onset + 0.3, target_frames)
                keyboard = {}
                if competitor:
                    pieces += observations(12.9, 13.3, range(750, 753))
                    keyboard[786] = {87: ("R", 3, 500)}
                target_bots = {(pc["fi"], pc["bot"] + 1) for pc in pieces[:3]}

                def intervals(geometry, obs, kind):
                    if kind == "onset" and set(obs) == target_bots:
                        return [(lower, touch)] * 2 + [(touch, touch + 0.005)]
                    return exact_intervals(geometry, obs, kind)

                with patch("pianokit.utilities.read_video.exact_intervals", side_effect=intervals):
                    notes = build_notes(pieces, keyboard, layout=video.CURRENT_LAYOUT, geometry=geometry)
                self.assertEqual(len(notes), 2 if competitor else 1)
                target = notes[-1]
                self.assertEqual((target["t_lo"], target["t_hi"]), (lower, touch))
                self.assertLessEqual(target["t_lo"], onset)
                self.assertGreaterEqual(target["t_hi"], onset)

    def test_same_pitch_short_overlap(self):
        events = [dict(t=0.9, d=0.897, p=49, hand="R", f=2),
                  dict(t=1.3, d=0.087, p=49, hand="R", f=4)]
        for geometry in (DEFAULT_STYLE, replace(DEFAULT_STYLE, height=712)):
            with self.subTest(field=geometry.fall_height):
                self.assert_exposed(events, read_events(events, geometry=geometry))

    def test_same_pitch_overlap_with_covered_release(self):
        events = [dict(t=0.9, d=0.421, p=57, hand="R", f=2),
                  dict(t=1.3, d=0.372, p=57, hand="R", f=4)]
        old, later = read_events(events)
        self.assertEqual((old["p"], old["hand"], old["f"]), (57, "R", 2))
        self.assertLessEqual(old["t"][0], events[0]["t"])
        self.assertGreaterEqual(old["t"][1], events[0]["t"])
        self.assertEqual(old["e"], [None, None])
        self.assertIn("end_hidden", old["flags"])
        self.assert_exposed(events[1:], [later])

    def test_layout_format_comment(self):
        for comment, expected in (
                (None, (None, None)), ("Notes about pianokit-layout=2", (None, None)),
                ("pianokit-layout=2", (2, None)), ("pianokit-layout=2;field-height=586", (2, 586)),
                ("pianokit-layout=3", ValueError), ("pianokit-layout=", ValueError),
                ("pianokit-layout=2;field-height=-2", ValueError),
                ("pianokit-layout=2;field-height=586;field-height=590", ValueError)):
            with self.subTest(comment=comment):
                tags = {} if comment is None else {"comment": comment}
                probe = Mock(stdout=json.dumps({"format": {"tags": tags}}))
                with (patch.object(media, "find_program", return_value="ffprobe"),
                      patch.object(media.subprocess, "run", return_value=probe)):
                    if expected is ValueError:
                        with self.assertRaisesRegex(ValueError, "Unsupported video layout"):
                            media.video_layout("video.mp4")
                    else:
                        self.assertEqual(media.video_layout("video.mp4"), expected)

    def test_owned_video_uses_tagged_geometry_and_preserves_legacy_crop(self):
        events = [dict(t=3.5, d=0.6, p=60, hand="L", f=2),
                  dict(t=3.5, d=0.4, p=61, hand="R", f=4)]
        def frames(style, panel):
            for i in range(frame_count(events)):
                yield i, np.concatenate((panel, render_frame(events, i, style=style, legend=False)))

        for tag, base_height in (((2, 586), 742), ((None, None), 600), ((2, None), 600)):
            with self.subTest(tag=tag):
                style = replace(DEFAULT_STYLE, height=base_height)
                panel = np.full((1126 - base_height, style.width, 3), 255, dtype=np.uint8)
                with (patch.object(media, "video_info", return_value=(style.width, 1126, style.fps)),
                      patch.object(media, "video_layout", return_value=tag),
                      patch("pianokit.utilities.read_video.iter_frames", return_value=frames(style, panel))):
                    if tag[0] is None:
                        with legacy_rendering():
                            observed = read_video("video.mp4")
                    else:
                        observed = read_video("video.mp4")
                self.assert_exposed(events, observed)
        self.assertEqual(DEFAULT_STYLE.height, 600)
        self.assertEqual(DEFAULT_STYLE.fall_height, 444)

    def test_owned_video_rejects_inconsistent_field_height(self):
        for field, height in ((444, 700), (501, 900), (586, 700), (586, 742), (586, 743)):
            with (self.subTest(field=field, height=height),
                  patch.object(media, "video_info", return_value=(1600, height, 60)),
                  patch.object(media, "video_layout", return_value=(2, field)),
                  self.assertRaisesRegex(ValueError, "Invalid field height")):
                read_video("video.mp4")

    def test_neighboring_chord_with_written_names(self):
        events = [dict(t=3.5, d=0.6, p=60, hand="L", f=2, name="C"),
                  dict(t=3.5, d=0.4, p=61, hand="R", f=4, name="D♭")]
        labeled = read_events(events)
        build_keyboard = video.build_keyboard

        def bare_keyboard(pressed, style=video.DEFAULT_STYLE, layout=None):
            return build_keyboard({pitch: labels[:2] for pitch, labels in pressed.items()},
                                  style, layout)

        with (patch.object(video, "build_keyboard", bare_keyboard),
              patch.object(video, "draw_bar_names")):
            bare = read_events(events)
        self.assertEqual(labeled, bare)
        self.assert_exposed(events, labeled)

    def test_legacy_keyboard_digit_rows(self):
        events = [dict(t=3.5, d=0.6, p=60, hand="L", f=2),
                  dict(t=3.5, d=0.4, p=61, hand="R", f=4)]
        with legacy_rendering():
            self.assert_exposed(events, read_events(events, video.LEGACY_LAYOUT))

    def test_exposed_notes(self):
        events = [
            dict(t=3.5, d=0.08, p=61, hand="R", f=1),
            dict(t=3.5, d=0.7, p=64, hand="L", f=2),
            dict(t=3.71, d=0.15, p=64, hand="L", f=3),
            dict(t=3.725, d=0.225, p=66, hand="R", f=4),
            dict(t=4.2, d=0.4, p=70, hand="R", f=5),
        ]
        self.assert_exposed(events, read_events(events))

    def assert_exposed(self, events, notes):
        self.assertEqual(len(notes), len(events))
        for event in events:
            note = min((n for n in notes if n["p"] == event["p"]),
                       key=lambda n: abs(n["t"][0] - event["t"]))
            self.assertEqual((note["hand"], note["f"]), (event["hand"], event["f"]))
            self.assertLessEqual(note["t"][0], event["t"])
            self.assertGreaterEqual(note["t"][1], event["t"])
            self.assertLessEqual(note["e"][0], event["t"] + event["d"])
            self.assertGreaterEqual(note["e"][1], event["t"] + event["d"])

    def test_conflict(self):
        events = [dict(t=3.4875, d=1.65, p=60, hand="R", f=1),
                  dict(t=3.5, d=0.8, p=60, hand="L", f=5)]
        for geometry in (DEFAULT_STYLE, replace(DEFAULT_STYLE, height=712)):
            with self.subTest(field=geometry.fall_height):
                notes = read_events(events, geometry=geometry)
                self.assertEqual(len(notes), 1)
                note = notes[0]
                self.assertEqual(note["p"], 60)
                self.assertTrue(note["ambiguous"])
                self.assertIn("hand_conflict", note["flags"])
                self.assertIn("onset_conflict", note["flags"])
                self.assertIsNone(note["hand"])
                self.assertIsNone(note["f"])

    def test_limited_evidence_and_single_frame_artifact(self):
        events = [dict(t=3.4875, d=1.65, p=60, hand="R", f=1),
                  dict(t=3.5, d=0.8, p=60, hand="L", f=5)]
        artifact = dict(t=3.5, d=0.4, p=70, hand="R", f=3)
        stationary = render_frame([dict(t=3.5, d=0.4, p=72, hand="R", f=2)], 100)
        x0, x1, _ = DEFAULT_STYLE.geometry[72]

        def frames():
            for i in range(100, 108):
                frame = render_frame(events + [artifact] if i == 103 else events, i).copy()
                frame[:DEFAULT_STYLE.fall_height, x0:x1] = stationary[:DEFAULT_STYLE.fall_height, x0:x1]
                yield i, frame

        notes = read_own_frames(frames())
        self.assertEqual(len(notes), 1)
        note = notes[0]
        self.assertEqual(note["p"], 60)
        self.assertLess(note["onset_obs"], 20)
        self.assertIn("limited_onset_evidence", note["flags"])
        self.assertIn("hand_conflict", note["flags"])
        self.assertIsNone(note["f"])

    def test_single_bar_with_independent_key_evidence(self):
        events = [dict(t=3.5, d=0.4, p=64, hand="R", f=4)]
        notes = read_own_frames((i, render_frame(events, i)) for i in (100, 210, 211))
        self.assertEqual(len(notes), 1)
        self.assertEqual(notes[0]["p"], 64)
        self.assertIn("limited_onset_evidence", notes[0]["flags"])

    def test_musicxml_attack_release(self):
        score = read_score(Path(__file__).parent / "data" / "read_video.musicxml")
        events = score.video_events()
        self.assertEqual(events[0]["t"], 3.4875)
        self.assertEqual(events[0]["d"], 1.575)
        self.assertEqual(events[2]["t"], 3.525)
        self.assertEqual(events[2]["d"], 1.525)
        self.assert_exposed(events, read_events(events))

    def test_generic_single_colour(self):
        frames = np.zeros((5, 8, 32, 3), np.uint8)
        frames[1:4, 3, 10] = (50, 200, 60)
        notes = generic_frames(enumerate(frames), row=3, low=60, high=62,
                               references=((60, 10), (62, 20)), fps=10,
                               colors={None: np.array([50, 200, 60])})
        self.assertEqual(len(notes), 1)
        self.assertEqual((notes[0]["p"], notes[0]["hand"], notes[0]["f"]), (60, None, None))
        self.assertEqual(notes[0]["t"], [0, 0.1])
        self.assertEqual(notes[0]["e"], [0.3, 0.4])
