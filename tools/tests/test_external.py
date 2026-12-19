import os
import sys
import unittest
from unittest.mock import patch

from pianokit.external import PROGRAMS, ProgramNotFound, find_program


class ExternalTests(unittest.TestCase):
    def test_override_precedes_path(self):
        with patch.dict(os.environ, {"PIANOKIT_MUSESCORE": sys.executable,
                                     "PATH": "/missing"}, clear=True):
            self.assertEqual(find_program("musescore"), os.path.abspath(sys.executable))

    def test_invalid_override_does_not_fall_back(self):
        with patch.dict(os.environ, {"PIANOKIT_MUSESCORE": "/missing/mscore",
                                     "PATH": "/bin"}, clear=True):
            with patch("shutil.which", side_effect=lambda name: None if name.startswith("/") else "/bin/mscore"):
                with self.assertRaisesRegex(ProgramNotFound, "Install MuseScore 3"):
                    find_program("musescore")

    def test_missing_programs(self):
        with patch.dict(os.environ, {"PATH": "/missing"}, clear=True):
            for tool, (_, package) in PROGRAMS.items():
                with self.subTest(tool=tool):
                    with self.assertRaises(ProgramNotFound) as error:
                        find_program(tool)
                    self.assertIn(package, str(error.exception))
                    self.assertIn("PIANOKIT_", str(error.exception))

    def test_path_aliases(self):
        with patch.dict(os.environ, {"PATH": "/bin"}, clear=True):
            with patch("shutil.which", side_effect=lambda name: "/bin/mscore" if name == "mscore" else None):
                self.assertEqual(find_program("musescore"), "/bin/mscore")
