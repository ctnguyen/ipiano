"""Place damper-pedal marks by rule: legato (syncopated) pedaling.

1. Find the harmonies. Beats are grouped into segments and each segment is matched with a
   chord template, after the segment scoring of Pardo and Birmingham (2002), "Algorithms for
   Chordal Analysis": evidence for the chord, minus notes outside it, minus missing chord notes.
2. Change the pedal with each harmony, and at least once per measure: up exactly when the first
   note of the new harmony is struck, down again just after, while its bass is still held.
3. Lift the pedal in a long silence and when the last note ends.
"""
from bisect import bisect_right
from fractions import Fraction
import xml.etree.ElementTree as ET

TEMPLATES = {"": (0, 4, 7), "m": (0, 3, 7), "7": (0, 4, 7, 10), "m7": (0, 3, 7, 10),
             "maj7": (0, 4, 7, 11), "dim": (0, 3, 6)}
PENALTY = {"": 0, "m": 0, "7": .1, "m7": .5, "maj7": .5, "dim": .4}   # per beat
NAMES = "C Db D Eb E F Gb G Ab A Bb B".split()
CHANGE_COST = .6            # per harmony; keeps a passing note from becoming a chord
BASS_IS_ROOT = 1.0          # evidence per beat, as strong as a note held through it
OFF_ROOT_CHANGE = 1.0       # a harmony normally arrives with its own bass
WEAK_BEAT = .8              # a harmony normally changes at the start or middle of a bar
LONGEST = 16                # beats in one harmony
DOWN_AFTER = .15            # seconds between lift and press
SHORTEST_LIFT = .08
CATCH = .03                 # the bass is still held this long after the press
GRID = 96                   # marks per quarter


def beats(score):
    """Notated beat positions; 6/8 and the like count dotted quarters."""
    part = score.tree.getroot().find("part")
    ends = score.measure_offsets[1:] + [score.length]
    result, beat = [], Fraction(1)
    for measure, start, end in zip(part.findall("measure"), score.measure_offsets, ends):
        time = measure.find("attributes/time")
        if time is not None:
            count, unit = int(time.findtext("beats")), int(time.findtext("beat-type"))
            beat = Fraction(4, unit) * (3 if unit >= 8 and count % 3 == 0 else 1)
        while start < end:
            result.append(start)
            start += beat
    return result


def _strong(score, starts):
    """Mark the beats at the start and in the middle of each measure."""
    offsets = score.measure_offsets
    result, count = [], {}
    places = [bisect_right(offsets, q) - 1 for q in starts]
    for place in places:
        count[place] = count.get(place, 0) + 1
    for i, (q, place) in enumerate(zip(starts, places)):
        number = i - places.index(place)
        result.append(number == 0 or number * 2 == count[place])
    return result


def _slots(score, starts):
    """Pitch-class weights and bass pitch class of every beat."""
    slots = []
    ends = starts[1:] + [score.length]
    for start, end in zip(starts, ends):
        weights, low = {}, None
        for a in score.attacks:
            overlap = min(end, a.q + a.duration) - max(start, a.q)
            if overlap <= 0:
                continue
            weight = max(.25, float(overlap / (end - start)))
            weights[a.pitch % 12] = max(weight, weights.get(a.pitch % 12, 0))
            if low is None or a.pitch < low:
                low = a.pitch
        slots.append((weights, None if low is None else low % 12))
    return slots


def harmonies(score):
    """Return (start in quarters, chord name) for every change of harmony."""
    starts = beats(score)
    slots = _slots(score, starts)
    chords = [(root, kind, {(root + i) % 12 for i in shape})
              for kind, shape in TEMPLATES.items() for root in range(12)]
    strong = _strong(score, starts)
    best = [(0.0, None, None)] + [(float("-inf"), None, None)] * len(slots)
    for first in range(len(slots)):
        for root, kind, tones in chords:
            total = 0.0 if slots[first][1] == root else -OFF_ROOT_CHANGE
            total -= 0 if strong[first] else WEAK_BEAT
            seen = set()
            for last in range(first, min(len(slots), first + LONGEST)):
                weights, bass = slots[last]
                total += sum(w if pc in tones else -w for pc, w in weights.items())
                seen |= tones & weights.keys()
                total += (BASS_IS_ROOT if bass == root else 0) - PENALTY[kind]
                value = (best[first][0] + total - (len(tones) - len(seen))
                         - CHANGE_COST)
                if value > best[last + 1][0]:
                    best[last + 1] = value, first, NAMES[root] + kind
    result, at = [], len(slots)
    while at:
        _, first, name = best[at]
        result.append((starts[first], name))
        at = first
    result.reverse()
    return [c for i, c in enumerate(result) if not i or c[1] != result[i - 1][1]]


def pedal_times(score):
    """Pedal presses as (down, up) in seconds from the start of the music."""
    score.require_constant_tempo("pk pedal")
    events = score.events(0)
    struck = {}
    for a in score.attacks:
        t = a.event(score.spq, 0)["t"]
        struck[a.q] = min(t, struck.get(a.q, t))
    positions = sorted(struck)
    changes = {q for q, _ in harmonies(score)} | set(score.measure_offsets)
    lifts = set()
    limits = sorted(changes) + [score.length]
    for q, end in zip(limits, limits[1:]):
        i = bisect_right(positions, q - Fraction(1, GRID))
        if i < len(positions) and positions[i] < end:
            lifts.add(struck[positions[i]])
    # A silence of more than one beat ends the pedal; it returns with the next note.
    silences, sounding = [], events[0]["t"] + events[0]["d"]
    beat = float((beats(score)[1] - beats(score)[0]) * score.spq)
    for event in events[1:]:
        if event["t"] - sounding > beat:
            silences.append((sounding, event["t"]))
            lifts.add(event["t"])
        sounding = max(sounding, event["t"] + event["d"])
    lifts = sorted(lifts)
    result = []
    for t, following in zip(lifts, lifts[1:] + [sounding]):
        bass = min((e for e in events if -.02 <= e["t"] - t <= .1), key=lambda e: e["p"])
        down = t + max(SHORTEST_LIFT, min(DOWN_AFTER, bass["t"] + bass["d"] - CATCH - t))
        up = min([following] + [a for a, b in silences if t < a < following])
        if up - down >= .15:
            result.append((down, up))
    return result


def write_pedal(score, presses):
    """Replace every pedal mark of the score, leaving its notes untouched."""
    score.require_constant_tempo("pk pedal")
    root = score.tree.getroot()
    for measure in root.iter("measure"):
        for direction in measure.findall("direction"):
            kind = direction.find("direction-type/pedal")
            if kind is not None:
                measure.remove(direction)
    marks = []
    for press in presses:
        for t, kind in zip(press, ("start", "stop")):
            marks.append((Fraction(round(Fraction(t) / score.spq * GRID), GRID), kind))
    limit = score.length - Fraction(1, GRID)
    marks = [(min(max(q, Fraction(0)), limit), kind) for q, kind in marks]
    part = root.findall("part")[-1]
    single = len(root.findall("part")) == 1
    divisions = 1
    offsets = score.measure_offsets + [score.length]
    for index, measure in enumerate(part.findall("measure")):
        divisions = int(measure.findtext("attributes/divisions", str(divisions)))
        stripped = _strip_moves(measure)
        cursor = 0
        for item in measure:
            step = int(item.findtext("duration", "0"))
            if item.tag == "backup":
                cursor -= step
            elif item.tag == "forward" or (item.tag == "note" and item.find("chord") is None):
                cursor += step
        length = int((offsets[index + 1] - offsets[index]) * divisions)
        new = []

        def move(to):
            nonlocal cursor
            if to != cursor:
                element = ET.Element("backup" if to < cursor else "forward")
                ET.SubElement(element, "duration").text = str(abs(to - cursor))
                new.append(element)
                cursor = to

        for q, kind in marks:
            if not offsets[index] <= q < offsets[index + 1]:
                continue
            position = (q - offsets[index]) * divisions
            move(int(position))
            direction = ET.Element("direction", placement="below")
            ET.SubElement(ET.SubElement(direction, "direction-type"), "pedal", type=kind, line="yes")
            if position % 1:
                raise ValueError(f"Divisions must be a multiple of {GRID} for pedal marks")
            if single:
                ET.SubElement(direction, "staff").text = "2"
            new.append(direction)
        if new or stripped:
            move(length)
        barline = next((i for i, item in enumerate(measure) if item.tag == "barline"
                        and item.get("location", "right") == "right"), len(measure))
        for offset, element in enumerate(new):
            ET.indent(element, "  ", 3)
            element.tail = "\n      "
            measure.insert(barline + offset, element)
        if len(measure):
            for item in measure[:-1]:
                item.tail = "\n      "
            measure[-1].tail = "\n    "
    score.pedal_marks = marks
    return score


def _strip_moves(measure):
    """Drop the trailing cursor moves that only served removed marks."""
    items = [item for item in measure if item.tag != "barline"]
    count = len(items)
    while items and items[-1].tag in ("backup", "forward"):
        measure.remove(items.pop())
    return len(items) < count


def run(args):
    from pathlib import Path
    from ..outputs import analysis_dir, refuse_existing
    from ..score import read_score
    out = Path(args.out or analysis_dir(args.score) / "pedaled.musicxml")
    refuse_existing([out])
    score = read_score(args.score)
    before = score.events()
    write_pedal(score, pedal_times(score))
    if score.events() != before:
        raise ValueError("Pedal marks changed the notes")
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("xb") as stream:
        score.tree.write(stream, encoding="utf-8", xml_declaration=True)
    if args.chords:
        for q, name in harmonies(score):
            bar = bisect_right(score.measure_offsets, q)
            print(f"{bar}\t{float(q - score.measure_offsets[bar - 1]):g}\t{name}")
    print(out)
