"""Recognize PDF notation with Audiveris."""
from pathlib import Path
import subprocess
import tempfile
import xml.etree.ElementTree as ET
import zipfile

from ..external import find_program
from ..outputs import analysis_dir, refuse_existing


def omr(pdf, out):
    pdf, out = Path(pdf).resolve(), Path(out)
    refuse_existing([out])
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as directory:
        subprocess.run([find_program("audiveris"), "-batch", "-export",
                        "-output", directory, "--", str(pdf)],
                       check=True, timeout=900)
        files = [p for p in Path(directory).rglob("*")
                 if p.suffix in (".mxl", ".xml", ".musicxml")]
        if len(files) != 1:
            raise ValueError(f"Expected one exported score, found {files}")
        source = files[0]
        if source.suffix == ".mxl":
            with zipfile.ZipFile(source) as archive:
                container = ET.fromstring(archive.read("META-INF/container.xml"))
                rootfile = container.find(".//{*}rootfile")
                data = archive.read(rootfile.get("full-path"))
        else:
            data = source.read_bytes()
        root = ET.fromstring(data)
        identification = root.find("identification")
        if identification is not None:
            source = identification.find("source")
            if source is not None:
                source.text = pdf.name
            for field in identification.findall("miscellaneous/miscellaneous-field"):
                if field.get("name") == "source-file":
                    field.text = pdf.name
        for technical in root.findall(".//technical"):
            for finger in technical.findall("fingering"):
                technical.remove(finger)
        with out.open("xb") as stream:
            ET.ElementTree(root).write(stream, encoding="utf-8", xml_declaration=True)
    return out


def run(args):
    print(omr(args.pdf, args.out or analysis_dir(args.pdf) / "omr.musicxml"))
