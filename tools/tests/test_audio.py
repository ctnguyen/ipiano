import unittest

import numpy as np

from pianokit.generator.audio import SR, note_duration, synth_note, synthesize


class AudioTests(unittest.TestCase):
    def test_no_pedal(self):
        events = [{"t": 0.25, "d": 0.4, "p": 69},
                  {"t": 0.5, "d": 0.8, "p": 72}]
        expected = np.zeros(3 * SR)
        for e in events:
            signal = synth_note(440 * 2 ** ((e["p"] - 69) / 12), min(e["d"] + 0.6, 4))
            start = int(e["t"] * SR)
            expected[start:start + len(signal)] += signal
        expected = expected / np.abs(expected).max() * 0.9
        actual = synthesize(events, 3)
        self.assertGreaterEqual(len(actual), 3 * SR)
        np.testing.assert_array_equal(actual, expected)
        np.testing.assert_array_equal(actual, synthesize(events, 3, ()))

    def test_pedal_durations(self):
        cases = [
            (1, 1, [(0, 3)], 2.6),
            (1, 3, [(0, 3)], 3.6),
            (1, 1, [(2.1, 3)], 1.6),
            (1, 1, [(0, 3), (3, 5)], 2.6),
            (1, 1, [(0, 7)], 6.6),
            (1, 5, [], 4),
        ]
        for t, d, pedals, expected in cases:
            with self.subTest(t=t, d=d, pedals=pedals):
                event = {"t": t, "d": d, "p": 69}
                self.assertAlmostEqual(note_duration(event, pedals), expected)
                audio = synthesize([event], 9, pedals)
                stop = int(t * SR) + int(note_duration(event, pedals) * SR)
                self.assertGreater(np.max(np.abs(audio[stop - 100:stop])), 0)
                self.assertFalse(np.any(audio[stop:]))
