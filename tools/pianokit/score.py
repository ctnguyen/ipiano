"""Read partwise MusicXML without changing notation or performance decimals."""

from dataclasses import dataclass, field
from fractions import Fraction
import json
import warnings
import xml.etree.ElementTree as ET


@dataclass
class Attack:
    q: Fraction
    duration: Fraction
    pitch: int
    hand: str
    finger: int | None
    measure: str
    elements: list[ET.Element] = field(default_factory=list)
    divisions: list[int] = field(default_factory=list)

    def event(self, spq: Fraction, lead_in: float) -> dict:
        if self.finger is None:
            raise ValueError(f"Missing fingering in measure {self.measure}, "
                             f"{self.hand} pitch {self.pitch}")
        start = self.q + Fraction(self.elements[0].get("attack", "0")) / self.divisions[0]
        end = (self.q + self.duration
               + Fraction(self.elements[-1].get("release", "0")) / self.divisions[-1])
        if end <= start:
            raise ValueError(f"Nonpositive performance duration in measure {self.measure}")
        return dict(t=float(start * spq) + lead_in, d=float((end - start) * spq),
                    p=self.pitch, hand=self.hand, f=self.finger)


@dataclass
class Score:
    tree: ET.ElementTree
    attacks: list[Attack]
    spq: Fraction
    measure_offsets: list[Fraction]
    pedal_marks: list[tuple[Fraction, str]]
    metadata: dict[str, str]
    length: Fraction = Fraction(0)      # end of the last measure, in quarters

    @property
    def measure_starts(self) -> list[float]:
        return [float(q * self.spq) for q in self.measure_offsets]

    def events(self, lead_in: float = 3.5) -> list[dict]:
        return self._events(lead_in)

    def video_events(self, lead_in: float = 3.5) -> list[dict]:
        return self._events(lead_in, written_names=True)

    def _events(self, lead_in, written_names=False):
        events = []
        for attack in self.attacks:
            event = attack.event(self.spq, lead_in)
            if written_names:
                pitch = attack.elements[0].find("pitch")
                alter = int(pitch.findtext("alter", "0"))
                event["name"] = pitch.findtext("step").upper() + "♯" * alter + "♭" * -alter
            events.append(event)
        return sorted(events, key=lambda e: (e["t"], e["p"], e["hand"] != "R",
                                             e["d"], e["f"]))

    def pedal_intervals(self, lead_in: float = 3.5) -> list[tuple[float, float]]:
        intervals = []
        down = None
        for q, kind in self.pedal_marks:
            t = float(q * self.spq) + lead_in
            if down is not None:
                intervals.append((down, t))
            elif kind == "stop":
                warnings.warn("Pedal stop while up", stacklevel=2)
            down = None if kind == "stop" else t
        if down is not None:
            end = max((e["t"] + e["d"] for e in self.events(lead_in)), default=down)
            if end > down:
                intervals.append((down, end))
        return intervals


def _pitch(note):
    pitch = note.find("pitch")
    step = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
    return (12 * (int(pitch.findtext("octave")) + 1)
            + step[pitch.findtext("step")] + int(pitch.findtext("alter", "0")))


def _tempo(root):
    units = {"whole": 4, "half": 2, "quarter": 1, "eighth": Fraction(1, 2),
             "16th": Fraction(1, 4), "32nd": Fraction(1, 8)}
    marks = root.findall(".//metronome")
    tempos = set()
    for mark in marks:
        rate = mark.findtext("per-minute")
        if rate is not None:
            unit = units[mark.findtext("beat-unit")]
            dots = len(mark.findall("beat-unit-dot"))
            tempos.add(Fraction(rate) * unit * (2 - Fraction(1, 2**dots)))
    if not tempos:
        tempos = {Fraction(sound.get("tempo")) for sound in root.findall(".//sound")
                  if sound.get("tempo")}
    if len(tempos) > 1:
        raise ValueError("Only a constant tempo is supported")
    bpm = next(iter(tempos), Fraction(120))
    if bpm <= 0:
        raise ValueError("Tempo must be positive")
    return 60 / bpm


def _walk_part(part, part_index, single_part):
    """Collect individual note elements at absolute quarter-note positions."""
    start = Fraction(0)
    divisions = 1
    notes, measures, pedals = [], [], []
    for measure in part.findall("measure"):
        measures.append(start)
        cursor = extent = chord_start = start
        number = measure.get("number", str(len(measures)))
        for item in measure:
            if item.tag == "attributes":
                divisions = int(item.findtext("divisions", str(divisions)))
                if divisions <= 0:
                    raise ValueError("Divisions must be positive")
            elif item.tag in ("backup", "forward"):
                delta = Fraction(item.findtext("duration")) / divisions
                cursor += delta if item.tag == "forward" else -delta
                extent = max(extent, cursor)
            elif item.tag == "direction":
                q = cursor + Fraction(item.findtext("offset", "0")) / divisions
                for pedal in item.findall("direction-type/pedal"):
                    kind = pedal.get("type")
                    if kind in ("start", "change", "stop"):
                        pedals.append((q, kind))
            elif item.tag == "note":
                duration = Fraction(item.findtext("duration", "0")) / divisions
                if item.find("chord") is None:
                    chord_start = cursor
                    cursor += duration
                extent = max(extent, chord_start + duration, cursor)
                if item.find("pitch") is None or duration <= 0:
                    if "attack" in item.attrib or "release" in item.attrib:
                        raise ValueError("Timing attribute on non-playing note")
                    continue
                staff = item.findtext("staff", "1")
                hand = "R" if (staff == "1" if single_part else part_index == 0) else "L"
                notes.append((chord_start, duration, _pitch(item), hand,
                              number, item, divisions))
        start = extent
    return notes, measures, pedals, start


def _consolidate(notes, require_fingering):
    attacks = []
    pending = {}
    for q, duration, pitch, hand, measure, element, divisions in sorted(
            notes, key=lambda note: note[0]):
        key = pitch, hand
        ties = {tie.get("type") for tie in element.findall("tie")}
        ties.update(tie.get("type") for tie in element.findall("notations/tied"))
        previous = pending.get(key)
        continuation = ("stop" in ties or "continue" in ties)
        if continuation and previous is not None and previous.q + previous.duration == q:
            attack = previous
            attack.duration += duration
        else:
            finger = element.findtext("notations/technical/fingering")
            attack = Attack(q, duration, pitch, hand,
                            int(finger) if finger is not None else None, measure)
            attacks.append(attack)
        attack.elements.append(element)
        attack.divisions.append(divisions)
        if "start" in ties or "continue" in ties:
            pending[key] = attack
        else:
            pending.pop(key, None)
    for attack in attacks:
        for index, element in enumerate(attack.elements):
            for attr, allowed in (("attack", index == 0),
                                  ("release", index == len(attack.elements) - 1)):
                if attr in element.attrib:
                    if not allowed:
                        raise ValueError(f"{attr} on incorrect tie element in measure {attack.measure}")
                    Fraction(element.get(attr))
        if require_fingering and attack.finger is None:
            raise ValueError(f"Missing fingering in measure {attack.measure}, "
                             f"{attack.hand} pitch {attack.pitch}")
    return attacks


def read_score(path, *, require_fingering=True) -> Score:
    """Load a score; reconciliation may explicitly permit missing fingers."""
    tree = ET.parse(path)
    root = tree.getroot()
    if root.tag != "score-partwise":
        raise ValueError("Expected partwise MusicXML")
    parts = root.findall("part")
    if not 1 <= len(parts) <= 2:
        raise ValueError("Expected one or two piano parts")
    notes, pedals = [], []
    measures = []
    length = Fraction(0)
    for index, part in enumerate(parts):
        part_notes, part_measures, part_pedals, part_end = _walk_part(part, index, len(parts) == 1)
        notes.extend(part_notes)
        pedals.extend(part_pedals)
        if index == 0:
            measures = part_measures
        length = max(length, part_end)
    metadata = {item.get("name"): item.text or "" for item in
                root.findall("identification/miscellaneous/miscellaneous-field")}
    return Score(tree, _consolidate(notes, require_fingering), _tempo(root), measures,
                 sorted(set(pedals), key=lambda mark: (mark[0], mark[1] != "stop", mark[1])),
                 metadata, length)


def run(args):
    print(json.dumps(read_score(args.song).events(), indent=2))
