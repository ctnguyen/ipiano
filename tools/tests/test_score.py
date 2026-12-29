from fractions import Fraction
from io import BytesIO
import json
from pathlib import Path
import os
import subprocess
import sys
import unittest
import xml.etree.ElementTree as ET

from pianokit.score import read_score

FIXTURE = Path(__file__).parent / "data" / "score.musicxml"

PACKAGE_ENV = {**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1])}


class ScoreTests(unittest.TestCase):
    def test_events(self):
        score = read_score(FIXTURE)
        self.assertEqual(score.spq, Fraction(4, 5))
        self.assertEqual(score.measure_starts, [0.0, 1.6])
        self.assertEqual(score.metadata, {"output-stem": "Timing"})
        self.assertEqual(score.events(), [
            dict(t=3.5 + float(Fraction(-1, 80)), d=float(Fraction(33, 20)),
                 p=60, hand="R", f=1),
            dict(t=3.5, d=0.8, p=60, hand="L", f=5),
            dict(t=3.5 + 0.025, d=1.525, p=64, hand="R", f=3),
            dict(t=3.5 + 1.2, d=0.4, p=55, hand="L", f=2),
            dict(t=3.5 + 1.6, d=1.6, p=60, hand="R", f=2),
        ])
        self.assertEqual([len(a.elements) for a in score.attacks], [2, 2, 1, 1, 1])

    def test_pedal(self):
        score = read_score(FIXTURE)
        with self.assertWarnsRegex(UserWarning, "stop while up"):
            self.assertEqual(score.pedal_intervals(), [
                (3.5 + 0.2, 3.5 + 0.8),
                (3.5 + 0.8, 3.5 + 1.6),
                (3.5 + 2.0, 3.5 + 1.6 + 1.6),
            ])

    def test_serialization(self):
        score = read_score(FIXTURE)
        restored = read_score(BytesIO(ET.tostring(score.tree.getroot())))
        self.assertEqual(restored.events(), score.events())
        self.assertEqual(restored.attacks[0].elements[0].get("attack"), "-0.125")
        self.assertEqual(restored.attacks[0].elements[-1].get("release"), "0.375")

    def test_invalid_timing_attributes(self):
        for index, attr in ((0, "release"), (1, "attack")):
            with self.subTest(attr=attr):
                score = read_score(FIXTURE)
                score.attacks[0].elements[index].set(attr, "0.25")
                with self.assertRaisesRegex(ValueError, attr):
                    read_score(BytesIO(ET.tostring(score.tree.getroot())))

    def test_missing_fingering(self):
        score = read_score(FIXTURE)
        element = score.attacks[0].elements[0]
        technical = element.find("notations/technical")
        technical.remove(technical.find("fingering"))
        xml = ET.tostring(score.tree.getroot())
        with self.assertRaisesRegex(ValueError, "Missing fingering"):
            read_score(BytesIO(xml))
        draft = read_score(BytesIO(xml), require_fingering=False)
        self.assertIsNone(draft.attacks[0].finger)
        with self.assertRaisesRegex(ValueError, "Missing fingering"):
            draft.events()

    def test_events_command(self):
        result = subprocess.run([sys.executable, "-m", "pianokit", "events", str(FIXTURE)],
                                capture_output=True, text=True, timeout=10, check=True, env=PACKAGE_ENV)
        self.assertEqual(json.loads(result.stdout), read_score(FIXTURE).events())

    def test_song(self):
        import hashlib

        song = read_score(Path(__file__).resolve().parents[2] / 'songs/nu_nhi_tinh/nu_nhi_tinh.musicxml')
        lengths = [4] * 27 + [3, 1] + [4] * 7 + [2] + [4] * 29
        offsets = [sum(lengths[:i]) for i in range(len(lengths))]
        self.assertEqual(song.measure_offsets, offsets)
        self.assertEqual(song.measure_starts, [float(Fraction(q * 4, 5)) for q in offsets])
        events = song.events()
        self.assertEqual(len(events), 1171)
        encoded = json.dumps(events, sort_keys=True, separators=(',', ':')).encode()
        self.assertEqual(hashlib.sha256(encoded).hexdigest(),
                         'd97fc2260a3292ca74197e44a47c6d5b3dfd2c22cd8e3c80e2d9c3354f1ac4f5')
        self.assertEqual(len(song.pedal_intervals()), 84)

    def test_aline(self):
        import hashlib

        song = read_score(Path(__file__).resolve().parents[2] / 'songs/aline/aline.musicxml')
        self.assertEqual(song.measure_offsets, [3 * i for i in range(83)])
        self.assertEqual(song.length, 249)
        events = song.events()
        self.assertEqual(len(events), 1049)
        self.assertEqual(len(song.pedal_intervals()), 110)
        encoded = json.dumps(events, sort_keys=True, separators=(',', ':')).encode()
        self.assertEqual(hashlib.sha256(encoded).hexdigest(),
                         '7ce636ea750a853f90c9fd197bf121c1cc47991c5998f9fff1b92d117ce1e51e')

    def test_happy_birthday(self):
        import hashlib

        path = Path(__file__).resolve().parents[2] / 'songs/happy_birthday/happy_birthday.musicxml'
        song = read_score(path)
        self.assertEqual(song.measure_offsets,
                         [0, 1, 4, 7, 10, 13, 16, 19, 22, 25, 27, 31, 35, 39, 43, 47, 51, 55])
        self.assertEqual(song.length, 61)
        events = song.events()
        self.assertEqual(len(events), 178)
        self.assertEqual(len(song.pedal_intervals()), 20)
        encoded = json.dumps(events, sort_keys=True, separators=(',', ':')).encode()
        self.assertEqual(hashlib.sha256(encoded).hexdigest(),
                         'd5c0ec558797fb1b7093c3c04d8efcde66949c3e527cf069519fb9c1d162d3b5')
