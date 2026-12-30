import unittest
import json
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np

from pianokit.generator import video
from pianokit.generator.video import DEFAULT_STYLE, render_frame, frame_count
from pianokit.score import read_score
from pianokit.utilities import media
from pianokit.utilities.read_video import generic_frames, read_own_frames


def read_events(events, layout=video.CURRENT_LAYOUT):
    return read_own_frames(((i, render_frame(events, i))
                            for i in range(frame_count(events))), layout)


class ReaderTests(unittest.TestCase):
    def test_same_pitch_short_overlap(self):
        events = [dict(t=0.9, d=0.897, p=49, hand="R", f=2),
                  dict(t=1.3, d=0.087, p=49, hand="R", f=4)]
        self.assert_exposed(events, read_events(events))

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
        for comment, version in (
                (None, None), ("Notes about pianokit-layout=2", None), ("pianokit-layout=2", 2),
                ("pianokit-layout=3", ValueError), ("pianokit-layout=", ValueError)):
            with self.subTest(comment=comment):
                tags = {} if comment is None else {"comment": comment}
                probe = Mock(stdout=json.dumps({"format": {"tags": tags}}))
                with (patch.object(media, "find_program", return_value="ffprobe"),
                      patch.object(media.subprocess, "run", return_value=probe)):
                    if version is ValueError:
                        with self.assertRaisesRegex(ValueError, "Unsupported video layout"):
                            media.layout_version("video.mp4")
                    else:
                        self.assertEqual(media.layout_version("video.mp4"), version)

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
        build_keyboard = video.build_keyboard

        def legacy_keyboard(pressed, style=video.DEFAULT_STYLE, layout=None):
            return build_keyboard({p: labels[:2] for p, labels in pressed.items()}, style, layout)

        with (patch.object(video, "CURRENT_LAYOUT", video.LEGACY_LAYOUT),
              patch.object(video, "build_keyboard", legacy_keyboard),
              patch.object(video, "draw_bar_names")):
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
        notes = read_events(events)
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
