"""Streaming video decoding and media inspection."""
import json
import re
import subprocess
from fractions import Fraction

import numpy as np

from ..external import find_program


def video_info(path):
    result = subprocess.run([find_program("ffprobe"), "-v", "error",
                             "-select_streams", "v:0", "-show_streams",
                             "-of", "json", str(path)], capture_output=True,
                            check=True, timeout=60)
    stream = json.loads(result.stdout)["streams"][0]
    return int(stream["width"]), int(stream["height"]), float(Fraction(stream["avg_frame_rate"]))


def video_layout(path):
    """Return the owned video's layout version and optional falling-field height."""
    result = subprocess.run([find_program("ffprobe"), "-v", "error",
                             "-show_entries", "format_tags=comment", "-of", "json", str(path)],
                            capture_output=True, check=True, timeout=60)
    comment = json.loads(result.stdout).get("format", {}).get("tags", {}).get("comment", "")
    if comment != "pianokit-layout" and not comment.startswith("pianokit-layout="):
        return None, None
    match = re.fullmatch(r"pianokit-layout=2(?:;field-height=([1-9][0-9]{0,8}))?", comment)
    if not match:
        raise ValueError(f"Unsupported video layout comment {comment!r}")
    field = match[1]
    return 2, int(field) if field else None


def iter_frames(path):
    width, height, _ = video_info(path)
    size = width * height * 3
    command = [find_program("ffmpeg"), "-v", "error", "-i", str(path),
               "-map", "0:v:0", "-an", "-fps_mode", "passthrough",
               "-pix_fmt", "rgb24", "-f", "rawvideo", "-"]
    with subprocess.Popen(command, stdout=subprocess.PIPE) as process:
        try:
            index = 0
            while raw := process.stdout.read(size):
                if len(raw) != size:
                    raise ValueError("Incomplete decoded frame")
                yield index, np.frombuffer(raw, dtype=np.uint8).reshape(height, width, 3)
                index += 1
            if process.wait(timeout=60):
                raise subprocess.CalledProcessError(process.returncode, command)
        finally:
            if process.poll() is None:
                process.kill()
