"""Resolve external executables without changing the environment."""

import os
import shutil

PROGRAMS = {
    "musescore": (("mscore3", "musescore3", "mscore"), "MuseScore 3"),
    "audiveris": (("audiveris", "Audiveris"), "Audiveris"),
    "ffmpeg": (("ffmpeg",), "ffmpeg"),
    "ffprobe": (("ffprobe",), "ffmpeg (includes ffprobe)"),
    "yt-dlp": (("yt-dlp",), "yt-dlp"),
}


class ProgramNotFound(FileNotFoundError):
    """A required executable could not be resolved."""


def find_program(tool: str) -> str:
    """Return an executable path, honoring an explicit override."""
    names, package = PROGRAMS[tool]
    variable = "PIANOKIT_" + tool.upper().replace("-", "_")
    override = os.environ.get(variable)
    candidates = (os.path.expanduser(override),) if override is not None else names
    for candidate in candidates:
        if candidate and (path := shutil.which(candidate)):
            return os.path.abspath(path)
    raise ProgramNotFound(
        f"Cannot find {tool}. Install {package} and put it on PATH "
        f"or set {variable} to its executable path."
        + (f" Invalid override: {override!r}." if override is not None else "")
    )
