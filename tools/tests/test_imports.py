import os
import subprocess
from pathlib import Path
import sys
import unittest

PACKAGE_ENV = {**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1])}


class ImportTests(unittest.TestCase):
    def test_help_without_optional_imports(self):
        script = """
import sys
from pianokit.cli import main
try:
    main(["-h"])
except SystemExit as exc:
    assert exc.code == 0
else:
    raise AssertionError("Help should exit")
for name in ("torch", "piano_transcription_inference", "librosa", "fitz",
             "music21", "numpy", "PIL", "soundfile"):
    assert name not in sys.modules, name
"""
        result = subprocess.run([sys.executable, "-c", script],
                                capture_output=True, text=True, timeout=10, env=PACKAGE_ENV)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("usage: pk", result.stdout)

    def test_help_lists_every_command(self):
        from pianokit.cli import build_parser
        parser = build_parser()
        commands = next(action for action in parser._actions
                        if action.dest == "command").choices
        text = parser.format_help()
        listed = {line.split()[0] for line in text.splitlines()
                  if line.startswith("    ") and line.split()}
        self.assertGreaterEqual(len(commands), 15)
        self.assertEqual(sorted(commands), sorted(listed & set(commands)))
