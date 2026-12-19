import unittest
from pathlib import Path

from pianokit.score import read_score
from pianokit.utilities.finger import finger_score
from pianokit.utilities.fingering import assign_fingering


class FingeringTests(unittest.TestCase):
    def test_scale_goldens(self):
        cases = [
            ([60,62,64,65,67,69,71,72], "R", [1,2,3,1,2,3,4,5]),
            ([48,50,52,53,55,57,59,60], "L", [5,4,3,2,1,3,2,1]),
            ([63,65,67,68,70,72,74,75], "R", [2,3,1,2,3,1,2,3]),
            ([54,56,58,59,61,63,65,66], "L", [4,3,2,1,3,2,1,2]),
        ]
        for pitches, hand, expected in cases:
            with self.subTest(hand=hand, pitches=pitches):
                events = [dict(t=i*.2, d=.2, pitches=[p]) for i,p in enumerate(pitches)]
                self.assertEqual(assign_fingering(events, hand), [(f,) for f in expected])

    def test_preserve_existing(self):
        score = read_score(Path(__file__).parent / "data/score.musicxml")
        before = score.events()
        finger_score(score)
        self.assertEqual(score.events(), before)
        finger_score(score, replace=True)
        self.assertTrue(all(a.finger in range(1, 6) for a in score.attacks))
