"""Engrave the original MusicXML with MuseScore."""
from dataclasses import dataclass
import json
from pathlib import Path
import subprocess
import tempfile
import xml.etree.ElementTree as ET

from ..external import find_program

DPI = 300
UNITS_PER_PIXEL = 12        # position files use 12 units per pixel at 300 dpi


@dataclass(frozen=True)
class Column:
    """One notated position: its time in the unperformed score and its place in page pixels."""
    seconds: float
    page: int
    x: float
    y: float
    height: float


def render_pdf(song, path):
    subprocess.run([find_program("musescore"), "-o", str(path), str(song)],
                   check=True, timeout=180)


def read_columns(path):
    """Read a MuseScore segment position file (.spos)."""
    root = ET.parse(path).getroot()
    elements = {e.get("id"): e for e in root.iter("element")}
    columns = []
    for event in root.iter("event"):
        e = elements[event.get("elid")]
        x, y, height = (float(e.get(k)) / UNITS_PER_PIXEL for k in ("x", "y", "sy"))
        columns.append(Column(int(event.get("position")) / 1000, int(e.get("page")), x, y, height))
    if not columns:
        raise ValueError("MuseScore returned no note positions")
    return columns


def export_layout(song):
    """Return the engraved pages as RGB images and the column of every notated position."""
    from PIL import Image
    with tempfile.TemporaryDirectory() as directory:
        base = Path(directory) / "sheet"
        job = Path(directory) / "job.json"
        job.write_text(json.dumps([{"in": str(Path(song).resolve()),
                                    "out": [f"{base}.png", f"{base}.spos"]}]))
        subprocess.run([find_program("musescore"), "-r", str(DPI), "-j", str(job)],
                       check=True, timeout=180)
        columns = read_columns(f"{base}.spos")
        pages = []
        for number in range(max(c.page for c in columns) + 1):
            image = Image.open(f"{base}-{number + 1}.png").convert("RGBA")
            page = Image.new("RGB", image.size, "white")
            page.paste(image, mask=image)
            pages.append(page)
    return pages, columns
