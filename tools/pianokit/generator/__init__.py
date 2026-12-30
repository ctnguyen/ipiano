"""Generate practice sheets and falling-note videos."""
from dataclasses import replace
from datetime import datetime
from pathlib import Path
import tempfile

from ..outputs import generation_dir, refuse_existing, song_title, timestamped_targets
from ..score import read_score


def _guide(args, score, events, pedals, style):
    if args.plain:
        return None
    from .guide import Guide
    return Guide(args.song, score, events, pedals, style)


def run(args):
    timestamp = datetime.now()
    score = read_score(args.song)
    title = song_title(args.song, score)
    targets = timestamped_targets(args.song, title, timestamp, out=args.out,
                                  pdf=args.pdf or not args.video,
                                  video=args.video or not args.pdf)
    refuse_existing(targets.values())
    if "video" in targets:
        from .voices import check_voice
        check_voice(args.voice)
    for path in targets.values():
        path.parent.mkdir(parents=True, exist_ok=True)
    if "pdf" in targets:
        from .sheet import render_pdf
        render_pdf(args.song, targets["pdf"])
    if "video" in targets:
        from .loudness import read_strengths
        from .voices import write_voice
        from .video import DEFAULT_STYLE, counter_times, frame_count, render_video
        style = replace(DEFAULT_STYLE, title=title)
        events = score.events(style.lead_in)
        pedals = score.pedal_intervals(style.lead_in)
        with tempfile.TemporaryDirectory(dir=targets["video"].parent) as directory:
            audio_path = Path(directory) / "audio.wav"
            write_voice(args.voice, events, frame_count(events, style) / style.fps, audio_path, pedals,
                        read_strengths(score, style.lead_in))
            video_events = score.video_events(style.lead_in)
            render_video(video_events, counter_times(score), pedals, audio_path,
                         targets["video"], style, _guide(args, score, video_events, pedals, style))
    for path in targets.values():
        print(path)


def preview(args):
    from PIL import Image
    from .video import DEFAULT_STYLE, counter_times, frame_count, render_frame
    score = read_score(args.song)
    style = replace(DEFAULT_STYLE, title=song_title(args.song, score))
    events = score.video_events(style.lead_in)
    pedals = score.pedal_intervals(style.lead_in)
    out = Path(args.out) if args.out else generation_dir(args.song)
    indices = list(dict.fromkeys(args.frame))
    if any(i < 0 or i >= frame_count(events, style) for i in indices):
        raise ValueError("Preview frame outside video")
    paths = [out / f"preview_f{i}.png" for i in indices]
    refuse_existing(paths)
    out.mkdir(parents=True, exist_ok=True)
    guide = _guide(args, score, events, pedals, style)
    for index, path in zip(indices, paths):
        frame = (guide.frame(index) if guide else
                 render_frame(events, index, counter_times(score), pedals, style))
        Image.fromarray(frame).save(path)
        print(path)
