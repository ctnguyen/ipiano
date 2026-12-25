"""Command-line entry point. Command implementations load on demand."""

import argparse
from importlib import import_module

from .generator.voices import DEFAULT_VOICE, VOICES


def add_command(subparsers, name: str, module: str, handler: str = "run", **kwargs):
    """Register a command without importing its implementation."""
    command = subparsers.add_parser(name, **kwargs)
    command.set_defaults(module=module, handler=handler)
    return command


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="pk", description="Piano practice toolkit")
    subparsers = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")
    events = add_command(subparsers, "events", ".score", help="Print note events as JSON")
    events.add_argument("song", help="MusicXML song file")
    generate = add_command(subparsers, "generate", ".generator", help="Generate practice sheet and video")
    generate.add_argument("song")
    generate.add_argument("--date")
    generate.add_argument("--out")
    generate.add_argument("--pdf", action="store_true")
    generate.add_argument("--video", action="store_true")
    generate.add_argument("--plain", action="store_true",
                          help="Falling notes only, without the sheet, counter and pedal panel")
    generate.add_argument("--voice", choices=tuple(VOICES), default=DEFAULT_VOICE,
                          help="Piano of the soundtrack: " + "; ".join(
                              f"{name} = {voice.description}" for name, voice in VOICES.items())
                          + " (default: %(default)s)")
    preview = add_command(subparsers, "preview", ".generator", handler="preview", help="Render selected frames")
    preview.add_argument("song")
    preview.add_argument("--frame", nargs="+", type=int, required=True)
    preview.add_argument("--out")
    preview.add_argument("--plain", action="store_true",
                         help="Falling notes only, without the sheet, counter and pedal panel")
    reader = add_command(subparsers, "read-video", ".utilities.read_video", help="Read falling notes")
    reader.add_argument("video")
    reader.add_argument("-o", "--out", help="Output events JSON")
    reader.add_argument(
        "--generic", metavar="CALIBRATION.json",
        help="Scan a calibrated keyboard row. JSON fields: row, low, high, fps, "
             "references (two [MIDI pitch, x] pairs), colors (R and L RGB triples "
             "or all for one colour), optional tolerance.")
    compare = add_command(subparsers, "compare-video", ".utilities.compare_video", help="Compare decoded frames")
    compare.add_argument("a")
    compare.add_argument("b")
    omr = add_command(subparsers, "omr", ".utilities.omr", help="Read a PDF sheet into MusicXML")
    omr.add_argument("pdf")
    omr.add_argument("-o", "--out")
    merge = add_command(subparsers, "merge", ".utilities.merge",
                        help="Reconcile notation with video events, or restore timing")
    merge.add_argument("score")
    merge.add_argument("events", nargs="?")
    merge.add_argument("--timing-from")
    merge.add_argument("--allow-unresolved", action="store_true")
    merge.add_argument("-o", "--out")
    reverse = add_command(subparsers, "reverse", ".utilities.merge", handler="reverse",
                          help="Rebuild a song from a PDF sheet and a video")
    reverse.add_argument("--pdf", required=True)
    reverse.add_argument("--video", required=True)
    reverse.add_argument("-o", "--out", required=True)
    reverse.add_argument("--allow-unresolved", action="store_true")
    verify = add_command(subparsers, "verify-audio", ".utilities.verify_audio",
                         help="Compare two recordings by chroma DTW")
    verify.add_argument("ref")
    verify.add_argument("test")
    verify.add_argument("--cut", help="Remove START-END seconds from test audio")
    verify.add_argument("--section", help="Compare START-END seconds of both inputs")
    extract = add_command(subparsers, "extract-audio", ".utilities.verify_audio", handler="extract",
                          help="Extract the soundtrack of a video")
    extract.add_argument("video")
    extract.add_argument("-o", "--out")
    download = add_command(subparsers, "download", ".utilities.download", help="Download a video or its audio")
    download.add_argument("url")
    download.add_argument("-o", "--out")
    download.add_argument("--audio-only", action="store_true")
    provider = download.add_mutually_exclusive_group()
    provider.add_argument("--pot-script")
    provider.add_argument("--pot-server")
    transcribe = add_command(subparsers, "transcribe", ".utilities.transcribe", help="Transcribe audio into timed notes")
    transcribe.add_argument("audio")
    transcribe.add_argument("-o", "--out")
    build = add_command(subparsers, "score-from-notes", ".utilities.score_from_notes",
                        help="Build a score from timed notes")
    build.add_argument("events")
    grid = build.add_mutually_exclusive_group(required=True)
    grid.add_argument("--tempo", type=float)
    grid.add_argument("--audio")
    build.add_argument("-o", "--out")
    finger = add_command(subparsers, "finger", ".utilities.finger", help="Add fingering to a score")
    finger.add_argument("score")
    finger.add_argument("--replace", action="store_true")
    finger.add_argument("-o", "--out")
    pedal = add_command(subparsers, "pedal", ".utilities.pedaling",
                        help="Replace the pedal marks by legato pedaling on the harmonies")
    pedal.add_argument("score")
    pedal.add_argument("--chords", action="store_true", help="Print measure, position and chord")
    pedal.add_argument("-o", "--out")
    compare = add_command(subparsers, "compare", ".utilities.compare", help="Compare two performances")
    compare.add_argument("a")
    compare.add_argument("b")
    compare.add_argument("--transpose", type=int, default=0)
    compare.add_argument("-o", "--out")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    module = import_module(args.module, package=__package__)
    return getattr(module, args.handler)(args) or 0
