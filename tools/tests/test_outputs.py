from datetime import date
from pathlib import Path
import unittest
from unittest.mock import patch

from pianokit.outputs import analysis_dir, dated_targets, downloads_dir, refuse_existing


class OutputTests(unittest.TestCase):
    def test_names(self):
        self.assertEqual(dated_targets("songs/example.musicxml", "Example",
                                       date_string="20261213"), {
            "pdf": Path("output/example/Example_20261213.pdf"),
            "video": Path("output/example/Example_20261213.mp4"),
        })

    def test_defaults_and_selection(self):
        self.assertEqual(dated_targets("example.musicxml", out="custom", video=False),
                         {"pdf": Path(f"custom/example_{date.today():%Y%m%d}.pdf")})
        self.assertEqual(analysis_dir("source/example.mp4"), Path("output/analysis/example"))
        self.assertEqual(downloads_dir(), Path("output/downloads"))

    def test_invalid_dates(self):
        for stamp in ("20260230", "2026-12-13", "2026121", ""):
            with self.subTest(stamp=stamp), self.assertRaises(ValueError):
                dated_targets("example.musicxml", date_string=stamp)

    def test_preflight_refuses_before_write(self):
        with patch.object(Path, "exists", lambda path: path.suffix == ".mp4"), \
                patch.object(Path, "is_symlink", return_value=False), \
                patch.object(Path, "mkdir") as mkdir, \
                patch.object(Path, "open") as open_file:
            targets = dated_targets("example.musicxml", date_string="20261213")
            with self.assertRaisesRegex(FileExistsError, "example_20261213.mp4"):
                refuse_existing(targets.values())
            mkdir.assert_not_called()
            open_file.assert_not_called()

    def test_available_targets(self):
        with patch.object(Path, "exists", return_value=False), \
                patch.object(Path, "is_symlink", return_value=False):
            refuse_existing(dated_targets("example.musicxml").values())
