"""Generate practice sheets and falling-note videos."""
from pathlib import Path
import tempfile

from ..outputs import dated_targets, generation_dir, refuse_existing
from ..score import read_score


def run(args):
    score = read_score(args.song)
    targets = dated_targets(args.song, score.metadata.get("output-stem"),
                            date_string=args.date, out=args.out,
                            pdf=args.pdf or not args.video,
                            video=args.video or not args.pdf)
    refuse_existing(targets.values())
    for path in targets.values():
        path.parent.mkdir(parents=True, exist_ok=True)
    if "pdf" in targets:
        from .sheet import render_pdf
        render_pdf(args.song, targets["pdf"])
    if "video" in targets:
        from .audio import write_audio
        from .video import DEFAULT_STYLE, counter_times, frame_count, render_video
        style = DEFAULT_STYLE
        events = score.events(style.lead_in)
        pedals = score.pedal_intervals(style.lead_in)
        with tempfile.TemporaryDirectory(dir=targets["video"].parent) as directory:
            audio_path = Path(directory) / "audio.wav"
            write_audio(events, frame_count(events, style) / style.fps, audio_path, pedals)
            render_video(events, counter_times(score), pedals, audio_path, targets["video"], style)
    for path in targets.values():
        print(path)


def preview(args):
    from PIL import Image
    from .video import DEFAULT_STYLE, counter_times, frame_count, render_frame
    score = read_score(args.song)
    style = DEFAULT_STYLE
    events = score.events(style.lead_in)
    pedals = score.pedal_intervals(style.lead_in)
    out = Path(args.out) if args.out else generation_dir(args.song)
    indices = list(dict.fromkeys(args.frame))
    if any(i < 0 or i >= frame_count(events, style) for i in indices):
        raise ValueError("Preview frame outside video")
    paths = [out / f"preview_f{i}.png" for i in indices]
    refuse_existing(paths)
    out.mkdir(parents=True, exist_ok=True)
    for index, path in zip(indices, paths):
        Image.fromarray(render_frame(events, index, counter_times(score), pedals, style)).save(path)
        print(path)
