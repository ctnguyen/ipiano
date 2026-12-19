import hashlib
from pathlib import Path
import unittest

import numpy as np

from pianokit.generator.video import counter_times, render_frame
from pianokit.score import read_score


class VideoFrameTests(unittest.TestCase):
    def setUp(self):
        self.score = read_score(Path(__file__).parent / "data/score.musicxml")
        self.events = self.score.events()

    def test_frame_hashes(self):
        hashes = {
            0: "079bfe911e9e3e2330aa1c0c92dc540f565b0aa52be61460b305025820e085ff",
            100: "21fd8b41bc6683bd16fe8439b65efa28a83b50cb7285f6f55c68900bfe896ae2",
            210: "097808e8797b0c556fb49ce73a5beee598577e43677cea6b030976f5b36b2313",
            250: "f36f033ecca63aeab7e13e03983e4ee867398fea436a56e6a9c3787cdce95a4b",
            400: "e88810b6927715b191cc4ab51a8b9ce38e0aa88c8ceea8d3c595f6c09aeae71f",
        }
        for index, expected in hashes.items():
            with self.subTest(index=index):
                frame = render_frame(self.events, index, self.score.measure_starts)
                self.assertEqual(frame.shape, (600, 1600, 3))
                self.assertEqual(hashlib.sha256(frame.tobytes()).hexdigest(), expected)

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

    def test_song_frame_hashes(self):
        song = read_score(Path(__file__).resolve().parents[2] / 'songs/nu_nhi_tinh/nu_nhi_tinh.musicxml')
        events = song.events()
        hashes = {
            438: '26b71279080f19e09edafe5ce8eb8e2ecd426ec2cf948ebcf1ff54f92db2d856',
            828: 'e0c915967e601dc7a29b6aadbe91b4a8f433b78d6e66b79abaa3cc03acca01c5',
            3100: '2287ad7948439a8f23bd45be87d1bc5ab1537ad8432e58aea95dfad983d6de28',
            5538: '12fb7233d8099aadeee633d89313de7c5e9c69868d92d9399ae4a82d1565fd92',
            6200: '0e7d1a2b23727af96ef3ecc42a171da477e3f4e458e874dd6c94426f4d1d1f24',
            6978: 'cd498413db1101c20894b518c3cf3bc32f3994460ffc132975cf577cb0a08c3a',
            9000: '2249e1502f6ecbe95f748f75845d90bafc9df99f45f00ad1c60b7b510c8caefc',
            12400: '53dbbc2a02ee1203eacd1c0e50afd3be10f886eb42d44150a857abfc54a8b79d',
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
        events = song.events()
        for index in changed:
            with self.subTest(index=index):
                reference = render_frame(events, index, expected)
                actual = render_frame(events, index, counter_times(song))
                self.assertTrue(np.array_equal(actual, reference))
                prior = render_frame(events, index, song.measure_starts)
                self.assertFalse(np.array_equal(actual, prior))
                self.assertTrue(np.array_equal(actual[50:], prior[50:]))
