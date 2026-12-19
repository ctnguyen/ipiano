"""Engrave the original MusicXML with MuseScore."""
import subprocess

from ..external import find_program


def render_pdf(song, path):
    subprocess.run([find_program("musescore"), "-o", str(path), str(song)],
                   check=True, timeout=180)
