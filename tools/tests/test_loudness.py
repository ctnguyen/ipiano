from io import BytesIO
from pathlib import Path
import unittest

from pianokit.generator.loudness import read_strengths
from pianokit.generator.voices import key_actions
from pianokit.score import read_score

ROOT = Path(__file__).resolve().parents[2]


def mark(name):
    return f"<direction><direction-type><dynamics><{name}/></dynamics></direction-type></direction>"


def wedge(kind):
    return f"<direction><direction-type><wedge type='{kind}'/></direction-type></direction>"


def note(pitch, attributes="", chord=False):
    return (f"<note{attributes}>{'<chord/>' if chord else ''}<pitch><step>{pitch[0]}</step>"
            f"<octave>{pitch[1]}</octave></pitch><duration>1</duration><notations><technical>"
            "<fingering>1</fingering></technical></notations></note>")


def song(right, left=""):
    """One long bar of quarter notes at 60 to the minute."""
    head = "<attributes><divisions>1</divisions></attributes><direction><sound tempo='60'/></direction>"
    return read_score(BytesIO(f"<score-partwise><part id='R'><measure number='1'>{head}{right}</measure></part>"
                              f"<part id='L'><measure number='1'>{left}</measure></part>"
                              "</score-partwise>".encode()))


def strengths(score):
    found = read_strengths(score)
    return [found[k] for k in sorted(found)]


class LoudnessTests(unittest.TestCase):
    def test_a_score_without_marks_leaves_the_rule_of_the_voice(self):
        self.assertEqual(read_strengths(song(note("C5"))), {})
        for name in ("nu_nhi_tinh", "happy_birthday"):
            self.assertEqual(read_strengths(read_score(ROOT / f"songs/{name}/{name}.musicxml")), {})

    def test_marks_hold_until_the_next_one(self):
        score = song(mark("p") + note("C5") + note("D5") + mark("ff") + note("E5") + note("F5"))
        self.assertEqual(strengths(score), [64, 64, 114, 114])

    def test_hairpin_grows_evenly(self):
        score = song(mark("p") + note("C5") + wedge("crescendo") + note("C5") * 4 + wedge("stop")
                     + mark("f") + note("C5"))
        found = strengths(score)
        self.assertEqual((found[0], found[1], found[-1]), (64, 64, 100))
        self.assertEqual(found, sorted(found))
        self.assertGreater(found[3], found[2])

    def test_hairpin_uses_elapsed_time_across_a_tempo_change(self):
        score = song(mark("p") + wedge("crescendo") + note("C5")
                     + '<direction><sound tempo="120"/></direction>'
                     + note("D5") + note("E5") + wedge("stop") + mark("f") + note("F5"))
        self.assertEqual(strengths(score), [64, 83, 93, 100])

    def test_tune_leads(self):
        score = song(mark("mf") + note("E5") + note("C5", chord=True), mark("mf") + note("C2"))
        found = {p: v for (_, p, _), v in read_strengths(score).items()}
        self.assertEqual(found, {76: 88, 72: 66, 36: 66})

    def test_own_dynamics_of_a_note(self):
        """The MusicXML attribute is a percentage of strength 90, and wins over the passage."""
        score = song(mark("ff") + note("C5", " dynamics='50'") + note("D5"))
        self.assertEqual(strengths(score), [45, 114])
        self.assertEqual(strengths(song(note("C5", " dynamics='50'") + note("D5"))), [45])

    def test_voice_plays_the_strengths(self):
        score = song(mark("p") + note("C5"))
        actions = key_actions(score.events(), [], True, read_strengths(score))
        self.assertEqual(actions[0][3], 64)
        self.assertEqual(key_actions(score.events(), [], True)[0][3], 88)


if __name__ == "__main__":
    unittest.main()
