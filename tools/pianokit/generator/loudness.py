"""How strongly each note is played, read from the standard MusicXML marks of the score.

- Dynamics (p, mf, ff ...) set the level of a passage, and hairpins move evenly to the next mark.
- The "dynamics" attribute of a note gives the loudness of that note alone, in percent of MIDI
  strength 90, as MusicXML defines it. It wins over the level of the passage.
"""
from bisect import bisect_right
from fractions import Fraction

LEVELS = dict(ppp=-40, pp=-34, p=-24, mp=-12, mf=0, f=12, ff=26, fff=32)
FORTE = 90                  # MIDI strength of a note marked dynamics="100"
TUNE = 88                   # MIDI strength of the tune at mf
WEAKEST, STRONGEST = 18, 120
EARLY = .12                 # seconds; a mark also holds for notes played just ahead of it
TOGETHER = .12              # seconds; right-hand notes this close at both ends are one chord


def key(event):
    return round(event["t"], 4), event["p"], event["hand"]


def _marks(score):
    """Dynamics as (quarter, level) and hairpins as (start, end), in order."""
    levels, wedges = [], []
    for part in score.tree.getroot().findall("part"):
        divisions, opened = 1, None
        for measure, cursor in zip(part.findall("measure"), score.measure_offsets):
            for item in measure:
                if item.tag == "attributes":
                    divisions = int(item.findtext("divisions", str(divisions)))
                elif item.tag in ("backup", "forward", "note") and item.find("chord") is None:
                    length = Fraction(item.findtext("duration", "0")) / divisions
                    cursor += -length if item.tag == "backup" else length
                elif item.tag == "direction":
                    q = cursor + Fraction(item.findtext("offset", "0")) / divisions
                    levels += [(q, LEVELS[mark.tag]) for mark in item.findall("direction-type/dynamics/*")
                               if mark.tag in LEVELS]
                    for wedge in item.findall("direction-type/wedge"):
                        if wedge.get("type") in ("crescendo", "diminuendo"):
                            opened = q
                        elif wedge.get("type") == "stop" and opened is not None:
                            wedges.append((opened, q))
                            opened = None
    return sorted(set(levels)), sorted(wedges)


def _curve(score, lead_in):
    """(seconds, level) points: level between marks, moving evenly through a hairpin."""
    levels, wedges = _marks(score)

    def seconds(q):
        return float(q * score.spq) + lead_in

    points, last = [], None
    for q, new in levels:
        if last is None:
            points.append((seconds(q) - EARLY, new))
        else:
            before, level = last
            wedge = next((w for w in wedges if before <= w[0] and w[1] <= q), None)
            start, end = (seconds(wedge[0]), seconds(wedge[1]) - EARLY) if wedge else (seconds(q) - EARLY,) * 2
            points += [(start, level), (end, new)]
        last = q, new
    return points


def _level(points, t):
    i = bisect_right([p[0] for p in points], t)
    if i == 0:
        return points[0][1]
    if i == len(points):
        return points[-1][1]
    (a, x), (b, y) = points[i - 1], points[i]
    return x if a == b else x + (y - x) * (t - a) / (b - a)


def read_strengths(score, lead_in=3.5):
    """MIDI strength of each note the score says something about, by key(event)."""
    curve = _curve(score, lead_in)
    notes = [(attack.event(score.spq, lead_in), attack.elements[0].get("dynamics"))
             for attack in score.attacks]
    right = [event for event, _ in notes if event["hand"] == "R"]
    strengths = {}
    for event, own in notes:
        if own is not None:
            strength = float(own) * FORTE / 100
            strengths[key(event)] = min(127, max(1, round(strength)))
            continue
        if not curve:
            continue
        level = _level(curve, event["t"])
        if event["hand"] == "L":
            strength = (66 if event["p"] < 48 else 56) + .75 * level
        else:
            end = event["t"] + event["d"]
            top = max(e["p"] for e in right if e is event or (
                abs(e["t"] - event["t"]) < TOGETHER and abs(e["t"] + e["d"] - end) < TOGETHER))
            if event["p"] == top:
                strength = TUNE + level
            else:                       # an octave supports the tune more than an inner note
                strength = (74 if top - event["p"] == 12 else 66) + .8 * level
        strengths[key(event)] = min(STRONGEST, max(WEAKEST, round(strength)))
    return strengths
