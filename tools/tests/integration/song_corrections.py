"""Apply the reviewed PDF recognition corrections for the song integration test."""

from bisect import bisect_right
from collections import Counter
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

from pianokit.score import read_score, _walk_part
from tests.test_roundtrip_fixture import layout
from .pdf_checks import verify_pdf_identity

CORRECTIONS = Path(__file__).parents[1] / "data/song_omr_corrections.json"


def local_notes(score):
    measures = [Counter() for _ in score.measure_offsets]
    parts = score.tree.getroot().findall("part")
    for index, part in enumerate(parts):
        notes, offsets, *_ = _walk_part(part, index, len(parts) == 1)
        for q, duration, pitch, hand, _, element, _ in notes:
            measure = bisect_right(offsets, q) - 1
            ties = element.findall("tie") + element.findall("notations/tied")
            kinds = ",".join(sorted({tie.get("type") for tie in ties}))
            measures[measure][(str(q - offsets[measure]), str(duration),
                               pitch, hand, kinds)] += 1
    return measures


def digest(notes):
    encoded = json.dumps(sorted(notes.elements()), separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def corrected_measures(score, rows):
    recognized = local_notes(score)
    if len(recognized) != sum(row["recognized"] is not None for row in rows):
        raise ValueError("Unexpected number of recognized measures")
    result = []
    recognized_layout = layout(score)
    for row in rows:
        index = row["recognized"]
        notes = recognized[index - 1].copy() if index else Counter()
        if index:
            signature, system, page = recognized_layout[index - 1]
            expected_signature, expected_system, expected_page = row["layout"]
            if (system, page) != (expected_system, expected_page):
                raise ValueError(f"Unexpected layout in measure {row['measure']}")
            if tuple(expected_signature) != signature and row["measure"] not in (28, 29):
                raise ValueError(f"Unexpected time signature in measure {row['measure']}")
        if digest(notes) != row["expected"]:
            raise ValueError(f"Recognition differs from reviewed measure {row['measure']}")
        notes.subtract(map(tuple, row["remove"]))
        if any(count < 0 for count in notes.values()):
            raise ValueError("Correction removes an absent note")
        notes.update(map(tuple, row["add"]))
        result.append(+notes)
    return result


def add(parent, tag, value=None, **attrs):
    element = ET.SubElement(parent, tag, attrs)
    if value is not None:
        element.text = str(value)
    return element


def write_notation(measures, rows, tempo, output):
    """Serialize the corrected local note records with explicit measure clocks."""
    root = ET.Element("score-partwise", version="4.0")
    part_list = add(root, "part-list")
    divisions = 10080
    names = ("C", "D", "D", "E", "E", "F", "G", "G", "A", "A", "B", "B")
    alterations = (0, -1, 0, -1, 0, 0, -1, 0, -1, 0, -1, 0)
    for hand in ("R", "L"):
        add(add(part_list, "score-part", id=hand), "part-name", "Piano")
        part = add(root, "part", id=hand)
        for records, row in zip(measures, rows):
            measure = add(part, "measure", number=str(row["measure"]))
            signature, system, page = row["layout"]
            if page:
                add(measure, "print", **{"new-page": "yes"})
            elif system:
                add(measure, "print", **{"new-system": "yes"})
            attrs = add(measure, "attributes")
            add(attrs, "divisions", divisions)
            time = add(attrs, "time")
            add(time, "beats", signature[0])
            add(time, "beat-type", signature[1])
            if row["measure"] == 1:
                add(measure, "direction").append(ET.Element("sound", tempo=str(tempo)))
            extent = Fraction(signature[0]) * 4 / int(signature[1])
            # Each note occupies its own voice, with an explicit cursor reset.
            for voice, (q, duration, pitch, staff, ties) in enumerate(
                    sorted(records.elements()), 1):
                if staff != hand:
                    continue
                start, length = Fraction(q), Fraction(duration)
                if start:
                    add(add(measure, "forward"), "duration", int(start * divisions))
                note = add(measure, "note")
                p = add(note, "pitch")
                add(p, "step", names[pitch % 12])
                if alterations[pitch % 12]:
                    add(p, "alter", alterations[pitch % 12])
                add(p, "octave", pitch // 12 - 1)
                add(note, "duration", int(length * divisions))
                for kind in filter(None, ties.split(",")):
                    add(note, "tie", type=kind)
                add(note, "voice", voice)
                add(add(measure, "backup"), "duration", int((start + length) * divisions))
            add(add(measure, "forward"), "duration", int(extent * divisions))
    ET.ElementTree(root).write(output, encoding="utf-8", xml_declaration=True)


def resolve_flags(events, reviewed):
    """Accept only the exact conflicts previously resolved against the PDF."""
    for item in reviewed:
        reference = item["event"]
        matches = [e for e in events if e["ambiguous"]
                   and e["flags"] == item["flags"]
                   and (e["p"], e["hand"], e["f"]) ==
                   (reference["p"], reference["hand"], reference["f"])
                   and e["t"][0] <= reference["t"] <= e["t"][1]
                   and e["e"][0] <= reference["t"] + reference["d"] <= e["e"][1]]
        if len(matches) != 1:
            raise ValueError(f"Unexpected reader conflict in measure {item['measure']}")
        matches[0]["ambiguous"] = False
    if any(e["ambiguous"] for e in events):
        raise ValueError("Unreviewed reader conflicts remain")


def correct(pdf, omr_path, events_path, notation_path, resolved_path):
    ledger = json.loads(CORRECTIONS.read_text())
    verify_pdf_identity(pdf, ledger["pdf_fingerprint"])
    score = read_score(omr_path, require_fingering=False)
    measures = corrected_measures(score, ledger["measures"])
    write_notation(measures, ledger["measures"], ledger["tempo"], notation_path)
    events = json.loads(events_path.read_text())
    resolve_flags(events, ledger["flags"])
    resolved_path.write_text(json.dumps(events, indent=2))
