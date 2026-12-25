"""Content and semantic checks for the reviewed MuseScore engraving."""

from bisect import bisect_right
from collections import Counter, defaultdict
import hashlib
import json

from pianokit.score import _walk_part
from tests.test_roundtrip_fixture import layout


def pdf_fingerprint(path):
    """Hash ordered page geometry and rendered RGB content, excluding PDF metadata."""
    import fitz

    digest = hashlib.sha256()
    with fitz.open(path) as document:
        for page in document:
            pixels = page.get_pixmap(dpi=144, colorspace=fitz.csRGB, alpha=False)
            digest.update(f"{page.rect.width}:{page.rect.height}:{pixels.width}:{pixels.height}\n".encode())
            digest.update(pixels.samples)
    return digest.hexdigest()


def verify_pdf_identity(path, expected):
    if pdf_fingerprint(path) != expected:
        raise ValueError("PDF content differs from the reviewed engraving")


def expected_notes(score):
    notes = defaultdict(list)
    parts = score.tree.getroot().findall("part")
    for index, part in enumerate(parts):
        items, offsets, *_ = _walk_part(part, index, len(parts) == 1)
        for q, _, pitch, hand, _, element, _ in items:
            measure = bisect_right(offsets, q) - 1
            spelling = element.find("pitch")
            diatonic = int(spelling.findtext("octave")) * 7 + "CDEFGAB".index(
                spelling.findtext("step"))
            notes[measure + 1].append(dict(
                onset=float(q - offsets[measure]), hand=hand, pitch=pitch,
                diatonic=diatonic, finger=element.findtext("notations/technical/fingering"),
                note_type=element.findtext("type")))
    return notes


def page_symbols(page):
    """Extract staff segments, noteheads, finger digits and system numbers."""
    staves = defaultdict(list)
    for drawing in page.get_drawings():
        items, rect = drawing["items"], drawing["rect"]
        if (len(items) == 5 and rect.width > 10 and abs(rect.height - 20.16) < .1
                and all(item[0] == "l" and abs(item[1].y - item[2].y) < .01
                        for item in items)):
            staves[round(rect.y0, 2)].append((rect.x0, rect.x1))
    heads, digits, starts = [], [], []
    for block in page.get_text("rawdict")["blocks"]:
        for line in block.get("lines", []):
            for span in line["spans"]:
                chars = span["chars"]
                value = "".join(char["c"] for char in chars)
                if "Italic" in span["font"] and value.isdigit():
                    starts.append((span["origin"][1], int(value)))
                for char in chars:
                    x, y = char["origin"]
                    value = char["c"]
                    if span["font"] == "Leland" and value in "\ue0a2\ue0a3\ue0a4":
                        heads.append((x, y, value))
                    if span["font"] == "Edwin-Roman" and abs(span["size"] - 8) < .1 and value in "12345":
                        digits.append((x, y, value))
    return staves, heads, digits, sorted(starts)


def associate_heads(expected, staves, starts, heads):
    import numpy as np
    from scipy.optimize import linear_sum_assignment

    levels = sorted(staves)
    if len(levels) != 2 * len(starts):
        raise AssertionError("Unexpected number of staff systems")
    candidates = []
    for index, (_, start) in enumerate(starts):
        top, bottom = levels[2 * index:2 * index + 2]
        for offset, (left, right) in enumerate(sorted(staves[top])):
            measure = start + offset
            for note in expected[measure]:
                base = top if note["hand"] == "R" else bottom
                bottom_pitch = 30 if note["hand"] == "R" else 18
                y = base + 20.16 - (note["diatonic"] - bottom_pitch) * 2.52
                candidates.append(dict(note, measure=measure, system=start,
                                       y=y, left=left, right=right))
    if len(candidates) != len(heads):
        raise AssertionError(f"Expected {len(candidates)} noteheads, found {len(heads)}")
    costs = np.array([
        [1000 * max(note["left"] - x, 0, x - note["right"])
         + 100 * abs(y - note["y"])
         + abs((x - note["left"]) / (note["right"] - note["left"])
               - (note["onset"] + .2) / 4)
         for x, y, _ in heads] for note in candidates])
    rows, columns = linear_sum_assignment(costs)
    matched = []
    types = {"whole": "\ue0a2", "half": "\ue0a3"}
    for i, j in zip(rows, columns):
        note = candidates[i]
        x, y, glyph = heads[j]
        if (abs(y - note["y"]) >= .6
                or max(note["left"] - x, 0, x - note["right"]) >= .1
                or glyph != types.get(note["note_type"], "\ue0a4")):
            raise AssertionError(f"Notehead mismatch: {note}, actual {(x, y, glyph)}")
        matched.append(dict(note, x=x, head_y=y, glyph=glyph))
    return matched


def associate_digits(heads, digits):
    import numpy as np
    from scipy.optimize import linear_sum_assignment

    fingered = [head for head in heads if head["finger"] is not None]
    if len(fingered) != len(digits):
        raise AssertionError(f"Expected {len(fingered)} fingering digits, found {len(digits)}")
    costs = np.array([[8 * abs(x - (head["x"] + 1)) + abs(y - head["head_y"])
                       for x, y, _ in digits] for head in fingered])
    rows, columns = linear_sum_assignment(costs)
    for i, j in zip(rows, columns):
        x, y, value = digits[j]
        fingered[i].update(digit_x=x, digit_y=y, pdf_finger=value)
    groups = defaultdict(list)
    for head in fingered:
        groups[head["measure"], head["hand"], head["onset"]].append(head)
    # Preserve the vertical order of chord digits, including stacked seconds.
    for group in groups.values():
        labels = sorted((head["digit_y"], head["digit_x"], head["pdf_finger"])
                        for head in group)
        for head, (y, x, value) in zip(sorted(group, key=lambda h: h["head_y"]), labels):
            head.update(digit_x=x, digit_y=y, pdf_finger=value)
    return fingered



# These whole-note chord offsets were visually checked on the reviewed PDF.
# The content fingerprint ensures that the review applies to this engraving.
REVIEWED_CHORDS = {(1, "L", 0), (3, "L", 0), (66, "R", 0), (66, "L", 0)}


def check_digit_ambiguities(fingered, page, page_number, evidence_dir):
    """Require review of close competing onsets or digits outside the chord span."""
    import fitz

    groups = defaultdict(list)
    for head in fingered:
        groups[head["measure"], head["hand"], head["onset"]].append(head)
    reviewed = set()
    for key, group in groups.items():
        alternatives = [head for head in fingered
                        if head["system"] == group[0]["system"]
                        and head["hand"] == key[1] and head not in group]
        labels = sorted(head["digit_y"] for head in group)
        if any(right - left < .1 for left, right in zip(labels, labels[1:])):
            raise AssertionError(f"Ambiguous vertical chord labels: {key}")
        for head in group:
            nearest = min(abs(head["digit_x"] - (member["x"] + 1)) for member in group)
            if any(abs(head["digit_x"] - (other["x"] + 1)) <= nearest + .1
                   for other in alternatives):
                raise AssertionError(f"Ambiguous digit association: {key}, pitch {head['pitch']}")
            outside = max(min(member["x"] + 1 for member in group) - head["digit_x"],
                          0, head["digit_x"] - max(member["x"] + 1 for member in group))
            if len(group) > 1 and outside > .25:
                if key not in REVIEWED_CHORDS:
                    raise AssertionError(f"Unreviewed chord digit offset: {key}")
                head["visual_review"] = "Whole-note chord digit offset reviewed against PDF crop"
                reviewed.add(key)
        if key in reviewed:
            x = [value for head in group for value in (head["x"], head["digit_x"])]
            y = [value for head in group for value in (head["head_y"], head["digit_y"])]
            clip = fitz.Rect(min(x) - 14, min(y) - 15, max(x) + 20, max(y) + 15)
            crop = evidence_dir / f"review-page-{page_number}-measure-{key[0]}-{key[1]}.png"
            page.get_pixmap(matrix=fitz.Matrix(3, 3), clip=clip).save(crop)
            for head in group:
                head["review_crop"] = crop.name
    return reviewed

def verify_pdf_semantics(pdf, score, report_path):
    """Check the actual vector PDF and retain every note/digit association."""
    import fitz

    expected = expected_notes(score)
    expected_pages = []
    for measure, (_, system, page) in enumerate(layout(score), 1):
        if measure == 1 or page:
            expected_pages.append([measure])
        elif system:
            expected_pages[-1].append(measure)
    report = []
    reviewed = set()
    with fitz.open(pdf) as document:
        if len(document) != 7 or len(document) != len(expected_pages):
            raise AssertionError(f"Expected seven pages, got {len(document)}")
        for index, page in enumerate(document):
            staves, heads, digits, starts = page_symbols(page)
            if index == 0:
                starts.insert(0, (0, 1))
            actual_starts = [number for _, number in starts]
            if actual_starts != expected_pages[index]:
                raise AssertionError(f"Page {index + 1} system starts: {actual_starts}")
            matched = associate_heads(expected, staves, starts, heads)
            fingered = associate_digits(matched, digits)
            for head in fingered:
                if head["finger"] != head["pdf_finger"]:
                    raise AssertionError(f"Printed fingering mismatch on page {index + 1}: {head}")
            reviewed.update(check_digit_ambiguities(fingered, page, index + 1, report_path.parent))
            # Preliminary check, independent of the one-to-one association:
            # each digit counts for the system of its nearest printed notehead.
            # (A vertical split between staves fails for ledger-line notes.)
            nearest = {(x, y): min(matched, key=lambda head: (x - head["x"] - 1) ** 2
                                   + (y - head["head_y"]) ** 2)["system"]
                       for x, y, _ in digits}
            printed = Counter((nearest[x, y], value) for x, y, value in digits)
            specified = Counter((head["system"], head["finger"]) for head in matched
                                if head["finger"] is not None)
            if printed != specified:
                raise AssertionError(f"Page {index + 1} system digit multisets differ: "
                                     f"{printed - specified} / {specified - printed}")
            for head in fingered:
                if nearest[head["digit_x"], head["digit_y"]] != head["system"]:
                    raise AssertionError(f"Digit associated across systems: {head}")
            report.append(dict(page=index + 1, system_starts=actual_starts,
                               noteheads=len(matched), fingers=len(fingered),
                               associations=matched))
    if reviewed != REVIEWED_CHORDS:
        raise AssertionError(f"Reviewed chord offsets differ: {reviewed}")
    if sum(page["noteheads"] for page in report) != sum(map(len, expected.values())):
        raise AssertionError("Some score notes are absent from the PDF")
    report_path.write_text(json.dumps(report, indent=2))
    return report
