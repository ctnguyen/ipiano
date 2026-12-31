from fractions import Fraction
from io import BytesIO
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from pianokit.cli import main
from pianokit.score import read_score
from pianokit.utilities.pedaling import beats, harmonies, pedal_times, write_pedal

ROOT = Path(__file__).resolve().parents[2]


def song(bars):
    """4/4 bars of (right-hand, left-hand) quarter notes at 60 to the minute; None is a rest."""
    def note(name):
        if name is None:
            return "<note><rest/><duration>96</duration></note>"
        return (f"<note><pitch><step>{name[0]}</step><octave>{name[1]}</octave></pitch>"
                "<duration>96</duration><notations><technical><fingering>2</fingering>"
                "</technical></notations></note>")
    head = ("<attributes><divisions>96</divisions><time><beats>4</beats><beat-type>4</beat-type></time>"
            "</attributes><direction><sound tempo='60'/></direction>")
    parts = []
    for hand in (0, 1):
        measures = [f"<measure number='{i + 1}'>{'' if i else head}{''.join(map(note, bar[hand]))}</measure>"
                    for i, bar in enumerate(bars)]
        parts.append(f"<part id='P{hand}'>{''.join(measures)}</part>")
    return read_score(BytesIO(f"<score-partwise>{''.join(parts)}</score-partwise>".encode()))


C = (["E5", "G5", "E5", "C5"], ["C3", "G3", "E4", "G3"])
G = (["D5", "B4", "D5", "G5"], ["G2", "D3", "B3", "D3"])


class PedalingTests(unittest.TestCase):
    def test_harmonies(self):
        self.assertEqual(harmonies(song([C, G, C])), [(0, "C"), (4, "G"), (8, "C")])

    def test_change_in_the_middle_of_a_bar(self):
        half = (C[0][:2] + G[0][:2], C[1][:2] + G[1][:2])
        self.assertEqual(harmonies(song([half, C])), [(0, "C"), (2, "G"), (4, "C")])

    def test_up_with_the_new_harmony_and_down_while_its_bass_is_held(self):
        presses = pedal_times(song([C, G, C]))
        self.assertEqual([up for _, up in presses], [4, 8, 12])
        for (down, _), start in zip(presses, (0, 4, 8)):
            self.assertAlmostEqual(down, start + .15)

    def test_refreshed_every_bar_and_lifted_in_silence(self):
        empty = ([None] * 4, [None] * 4)
        presses = pedal_times(song([C, C, empty, C]))
        self.assertEqual([round(down, 2) for down, _ in presses], [.15, 4.15, 12.15])
        self.assertEqual([up for _, up in presses], [4, 8, 16])

    def test_marks_replace_old_ones_and_keep_the_notes(self):
        score = song([C, G])
        before = score.events()
        for _ in range(2):
            write_pedal(score, pedal_times(score))
            raw = BytesIO()
            score.tree.write(raw)
            score = read_score(BytesIO(raw.getvalue()))
            self.assertEqual(score.events(), before)
            self.assertEqual(score.length, 8)
            self.assertEqual(len(score.pedal_intervals()), 2)

    def test_songs_use_the_method(self):
        for name in ("aline", "nu_nhi_tinh"):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as directory:
                path = ROOT / f"songs/{name}/{name}.musicxml"
                out = Path(directory) / "out.musicxml"
                self.assertEqual(main(["pedal", str(path), "-o", str(out)]), 0)
                old, new = read_score(path), read_score(out)
                self.assertEqual(new.pedal_marks, old.pedal_marks)
                self.assertEqual(new.events(), old.events())

    def test_happy_birthday_keeps_generated_pedal_and_jazz_exceptions(self):
        score = read_score(ROOT / "songs/happy_birthday/happy_birthday.musicxml")
        self.assertEqual(score.pedal_intervals()[20:],
                         [(40.19166666666667, 40.61666666666667),
                          (69.55166666666666, 72.18148148148148)])
        with self.assertRaisesRegex(ValueError, "constant tempo"):
            pedal_times(score)

        part = score.tree.getroot().find("part")
        for measure in part.findall("measure")[18:]:
            part.remove(measure)
        prefix = read_score(BytesIO(ET.tostring(score.tree.getroot())))
        self.assertEqual(prefix.pedal_marks, score.pedal_marks[:40])
        write_pedal(prefix, pedal_times(prefix))
        restored = read_score(BytesIO(ET.tostring(prefix.tree.getroot())))
        self.assertEqual(restored.pedal_marks, score.pedal_marks[:40])
        self.assertEqual(restored.events(), score.events()[:178])

    def test_known_harmonies(self):
        aline = read_score(ROOT / "songs/aline/aline.musicxml")
        self.assertEqual(beats(aline)[:3], [0, Fraction(3, 2), 3])
        self.assertEqual([name for _, name in harmonies(aline)[:4]], ["C", "E7", "F", "G7"])
        score = read_score(ROOT / "songs/nu_nhi_tinh/nu_nhi_tinh.musicxml")
        chords = dict(harmonies(score))
        # Chord labels printed above the inserted intro.
        labels = {30: "Cm", 31: "Gm", 32: "Bb", 33: "Eb", 35: "Fm", 36: "Bb", 37: "Eb"}
        for bar, name in labels.items():
            self.assertEqual(chords[score.measure_offsets[bar - 1]], name)


if __name__ == "__main__":
    unittest.main()
