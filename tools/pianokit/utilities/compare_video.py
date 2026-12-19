"""Compare decoded video frames by hash."""
import json
import subprocess
from itertools import zip_longest

from ..external import find_program
from .media import video_info


def frame_hashes(path):
    result = subprocess.run([find_program("ffmpeg"), "-v", "error", "-i", str(path),
                             "-map", "0:v:0", "-f", "framemd5", "-"],
                            capture_output=True, text=True, check=True, timeout=1800)
    return [line.rsplit(",", 1)[-1].strip() for line in result.stdout.splitlines()
            if line and not line.startswith("#")]


def compare_video(a, b):
    first, second = frame_hashes(a), frame_hashes(b)
    differences = [i for i, (x, y) in enumerate(zip_longest(first, second)) if x != y]
    same_geometry = video_info(a) == video_info(b)
    return {"frames_a": len(first), "frames_b": len(second),
            "differing_frames": len(differences), "first_differences": differences[:20],
            "same_geometry": same_geometry, "equal": same_geometry and not differences}


def run(args):
    result = compare_video(args.a, args.b)
    print(json.dumps(result, indent=2))
    return 0 if result["equal"] else 1
