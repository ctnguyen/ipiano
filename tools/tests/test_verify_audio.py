import unittest
import numpy as np
from pianokit.utilities.verify_audio import cut_samples, verify_audio, window
from unittest.mock import patch


class VerifyAudioTests(unittest.TestCase):
    def test_cut(self):
        np.testing.assert_array_equal(cut_samples(np.arange(10),2,window("1-3")),
                                      [0,1,6,7,8,9])
        np.testing.assert_array_equal(cut_samples(np.arange(10),2,section=window("1-3")),
                                      [2,3,4,5])

    def test_self(self):
        rng = np.random.default_rng(12)
        chroma = rng.random((12,30))
        with patch("pianokit.utilities.verify_audio.load_chroma",return_value=(chroma,3)):
            result = verify_audio("a","a")
        self.assertAlmostEqual(result["overall"],1)
        self.assertEqual(len(result["segments"]),10)
        for segment in result["segments"]:
            self.assertAlmostEqual(segment["similarity"],1)
