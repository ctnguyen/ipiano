import io
import unittest
from fractions import Fraction as F

from music21.musicxml.m21ToXml import GeneralObjectExporter
from pianokit.score import read_score
from pianokit.utilities.score_from_notes import normalize, split_hands, quantize, build_score
from pianokit.utilities.finger import finger_score


class ScoreFromNotesTests(unittest.TestCase):
    def test_hands_triplets_barline(self):
        events = normalize([
            dict(t=[0, 0], e=[.3, .3], p=48, hand=None, f=None),
            dict(t=0, d=.3, p=72, f=3),
            dict(t=1/3, d=.3, p=74, hand="R"),
            dict(t=3.75, d=2, p=76, hand="R"),
        ])
        notes, bpm = quantize(split_hands(events), 60)
        xml = GeneralObjectExporter(build_score(notes, bpm)).parse()
        score = finger_score(read_score(io.BytesIO(xml), require_fingering=False))
        by_pitch = {a.pitch: a for a in score.attacks}
        self.assertEqual(by_pitch[48].hand, "L")
        self.assertEqual(by_pitch[72].hand, "R")
        self.assertEqual(by_pitch[72].finger, 3)
        self.assertEqual(by_pitch[74].q, F(1, 3))
        self.assertEqual(by_pitch[74].duration, F(1, 3))
        self.assertEqual(by_pitch[76].duration, F(1, 4))
        self.assertTrue(all(a.finger for a in score.attacks))
