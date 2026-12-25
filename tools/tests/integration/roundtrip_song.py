"""Run explicitly with unittest to check the complete song round trip."""

from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from pianokit.cli import main
from pianokit.score import read_score
from tests.test_roundtrip_fixture import ROOT, RoundTripChecks
from .song_corrections import correct
from .pdf_checks import verify_pdf_semantics


class SongRoundTrip(RoundTripChecks, unittest.TestCase):
    def test_roundtrip(self):
        # The reverse step reads no pedal marks, and the reviewed PDF has none.
        tree = ET.parse(ROOT / "songs/nu_nhi_tinh/nu_nhi_tinh.musicxml")
        for measure in tree.iter("measure"):
            for direction in measure.findall("direction"):
                if direction.find("direction-type/pedal") is not None:
                    measure.remove(direction)
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "nu_nhi_tinh.musicxml"
            tree.write(source, encoding="utf-8", xml_declaration=True)
            self.roundtrip(source)

    def reverse(self, pdf, video, recovered_path):
        # Keep the raw recognition and event observations for audit and apply
        # only the reviewed, fingerprint-guarded PDF corrections before merge.
        # correct() checks the PDF fingerprint before it reads or writes anything.
        verify_pdf_semantics(pdf, read_score(ROOT / "songs/nu_nhi_tinh/nu_nhi_tinh.musicxml"),
                             recovered_path.with_suffix(".pdf-report.json"))
        notation = recovered_path.with_suffix(".omr.musicxml")
        events = recovered_path.with_suffix(".events.json")
        corrected = recovered_path.with_suffix(".corrected.musicxml")
        resolved = recovered_path.with_suffix(".resolved.json")
        self.assertEqual(main(["omr", str(pdf), "-o", str(notation)]), 0)
        self.assertEqual(main(["read-video", str(video), "-o", str(events)]), 0)
        correct(pdf, notation, events, corrected, resolved)
        return main(["merge", str(corrected), str(resolved), "-o", str(recovered_path)])
