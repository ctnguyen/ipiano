"""Reconcile logical notation attacks with observed performance intervals."""
from collections import Counter
from copy import deepcopy
from fractions import Fraction
from decimal import Decimal, localcontext
import json
from pathlib import Path
import xml.etree.ElementTree as ET

from ..outputs import analysis_dir, refuse_existing
from ..score import read_score

LEAD = 3.5


def describe(a, score):
    start = max(q for q in score.measure_offsets if q <= a.q)
    return dict(measure=a.measure, beat=str(a.q - start + 1), pitch=a.pitch,
                hand=a.hand, onset=str(a.q), duration=str(a.duration))


def midpoint(bounds):
    return sum(bounds) / 2 if bounds is not None and None not in bounds else None


def onset_sort_value(event):
    t = midpoint(event["t"])
    return t if t is not None else float("inf")


def distance(a, event, score):
    t = midpoint(event["t"])
    return abs(float(a.q * score.spq) + LEAD - t) if t is not None else float("inf")


def align(attacks, events, score):
    """Global sequence alignment, counting optimal paths up to two."""
    score.require_constant_tempo("pk merge")
    import numpy as np
    n, m = len(attacks), len(events)
    gap = float(score.spq)
    costs = np.zeros((n + 1, m + 1))
    paths = np.ones((n + 1, m + 1), dtype=np.uint8)
    moves = np.zeros((n + 1, m + 1), dtype=np.uint8)
    minimum_matches = np.zeros((n + 1, m + 1), dtype=np.int32)
    costs[:, 0] = np.arange(n + 1) * gap
    costs[0, :] = np.arange(m + 1) * gap
    moves[1:, 0] = 1
    moves[0, 1:] = 2
    starts = np.array([float(a.q * score.spq) + LEAD for a in attacks])
    times = np.array([onset_sort_value(e) for e in events])
    match_cost = (np.abs(starts[:, None] - times[None, :])
                  + gap * .75 * (np.array([a.pitch for a in attacks])[:, None]
                                 != np.array([e["p"] for e in events])[None, :]))
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            choices = (costs[i-1, j-1] + match_cost[i-1,j-1],
                       costs[i-1, j] + gap, costs[i, j-1] + gap)
            best = min(choices)
            tied = [k for k, c in enumerate(choices) if abs(c-best) < 1e-9]
            costs[i, j] = best
            moves[i, j] = tied[0]
            paths[i, j] = min(2, sum(int(paths[i-(k != 2), j-(k != 1)]) for k in tied))
            minimum_matches[i, j] = min(
                int(minimum_matches[i-(k != 2), j-(k != 1)]) + (k == 0)
                for k in tied)
    pairs, missing, extra = [], [], []
    i, j = n, m
    ambiguous = False
    while i or j:
        move = moves[i, j]
        if move == 0:
            pairs.append((attacks[i-1], events[j-1]))
            i -= 1
            j -= 1
        elif move == 1:
            missing.append(attacks[i-1])
            i -= 1
        else:
            extra.append(events[j-1])
            j -= 1
    # Gap order alone is immaterial. Detect alternate optimal match sets
    # by traversing the optimal-path graph from the terminal cell.
    if paths[n, m] > 1:
        stack, seen, possible = [(n, m)], set(), set()
        while stack:
            i, j = stack.pop()
            if (i, j) in seen:
                continue
            seen.add((i, j))
            best = costs[i, j]
            if i and j:
                cost = costs[i-1, j-1] + match_cost[i-1,j-1]
                if abs(cost-best) < 1e-9:
                    possible.add((i, j))
                    stack.append((i-1, j-1))
            if i and abs(costs[i-1, j]+gap-best) < 1e-9:
                stack.append((i-1, j))
            if j and abs(costs[i, j-1]+gap-best) < 1e-9:
                stack.append((i, j-1))
        if len(possible) > len(pairs) or minimum_matches[n,m] != len(pairs):
            ambiguous = [
                dict(attack=describe(attacks[i-1], score), event=events[j-1])
                for i, j in sorted(possible)
            ]
    return pairs, missing, extra, ambiguous


def set_finger(a, finger):
    for element in a.elements:
        for technical in element.findall("notations/technical"):
            for old in technical.findall("fingering"):
                technical.remove(old)
    first = a.elements[0]
    notations = first.find("notations")
    if notations is None:
        notations = ET.SubElement(first, "notations")
    technical = notations.find("technical")
    if technical is None:
        technical = ET.SubElement(notations, "technical")
    ET.SubElement(technical, "fingering").text = str(finger)
    a.finger = finger


def respell(a, pitch, score):
    from music21 import pitch as mp, key
    fifths = 0
    for part in score.tree.getroot().findall("part"):
        for measure in part.findall("measure"):
            if a.elements[0] in list(measure):
                break
            fifths = int(measure.findtext("attributes/key/fifths", str(fifths)))
        else:
            continue
        fifths = int(measure.findtext("attributes/key/fifths", str(fifths)))
        break
    p = mp.Pitch(pitch)
    if p.accidental:
        alternatives = [p, p.getEnharmonic()]
        signature = key.KeySignature(fifths)
        p = min(alternatives, key=lambda x: abs(x.accidental.alter -
                (signature.accidentalByStep(x.step).alter if signature.accidentalByStep(x.step) else 0)))
    for element in a.elements:
        node = element.find("pitch")
        node.clear()
        ET.SubElement(node, "step").text = p.step
        if p.accidental:
            ET.SubElement(node, "alter").text = str(int(p.accidental.alter))
        ET.SubElement(node, "octave").text = str(p.octave)
        accidental = element.find("accidental")
        if accidental is not None:
            element.remove(accidental)
    a.pitch = pitch


def apply_timing(a, event, score, report):
    score.require_constant_tempo("pk merge")
    # Evaluate the same floating-point operations used by Attack.event and
    # the renderer, including the duration after an onset adjustment.
    first, last = a.elements[0], a.elements[-1]
    first.attrib.pop("attack", None)
    last.attrib.pop("release", None)

    def set_boundary(attr, element, divisions, bounds, base, quarter, rendered):
        target = midpoint(bounds)
        if target is None:
            report.append(dict(kind="unknown_boundary", attack=describe(a, score),
                               boundary=attr))
        elif not bounds[0] <= base <= bounds[1]:
            q = a.q if attr == "attack" else a.q + a.duration
            value = ((Fraction(str(target)) - Fraction(str(LEAD))) / score.spq - q) * divisions
            element.set(attr, format(float(value), ".17g"))
            if not bounds[0] <= rendered() <= bounds[1]:
                value = (quarter(target) - q) * divisions
                with localcontext() as context:
                    context.prec = 40
                    element.set(attr, format(Decimal(value.numerator) / Decimal(value.denominator), "f"))
            if abs(target - base) > float(score.spq) / 4:
                report.append(dict(kind="large_adjustment", attack=describe(a, score),
                                   boundary=attr, seconds=target-base, interval=bounds))

    start = float(a.q * score.spq) + LEAD
    set_boundary("attack", first, a.divisions[0], event["t"], start,
                 lambda target: Fraction.from_float(target - LEAD) / score.spq,
                 lambda: float((a.q + Fraction(first.get("attack", "0")) / a.divisions[0]) * score.spq) + LEAD)
    qs = a.q + Fraction(first.get("attack", "0")) / a.divisions[0]
    start = float(qs * score.spq) + LEAD
    end = start + float((a.q + a.duration - qs) * score.spq)
    set_boundary("release", last, a.divisions[-1], event["e"], end,
                 lambda target: qs + Fraction.from_float(target - start) / score.spq,
                 lambda: start + float((a.q + a.duration + Fraction(last.get("release", "0")) / a.divisions[-1] - qs) * score.spq))


def reconcile(score, events):
    score.require_constant_tempo("pk merge")
    report, changes = [], []
    pairs, missing, extra = [], [], []
    for hand in ("R", "L"):
        aa = sorted((a for a in score.attacks if a.hand == hand), key=lambda a: (a.q,a.pitch))
        ee = sorted((e for e in events if e["hand"] == hand), key=lambda e: (onset_sort_value(e), e["p"]))
        p, m, x, ambiguous = align(aa, ee, score)
        if ambiguous:
            return dict(unresolved=[dict(kind="alignment_ambiguity", hand=hand, candidates=ambiguous)], changes=[], stopped=True)
        pairs.extend(p)
        missing.extend(m)
        extra.extend(x)
    # Unknown hands can be associated only through a unique pitch/time fit.
    for e in (e for e in events if e["hand"] not in ("R","L")):
        candidates = [a for a in missing if a.pitch == e["p"] and distance(a,e,score) < float(score.spq)/2]
        if len(candidates) == 1:
            a = candidates[0]
            missing.remove(a)
            pairs.append((a,e))
        else:
            extra.append(e)
    for a, e in pairs:
        info = describe(a, score)
        if e.get("ambiguous") or e["hand"] is None or e["f"] is None:
            report.append(dict(kind="reader_ambiguity", attack=info, event=e))
            continue
        if a.pitch != e["p"]:
            respell(a,e["p"],score)
            changes.append(dict(kind="pitch", attack=info, pitch=e["p"]))
        set_finger(a,e["f"])
        apply_timing(a,e,score,report)
    for a in missing:
        a.elements[0].attrib.pop("attack", None)
        a.elements[-1].attrib.pop("release", None)
        candidates = [e for e in extra if e["p"] == a.pitch and distance(a,e,score) < float(score.spq)/2]
        wrong = [e for e in candidates if e["hand"] != a.hand and e["hand"] is not None]
        report.append(dict(kind="wrong_staff" if wrong else "no_visible_event",
                           attack=describe(a,score), candidates=candidates,
                           finger=a.finger, timing=[float(a.q*score.spq)+LEAD,
                           float((a.q+a.duration)*score.spq)+LEAD]))
        if a.finger is None:
            report.append(dict(kind="pdf_fingering_required", attack=describe(a, score),
                               source="PDF", reason="No confirmed fingering for unmatched attack"))
    for e in extra:
        location = {}
        t = midpoint(e["t"])
        if t is not None:
            q = (t - LEAD) / float(score.spq)
            index = max((i for i, start in enumerate(score.measure_offsets)
                         if start <= q), default=0)
            measures = score.tree.getroot().findall("part/measure")
            location = dict(measure=measures[index].get("number", str(index+1)),
                            beat=q-float(score.measure_offsets[index])+1)
        report.append(dict(kind="extra_event", event=e, **location,
                           candidates=[describe(a,score) for a in missing
                                       if (distance(a,e,score)<float(score.spq)
                                           or (t is None and a.pitch == e["p"]
                                               and e["hand"] in (None, a.hand)))]))
    return dict(unresolved=report, changes=changes, stopped=False)


def timing_key(a):
    return a.hand,a.pitch,a.q,a.duration


def restore_timing(score, old):
    score.require_constant_tempo("pk merge")
    old.require_constant_tempo("pk merge")
    old_keys = Counter(map(timing_key,old.attacks))
    new_keys = Counter(map(timing_key,score.attacks))
    lookup = {timing_key(a):a for a in old.attacks}
    unresolved = []
    for a in score.attacks:
        k = timing_key(a)
        if old_keys[k] == new_keys[k] == 1:
            source = lookup[k]
            for attr, index in (("attack",0),("release",-1)):
                value = source.elements[index].get(attr)
                a.elements[index].attrib.pop(attr,None)
                if value is not None:
                    converted = Fraction(value)*a.divisions[index]/source.divisions[index]
                    a.elements[index].set(attr, value if a.divisions[index]==source.divisions[index] else format(float(converted),".17g"))
        else:
            a.elements[0].attrib.pop("attack", None)
            a.elements[-1].attrib.pop("release", None)
            unresolved.append(dict(kind="unmatched_edited_attack", attack=describe(a,score)))
    for a in old.attacks:
        if (old_keys[timing_key(a)] != 1 or new_keys[timing_key(a)] != 1) and any(
            attr in element.attrib for element in a.elements for attr in ("attack","release")):
            unresolved.append(dict(kind="unrestored_old_timing", attack=describe(a,old)))
    root = score.tree.getroot()
    identification = root.find("identification")
    if identification is None:
        identification = ET.Element("identification")
        root.insert(list(root).index(root.find("part-list")), identification)
    misc = identification.find("miscellaneous")
    if misc is not None:
        identification.remove(misc)
    old_misc = old.tree.getroot().find("identification/miscellaneous")
    if old_misc is not None:
        identification.append(deepcopy(old_misc))
    score.metadata = old.metadata.copy()
    return dict(unresolved=unresolved, changes=[], stopped=False)


def merge(score_path, out, *, events=None, timing_from=None, allow_unresolved=False):
    out = Path(out)
    report_path = out.with_suffix(".report.json")
    refuse_existing([out,report_path])
    score = read_score(score_path, require_fingering=False)
    report = (restore_timing(score,read_score(timing_from,require_fingering=False))
              if timing_from else reconcile(score,events))
    out.parent.mkdir(parents=True, exist_ok=True)
    with report_path.open("x") as stream:
        json.dump(report,stream,indent=2)
    if report["stopped"] or (report["unresolved"] and not allow_unresolved):
        print(f"Unresolved reconciliation: {report_path}")
        return 1
    with out.open("xb") as stream:
        score.tree.write(stream,encoding="utf-8",xml_declaration=True)
    print(out)
    return 0


def run(args):
    if bool(args.events) == bool(args.timing_from):
        raise ValueError("Specify events or --timing-from")
    events = json.loads(Path(args.events).read_text()) if args.events else None
    return merge(args.score,args.out or analysis_dir(args.score)/"merged.musicxml",
                 events=events,timing_from=args.timing_from,allow_unresolved=args.allow_unresolved)


def reverse(args):
    from .omr import omr
    from .read_video import read_video
    out = Path(args.out)
    notation = out.with_suffix(".omr.musicxml")
    events_path = out.with_suffix(".events.json")
    refuse_existing([out,notation,events_path,out.with_suffix(".report.json")])
    omr(args.pdf,notation)
    events = read_video(args.video)
    with events_path.open("x") as stream:
        json.dump(events,stream,indent=2)
    return merge(notation,out,events=events,allow_unresolved=args.allow_unresolved)
