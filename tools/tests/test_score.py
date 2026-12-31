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

    def test_tempo_change_maps_adjusted_note_endpoints_and_pedal(self):
        root = ET.parse(FIXTURE).getroot()
        measure = root.findall("part/measure")[1]
        measure.insert(0, ET.fromstring('<direction><sound tempo="120"/></direction>'))
        score = read_score(BytesIO(ET.tostring(root)))
        self.assertEqual(score.tempo_changes, ((Fraction(2), Fraction(1, 2)),))
        self.assertEqual(score.measure_starts, [0.0, 1.6])
        events = score.events(0)
        self.assertEqual((events[0]["t"], events[0]["d"]), (-0.0125, 1.6359375))
        self.assertEqual((events[-1]["t"], events[-1]["d"]), (1.6, 1.0))
        with self.assertWarnsRegex(UserWarning, "stop while up"):
            self.assertEqual(score.pedal_intervals(0), [(0.2, 0.8), (0.8, 1.6), (1.85, 2.6)])
        self.assertEqual(score.seconds(Fraction(9, 4)), Fraction(69, 40))
        self.assertEqual(score.quarter_at(Fraction(69, 40)), Fraction(9, 4))

    def test_playback_offsets_and_duplicate_tempo_marks(self):
        metro = ('<direction-type><metronome><beat-unit>quarter</beat-unit>'
                 '<per-minute>135</per-minute></metronome></direction-type>')
        first = (f'<direction>{metro}<offset sound="yes">4</offset>'
                 '<sound tempo="135"><offset>4</offset></sound></direction>')
        duplicate = ('<direction><offset sound="no">2</offset>'
                     '<sound tempo="135"><offset>4</offset></sound></direction>')

        def read(first_mark, second_mark=duplicate):
            parts = ''.join(f'<part id="P{i}"><measure number="1">'
                            f'<attributes><divisions>4</divisions></attributes>{mark}'
                            '<note><rest/><duration>16</duration></note></measure></part>'
                            for i, mark in enumerate((first_mark, second_mark)))
            return read_score(BytesIO(f'<score-partwise>{parts}</score-partwise>'.encode()))

        self.assertEqual(read(first).tempo_changes, ((Fraction(1), Fraction(4, 9)),))
        for conflicting in (first.replace('<offset>4', '<offset>3'),
                            first.replace('tempo="135"', 'tempo="140"'),
                            first.replace('sound="yes"', 'sound="no"')):
            with self.assertRaisesRegex(ValueError, "Conflicting metronome and sound"):
                read(conflicting)

        with self.assertRaisesRegex(ValueError, "Conflicting metronome marks"):
            read(first.replace(metro, metro + metro.replace("135", "140")))

        sound_only = '<direction><offset sound="no">4</offset><sound tempo="135"/></direction>'
        self.assertEqual(read(sound_only, '').spq, Fraction(4, 9))

    def test_pedal(self):
        score = read_score(FIXTURE)
        with self.assertWarnsRegex(UserWarning, "stop while up"):
            self.assertEqual(score.pedal_intervals(), [
                (3.5 + 0.2, 3.5 + 0.8),
                (3.5 + 0.8, 3.5 + 1.6),
                (3.5 + 2.0, 3.5 + 1.6 + 1.6),
            ])

    def test_written_names_follow_first_tied_pitch_and_adjusted_timing(self):
        score = read_score(FIXTURE)
        first = score.attacks[0]
        self.assertEqual(len(first.elements), 2)
        pitch = first.elements[0].find("pitch")
        pitch.find("step").text = "D"
        alter = ET.Element("alter")
        alter.text = "-2"  # D double flat and C sound alike.
        pitch.insert(1, alter)
        score = read_score(BytesIO(ET.tostring(score.tree.getroot())))
        video = score.video_events()
        self.assertEqual([e["name"] for e in video], ["D♭♭", "C", "E", "G", "C"])
        self.assertEqual([{k: v for k, v in e.items() if k != "name"} for e in video],
                         score.events())
        self.assertEqual(video[0]["t"], 3.4875)
        self.assertEqual(video[0]["d"], 1.65)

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

    def test_sheet_text_is_international_or_english(self):
        songs = sorted((Path(__file__).resolve().parents[2] / "songs").glob("*/*.musicxml"))
        self.assertTrue(songs)
        for song in songs:
            for element in ET.parse(song).iter():
                if element.tag in ("work-title", "movement-title"):
                    continue
                for text in (element.text or "", *element.attrib.values()):
                    with self.subTest(song=song.name, text=text):
                        self.assertFalse([c for c in text if c.isalpha() and not c.isascii()])

    def test_aline(self):
        import hashlib

        song = read_score(Path(__file__).resolve().parents[2] / 'songs/aline/aline.musicxml')
        self.assertEqual(song.measure_offsets, [3 * i for i in range(83)])
        self.assertEqual(song.length, 249)
        events = song.events()
        self.assertEqual(len(events), 927)
        self.assertEqual(len(song.pedal_intervals()), 85)
        encoded = json.dumps(events, sort_keys=True, separators=(',', ':')).encode()
        self.assertEqual(hashlib.sha256(encoded).hexdigest(),
                         'e31b1d703c9727de082c5b2936d7f59be21254610906b10228c86888fbd9e7f8')

    def test_happy_birthday(self):
        import hashlib

        path = Path(__file__).resolve().parents[2] / 'songs/happy_birthday/happy_birthday.musicxml'
        song = read_score(path)
        prefix = [0, 1, 4, 7, 10, 13, 16, 19, 22, 25, 27, 31, 35, 39, 43, 47, 51, 55]
        self.assertEqual(song.measure_offsets, prefix + [61] +
                         [63 + 4 * i for i in range(20)])
        self.assertEqual(song.length, 143)
        self.assertEqual(song.tempo_changes, ((Fraction(62), Fraction(4, 9)),))
        events = song.events()
        self.assertEqual(len(events), 445)
        self.assertEqual(len(song.pedal_intervals()), 22)
        for subset, digest in (
            (events[:178], 'd5c0ec558797fb1b7093c3c04d8efcde66949c3e527cf069519fb9c1d162d3b5'),
            (events, '81ed3a29151df9090d859f6d627e10848f6d8842f6bdedbb89cdc221ae1a07b8'),
        ):
            encoded = json.dumps(subset, sort_keys=True, separators=(',', ':')).encode()
            self.assertEqual(hashlib.sha256(encoded).hexdigest(), digest)
