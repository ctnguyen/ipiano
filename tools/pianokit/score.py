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

    def event(self, spq: Fraction, lead_in: float, *, seconds=None) -> dict:
        if self.finger is None:
            raise ValueError(f"Missing fingering in measure {self.measure}, "
                             f"{self.hand} pitch {self.pitch}")
        start = self.q + Fraction(self.elements[0].get("attack", "0")) / self.divisions[0]
        end = (self.q + self.duration
               + Fraction(self.elements[-1].get("release", "0")) / self.divisions[-1])
        clock = seconds if seconds is not None else lambda q: q * spq
        start, end = clock(start), clock(end)
        if end <= start:
            raise ValueError(f"Nonpositive performance duration in measure {self.measure}")
        return dict(t=float(start) + lead_in, d=float(end - start),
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

    tempo_changes: tuple[tuple[Fraction, Fraction], ...] = ()

    def require_constant_tempo(self, operation):
        if self.tempo_changes:
            raise ValueError(f"{operation} requires a constant tempo")

    def seconds(self, q):
        """Convert a quarter position to elapsed seconds, keeping exact arithmetic."""
        elapsed, previous, spq = Fraction(0), Fraction(0), self.spq
        for boundary, following in self.tempo_changes:
            if q < boundary:
                break
            elapsed += (boundary - previous) * spq
            previous, spq = boundary, following
        return elapsed + (q - previous) * spq

    def quarter_at(self, seconds):
        previous, spq = Fraction(0), self.spq
        for boundary, following in self.tempo_changes:
            when = self.seconds(boundary)
            if seconds < when:
                break
            previous, spq = boundary, following
        return previous + (seconds - self.seconds(previous)) / spq

    def event(self, attack, lead_in):
        return attack.event(self.spq, lead_in, seconds=self.seconds)

    @property
    def measure_starts(self) -> list[float]:
        return [float(self.seconds(q)) for q in self.measure_offsets]

    def events(self, lead_in: float = 3.5) -> list[dict]:
        return self._events(lead_in)

    def video_events(self, lead_in: float = 3.5) -> list[dict]:
        return self._events(lead_in, written_names=True)

    def _events(self, lead_in, written_names=False):
        events = []
        for attack in self.attacks:
            event = self.event(attack, lead_in)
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
            t = float(self.seconds(q)) + lead_in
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


def _tempo_at(item, cursor, divisions):
    units = {"whole": 4, "half": 2, "quarter": 1, "eighth": Fraction(1, 2),
             "16th": Fraction(1, 4), "32nd": Fraction(1, 8)}
    offset = item.find("offset") if item.tag == "direction" else None
    q = cursor
    if offset is not None and offset.get("sound") == "yes":
        q += Fraction(offset.text) / divisions
    printed = None
    for mark in item.findall("direction-type/metronome[per-minute]"):
        unit = units[mark.findtext("beat-unit")]
        dots = len(mark.findall("beat-unit-dot"))
        found = (q, Fraction(mark.findtext("per-minute")) * unit * (2 - Fraction(1, 2**dots)))
        if printed is not None and printed != found:
            raise ValueError(f"Conflicting metronome marks at quarter {cursor}")
        printed = found

    sound = item if item.tag == "sound" else item.find("sound")
    if sound is None or "tempo" not in sound.attrib:
        return printed
    offset = sound.findtext("offset")
    sound_q = q if offset is None else cursor + Fraction(offset) / divisions
    playback = (sound_q, Fraction(sound.get("tempo")))
    if printed is not None and printed != playback:
        raise ValueError(f"Conflicting metronome and sound tempo marks at quarter {cursor}")
    return playback


def _tempo_map(marks):
    by_position = {}
    for q, bpm in marks:
        if bpm <= 0 or q < 0:
            raise ValueError("Tempo must be positive and at a nonnegative position")
        if by_position.setdefault(q, bpm) != bpm:
            raise ValueError(f"Conflicting tempos at quarter {q}")
    initial = spq = 60 / by_position.pop(Fraction(0), Fraction(120))
    changes = []
    for q, bpm in sorted(by_position.items()):
        following = 60 / bpm
        if following != spq:
            changes.append((q, following))
            spq = following
    return initial, tuple(changes)


def _walk_part(part, part_index, single_part):
    """Collect individual note elements at absolute quarter-note positions."""
    start = Fraction(0)
    divisions = 1
    notes, measures, pedals, tempos = [], [], [], []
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
            elif item.tag in ("direction", "sound"):
                q = cursor + Fraction(item.findtext("offset", "0")) / divisions
                tempo = _tempo_at(item, cursor, divisions)
                if tempo is not None:
                    tempos.append(tempo)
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
    return notes, measures, pedals, tempos, start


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
    notes, pedals, tempos = [], [], []
    measures = []
    length = Fraction(0)
    for index, part in enumerate(parts):
        part_notes, part_measures, part_pedals, part_tempos, part_end = _walk_part(part, index, len(parts) == 1)
        notes.extend(part_notes)
        pedals.extend(part_pedals)
        tempos.extend(part_tempos)
        if index == 0:
            measures = part_measures
        length = max(length, part_end)
    metadata = {item.get("name"): item.text or "" for item in
                root.findall("identification/miscellaneous/miscellaneous-field")}
    spq, changes = _tempo_map(tempos)
    return Score(tree, _consolidate(notes, require_fingering), spq, measures,
                 sorted(set(pedals), key=lambda mark: (mark[0], mark[1] != "stop", mark[1])),
                 metadata, length, changes)


def run(args):
    print(json.dumps(read_score(args.song).events(), indent=2))
