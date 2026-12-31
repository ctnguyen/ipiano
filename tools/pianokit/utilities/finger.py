"""Assign fingers without rewriting notation or performance timing."""
from pathlib import Path

from ..outputs import analysis_dir, refuse_existing
from ..score import read_score
from .fingering import assign_fingering, chord_states
import xml.etree.ElementTree as ET


def feasible_parts(pitches, hand):
    if chord_states(pitches, hand):
        return [pitches]
    gaps = [b - a for a, b in zip(pitches, pitches[1:])]
    cut = gaps.index(max(gaps)) + 1
    return feasible_parts(pitches[:cut], hand) + feasible_parts(pitches[cut:], hand)


def set_finger(attack, finger):
    attack.finger = finger
    for element in attack.elements:
        for technical in element.findall("notations/technical"):
            for finger in technical.findall("fingering"):
                technical.remove(finger)
    element = attack.elements[0]
    notations = element.find("notations")
    if notations is None:
        notations = ET.SubElement(element, "notations")
    technical = notations.find("technical")
    if technical is None:
        technical = ET.SubElement(notations, "technical")
    ET.SubElement(technical, "fingering").text = str(attack.finger)


def finger_score(score, replace=False):
    score.require_constant_tempo("pk finger")
    for hand in ("R", "L"):
        groups = {}
        for attack in score.attacks:
            if attack.hand == hand:
                groups.setdefault(attack.q, []).append(attack)
        events, owners = [], []
        for q, attacks in sorted(groups.items()):
            pitches = sorted({a.pitch for a in attacks})
            for index, subset in enumerate(feasible_parts(pitches, hand)):
                events.append(dict(t=float(q * score.spq) + .03 * index,
                                   d=max(float(a.duration * score.spq) for a in attacks),
                                   pitches=subset))
                owners.append((attacks, subset))
        if not events:
            continue
        for (attacks, pitches), fingers in zip(owners, assign_fingering(events, hand)):
            mapping = dict(zip(pitches, fingers))
            for attack in attacks:
                if attack.pitch not in mapping or (attack.finger is not None and not replace):
                    continue
                set_finger(attack, mapping[attack.pitch])
    return score


def run(args):
    out = Path(args.out or analysis_dir(args.score) / "fingered.musicxml")
    refuse_existing([out])
    score = finger_score(read_score(args.score, require_fingering=False), args.replace)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("xb") as stream:
        score.tree.write(stream, encoding="utf-8", xml_declaration=True)
    print(out)
