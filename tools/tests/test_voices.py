import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import soundfile as sf

from pianokit.cli import build_parser
from pianokit.generator import voices
from pianokit.generator.audio import SR, synthesize
from pianokit.generator.voices import VOICES, VoiceNotFound, check_voice, find_voice, key_actions, write_voice


def note(t, d, p, hand="R"):
    return {"t": t, "d": d, "p": p, "hand": hand, "f": 1}


class VoiceTests(unittest.TestCase):
    def test_choices_and_default(self):
        parser = build_parser()
        self.assertEqual(parser.parse_args(["generate", "x"]).voice, "ydp")
        for name in ("ydp", "salamander", "synth"):
            self.assertEqual(parser.parse_args(["generate", "x", "--voice", name]).voice, name)

    def test_pedal_holds_released_keys(self):
        ends = lambda events, pedals: [(t, p) for t, kind, p, _ in key_actions(events, pedals) if kind == "off"]
        self.assertEqual(ends([note(0, 1, 60)], []), [(1, 60)])
        self.assertEqual(ends([note(0, 1, 60)], [(.5, 3)]), [(3, 60)])
        self.assertEqual(ends([note(0, 1, 60)], [(1.5, 3)]), [(1, 60)])
        self.assertEqual(ends([note(0, 1, 60), note(2, .5, 60)], [(.5, 3)]), [(2, 60), (3, 60)])

    def test_key_is_released_before_it_is_struck_again(self):
        actions = key_actions([note(0, 1, 60), note(1, 1, 60)], [])
        self.assertEqual([a[1] for a in actions], ["on", "off", "on", "off"])

    def test_melody_is_loudest(self):
        events = [note(0, 1, 40, "L"), note(0, 1, 55, "L"), note(0, 1, 67), note(0, 1, 76)]
        strength = {p: v for _, kind, p, v in key_actions(events, [], True) if kind == "on"}
        self.assertGreater(strength[76], strength[67])
        self.assertGreater(strength[67], strength[40])
        self.assertGreater(strength[40], strength[55])
        self.assertEqual(len({v for _, kind, _, v in key_actions(events, []) if kind == "on"}), 1)

    def test_missing_voice_names_the_remedy(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, clear=False), \
                patch.object(voices, "FOLDER", Path(directory)):
            for name in ("ydp", "salamander"):
                os.environ.pop(f"PIANOKIT_VOICE_{name.upper()}", None)
                with self.assertRaisesRegex(VoiceNotFound, "--voice synth"):
                    check_voice(name)
            check_voice("synth")
            path = Path(directory) / "ydp/pack/piano.sf2"
            path.parent.mkdir(parents=True)
            path.touch()
            self.assertEqual(find_voice("ydp"), path)
            os.environ["PIANOKIT_VOICE_YDP"] = "/missing.sf2"
            with self.assertRaises(VoiceNotFound):
                find_voice("ydp")

    def test_synth_is_unchanged(self):
        events = [note(.25, .4, 69), note(.5, .8, 72)]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "a.wav"
            write_voice("synth", events, 2, path)
            sound, rate = sf.read(path)
        self.assertEqual(rate, SR)
        np.testing.assert_allclose(sound, synthesize(events, 2), atol=1e-4)

    def test_recorded_voice(self):
        """Right pitch, and the pedal really sustains. Needs the ydp voice."""
        try:
            check_voice("ydp")
        except VoiceNotFound as error:
            self.skipTest(str(error))
        with tempfile.TemporaryDirectory() as directory:
            level = []
            for pedals in ([], [(.2, 3)]):
                path = Path(directory) / f"{len(level)}.wav"
                write_voice("ydp", [note(.1, .5, 69)], 4, path, pedals)
                sound, rate = sf.read(path)
                self.assertEqual(sound.shape, (4 * rate, 2))
                self.assertAlmostEqual(np.abs(sound).max(), .9, places=2)
                level.append(np.abs(sound[2 * rate:3 * rate]).max())
            part = sound[int(.2 * rate):int(.2 * rate) + rate, 0]
            peak = np.argmax(np.abs(np.fft.rfft(part * np.hanning(rate))))
            self.assertAlmostEqual(peak, 440, delta=3)
        self.assertLess(level[0], .002)
        self.assertGreater(level[1], .05)


if __name__ == "__main__":
    unittest.main()
