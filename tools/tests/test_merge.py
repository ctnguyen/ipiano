import unittest
from pathlib import Path
from copy import deepcopy
from io import BytesIO
import xml.etree.ElementTree as ET

from tests.test_read_video import read_events

from pianokit.score import read_score
from pianokit.utilities.merge import reconcile, restore_timing, align, apply_timing
from fractions import Fraction

FIXTURE = Path(__file__).parent / "data/read_video.musicxml"


def observed(a, score):
    e = a.event(score.spq, 3.5)
    return dict(p=e["p"], hand=e["hand"], f=e["f"],
                t=[e["t"]-.001,e["t"]+.001],
                e=[e["t"]+e["d"]-.001,e["t"]+e["d"]+.001],
                ambiguous=False)


class MergeTests(unittest.TestCase):
    def test_adjusted_onset_exact_release(self):
        score = read_score(FIXTURE)
        attack = score.attacks[0]
        attack.q, attack.duration = Fraction(223, 2), Fraction(1, 2)
        attack.finger = 4
        event = {"t": [92.68613445378152, 92.68627450980391],
                 "e": [93.1, 93.1]}
        report = []
        apply_timing(attack, event, score, report)
        actual = attack.event(score.spq, 3.5)
        self.assertLessEqual(event["t"][0], actual["t"])
        self.assertLessEqual(actual["t"], event["t"][1])
        self.assertEqual(actual["t"] + actual["d"], 93.1)
        self.assertFalse(report)

    def test_ties_pitch_and_timing(self):
        score = read_score(FIXTURE)
        events = [observed(a,score) for a in score.attacks]
        attributes = score.tree.getroot().find("part/measure/attributes")
        ET.SubElement(ET.SubElement(attributes, "key"), "fifths").text = "-3"
        events[2]["p"] = 63
        result = reconcile(score,events)
        self.assertFalse(result["unresolved"])
        self.assertEqual(len(result["changes"]),1)
        for a in score.attacks:
            self.assertIsNotNone(a.elements[0].find("notations/technical/fingering"))
            for element in a.elements[1:]:
                self.assertIsNone(element.find("notations/technical/fingering"))
                self.assertNotIn("attack",element.attrib)
            for element in a.elements[:-1]:
                self.assertNotIn("release",element.attrib)
        self.assertNotIn("attack",score.attacks[-1].elements[0].attrib)
        serialized = read_score(BytesIO(ET.tostring(score.tree.getroot())))
        corrected = next(a for a in serialized.attacks if a.pitch == 63)
        self.assertEqual(corrected.elements[0].findtext("pitch/step"), "E")
        self.assertEqual(corrected.elements[0].findtext("pitch/alter"), "-1")
        tied = next(a for a in serialized.attacks if a.pitch == 60 and a.hand == "R" and a.q == 0)
        self.assertEqual(tied.elements[0].get("attack"), "-0.125")
        self.assertAlmostEqual(float(tied.elements[-1].get("release")), -0.375)
        event = tied.event(serialized.spq, 3.5)
        self.assertAlmostEqual(event["t"], sum(events[0]["t"])/2)
        self.assertAlmostEqual(event["t"]+event["d"], sum(events[0]["e"])/2)

    def test_missing_wrong_staff_and_ambiguity(self):
        score = read_score(FIXTURE)
        events = [observed(a,score) for a in score.attacks]
        events[0]["ambiguous"] = True
        events[2]["hand"] = "R"
        events.pop()
        result = reconcile(score,events)
        kinds = {r["kind"] for r in result["unresolved"]}
        self.assertTrue({"reader_ambiguity","wrong_staff","no_visible_event","extra_event"} <= kinds)

    def test_alignment_tie(self):
        score = read_score(FIXTURE)
        a = score.attacks[0]
        e = observed(a,score)
        self.assertTrue(align([a,deepcopy(a)],[e],score)[3])

    def test_restore(self):
        old = read_score(FIXTURE)
        edited = read_score(FIXTURE)
        for a in edited.attacks:
            for element in a.elements:
                element.attrib.pop("attack",None)
                element.attrib.pop("release",None)
        edited.attacks[0].elements[0].find("notations/technical/fingering").text = "4"
        edited.attacks[1].pitch += 1
        result = restore_timing(edited,old)
        self.assertEqual(edited.attacks[0].elements[0].get("attack"),"-0.125")
        self.assertEqual(edited.attacks[0].elements[0].findtext("notations/technical/fingering"),"4")
        self.assertIsNone(edited.attacks[1].elements[0].get("attack"))
        self.assertEqual(len(result["unresolved"]),2)

    def test_repeated_pitch_and_hidden_attack(self):
        source = read_score(FIXTURE.with_name("hidden_attack.musicxml"))
        events = read_events(source.events())
        self.assertEqual([(e["p"], e["hand"], e["f"]) for e in events],
                         [(60, "L", 5), (62, "R", 2)])
        self.assertFalse(any(e["ambiguous"] for e in events))
        # OMR ignores printed fingering, so recover it explicitly from the PDF.
        hidden = next(a for a in source.attacks if a.hand == "R" and a.pitch == 60)
        hidden.finger = None
        hidden.elements[0].find("notations/technical").remove(
            hidden.elements[0].find("notations/technical/fingering"))
        result = reconcile(source, events)
        self.assertEqual({r["kind"] for r in result["unresolved"]},
                         {"no_visible_event", "pdf_fingering_required"})
        item = next(r for r in result["unresolved"] if r["kind"] == "no_visible_event")
        self.assertEqual(item["attack"]["pitch"], 60)
        self.assertEqual(item["attack"]["hand"], "R")
        self.assertEqual(item["timing"], [3.5, 4.0])
        self.assertIsNone(item["finger"])
        recovery = next(r for r in result["unresolved"] if r["kind"] == "pdf_fingering_required")
        self.assertEqual(recovery["attack"], item["attack"])
        self.assertEqual(recovery["source"], "PDF")

    def test_incomplete_reader_intervals(self):
        score = read_score(FIXTURE)
        events = [observed(a, score) for a in score.attacks]
        events[0].update(t=[None, None], ambiguous=True, flags=["onset_unread"])
        events[1].update(e=[events[1]["e"][0], None], ambiguous=True, flags=["end_unread"])
        events[-1].update(e=[None, events[-1]["e"][1]])
        result = reconcile(score, events)
        self.assertFalse(result["stopped"])
        items = result["unresolved"]
        self.assertTrue(any(r["kind"] == "extra_event" and r["event"] == events[0] for r in items))
        self.assertTrue(any(r["kind"] == "reader_ambiguity" and r["event"] == events[1] for r in items))
        self.assertTrue(any(r["kind"] == "unknown_boundary" and r["boundary"] == "release" for r in items))

    def test_restore_all_after_finger_edit(self):
        old = read_score(FIXTURE)
        edited = read_score(FIXTURE)
        for a in edited.attacks:
            for element in a.elements:
                element.attrib.pop("attack",None)
                element.attrib.pop("release",None)
        edited.tree.getroot().remove(edited.tree.getroot().find("identification"))
        edited.attacks[0].elements[0].find("notations/technical/fingering").text = "5"
        self.assertFalse(restore_timing(edited,old)["unresolved"])
        for a,b in zip(edited.attacks,old.attacks):
            for x,y in zip(a.elements,b.elements):
                self.assertEqual(x.attrib,y.attrib)
        self.assertEqual(edited.attacks[0].elements[0].findtext("notations/technical/fingering"),"5")
        self.assertEqual(edited.tree.getroot().findtext("identification/miscellaneous/miscellaneous-field"),
                         "ReaderExposed")
