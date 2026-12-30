"""Live round trips through the public generator and reverse commands."""

from collections import Counter
from contextlib import closing
from dataclasses import replace
from fractions import Fraction
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import wave

import numpy as np

from pianokit.cli import main
from pianokit.external import find_program, ProgramNotFound
from pianokit.generator import video
from pianokit.outputs import song_title
from pianokit.score import read_score
from pianokit.utilities.media import iter_frames, video_info, video_layout
from pianokit.utilities.read_video import COLS, LUMA, THR, read_video

ROOT = Path(__file__).resolve().parents[2]  # repository root (songs/, output/)
TESTS = Path(__file__).resolve().parent


def notation(score):
    return Counter((a.q, a.duration, a.pitch, a.hand, a.finger,
                    tuple(Fraction(element.findtext("duration")) / divisions
                          for element, divisions in zip(a.elements, a.divisions)))
                   for a in score.attacks)


def layout(score):
    measures = score.tree.getroot().find("part").findall("measure")
    signature = None
    result = []
    for measure in measures:
        time = measure.find("attributes/time")
        if time is not None:
            signature = (time.findtext("beats"), time.findtext("beat-type"))
        page_break = measure.find("print[@new-page='yes']") is not None
        system_break = measure.find("print[@new-system='yes']") is not None
        result.append((signature, system_break or page_break, page_break))
    return result


class RoundTripChecks:
    def require_programs(self):
        for program in ("musescore", "audiveris", "ffmpeg", "ffprobe"):
            try:
                find_program(program)
            except ProgramNotFound as error:
                self.skipTest(str(error))

    def roundtrip(self, source):
        self.require_programs()
        original = read_score(source)
        scratch = ROOT / "output" / "tests"
        scratch.mkdir(parents=True, exist_ok=True)
        # Retain diagnostics even when recognition or reconciliation fails.
        directory = Path(tempfile.mkdtemp(prefix="roundtrip-", dir=scratch))
        self.assertEqual(main(["generate", str(source), "--out", str(directory),
                               "--voice", "synth"]), 0)
        pdf, = directory.glob("*.pdf")
        video, = directory.glob("*.mp4")
        recovered_path = directory / "recovered.musicxml"
        status = self.reverse(pdf, video, recovered_path)
        report = json.loads(recovered_path.with_suffix(".report.json").read_text())
        observed = json.loads(recovered_path.with_suffix(".events.json").read_text())
        with self.subTest(gate="source event intervals"):
            self.assert_events(original.events(), observed)
        self.assertEqual(len(report["unresolved"]), 0,
                         f"Unresolved reconciliation: {directory / 'recovered.report.json'}")
        self.assertFalse(report["stopped"])
        self.assertEqual(status, 0)
        recovered = read_score(recovered_path)
        self.assertEqual(original.measure_offsets, recovered.measure_offsets)
        self.assertEqual(original.spq, recovered.spq)
        self.assertEqual(notation(original), notation(recovered))
        self.assertEqual(layout(original), layout(recovered))
        self.assert_events(recovered.events(), observed)

    def reverse(self, pdf, video, recovered_path):
        return main(["reverse", "--pdf", str(pdf), "--video", str(video),
                     "-o", str(recovered_path)])

    def assert_events(self, events, observed):
        self.assertEqual(len(events), len(observed))
        remaining = list(observed)
        for event in events:
            matches = [note for note in remaining
                       if (note["p"], note["hand"], note["f"]) ==
                       (event["p"], event["hand"], event["f"])
                       and None not in note["t"] + note["e"]
                       and note["t"][0] <= event["t"] <= note["t"][1]
                       and note["e"][0] <= event["t"] + event["d"] <= note["e"][1]]
            self.assertEqual(len(matches), 1, f"Event: {event}; matches: {matches}")
            remaining.remove(matches[0])


class FixtureRoundTrip(RoundTripChecks, unittest.TestCase):
    def test_roundtrip(self):
        source = TESTS / "data/roundtrip.musicxml"
        with patch.object(video, "render_video", wraps=video.render_video) as render:
            self.roundtrip(source)
        events, _, _, _, _, style, guide = render.call_args.args
        score = read_score(source)
        self.assertEqual(events, score.video_events(style.lead_in))
        self.assertEqual(guide.style.title, song_title(source, score))
        self.assertIs(guide.events, events)
        path = render.call_args.args[4]
        self.assertGreater(guide.style.fall_height, style.fall_height)
        self.assertEqual(video_layout(path), (2, guide.style.fall_height))
        self.assertEqual(video_info(path), (*guide.size, style.fps))

    def test_encoded_title_stays_below_reader_threshold(self):
        for program in ("ffmpeg", "ffprobe"):
            try:
                find_program(program)
            except ProgramNotFound as error:
                self.skipTest(str(error))
        style = replace(video.DEFAULT_STYLE, title="Nữ Nhi Tình", lead_in=0, tail=0.25)
        with tempfile.TemporaryDirectory() as directory:
            audio = Path(directory) / "silence.wav"
            with wave.open(str(audio), "wb") as wav:
                wav.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
                wav.writeframes(bytes(4000))
            path = Path(directory) / "titled.mp4"
            video.render_video([], (), (), audio, path, style)
            with closing(iter_frames(path)) as frames:
                _, frame = next(frames)
            ink = np.any(style.backdrop[:, COLS] != video.DEFAULT_STYLE.backdrop[:, COLS],
                         axis=2)
            luma = frame[:style.fall_height, COLS] @ LUMA
            self.assertGreater(float(luma[ink].max()), 25)
            self.assertLess(float(luma[ink].max()), THR[True][0])
            self.assertEqual(read_video(path), [])

    def test_missing_program_skip(self):
        with patch.dict(os.environ, {"PATH": "/missing"}, clear=True):
            with self.assertRaisesRegex(unittest.SkipTest, "Install MuseScore"):
                self.roundtrip(TESTS / "data/roundtrip.musicxml")


class ReviewedCorrectionTests(unittest.TestCase):
    def test_corrections_are_guarded_by_recognition(self):
        from tests.integration.song_corrections import corrected_measures, digest, local_notes

        score = read_score(TESTS / "data/roundtrip.musicxml")
        raw = local_notes(score)
        rows = [dict(measure=i, recognized=i, expected=digest(notes),
                     remove=[], add=[], layout=signature)
                for i, (notes, signature) in enumerate(zip(raw, layout(score)), 1)]
        removed = next(iter(raw[0]))
        rows[0]["remove"] = [removed]
        replacement = (*removed[:2], removed[2] + 1, *removed[3:])
        rows[0]["add"] = [replacement]
        corrected = corrected_measures(score, rows)
        self.assertEqual(corrected[0], raw[0] - Counter([removed]) + Counter([replacement]))
        self.assertEqual(corrected[1:], raw[1:])
        rows[0]["expected"] = "unexpected"
        with self.assertRaisesRegex(ValueError, "Recognition differs"):
            corrected_measures(score, rows)

    def test_only_reviewed_reader_flags_are_resolved(self):
        from tests.integration.song_corrections import resolve_flags

        event = dict(p=60, hand="R", f=1, t=[3.5, 3.5], e=[4.0, 4.0],
                     ambiguous=True, flags=["end_frame_undecided"])
        review = dict(measure="1", event=dict(p=60, hand="R", f=1, t=3.5, d=.5),
                      flags=["end_frame_undecided"])
        resolve_flags([event], [review])
        self.assertFalse(event["ambiguous"])
        event["ambiguous"] = True
        event["flags"] = ["hand_conflict"]
        with self.assertRaisesRegex(ValueError, "Unexpected reader conflict"):
            resolve_flags([event], [review])

    def test_pdf_correction_guard_ignores_metadata_but_rejects_content(self):
        try:
            import fitz
        except ImportError:
            self.skipTest("Install PyMuPDF to check PDF content")
        from tests.integration.pdf_checks import pdf_fingerprint, verify_pdf_identity
        from tests.integration.song_corrections import correct

        scratch = ROOT / "output" / "tests"
        scratch.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=scratch) as directory:
            directory = Path(directory)
            original = directory / "original.pdf"
            metadata_edit = directory / "metadata.pdf"
            content_edit = directory / "changed.pdf"
            with fitz.open() as document:
                page = document.new_page()
                page.insert_text((60, 60), "1")
                document.save(original)
                document.set_metadata({"title": "Different title", "creationDate": "D:20261219000000"})
                document.save(metadata_edit)
                page.insert_text((90, 60), "2")
                document.save(content_edit)
            expected = pdf_fingerprint(original)
            verify_pdf_identity(metadata_edit, expected)
            with self.assertRaisesRegex(ValueError, "PDF content differs"):
                verify_pdf_identity(content_edit, expected)
            # The actual correction entry point must reject a foreign PDF
            # before attempting to read recognition or write corrections.
            with self.assertRaisesRegex(ValueError, "PDF content differs"):
                correct(content_edit, directory / "absent.xml", directory / "absent.json",
                        directory / "correction.xml", directory / "resolved.json")
            self.assertFalse((directory / "correction.xml").exists())
            self.assertFalse((directory / "resolved.json").exists())
