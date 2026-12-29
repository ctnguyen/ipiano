"""Download source material with yt-dlp."""
import os
import site
import subprocess
from pathlib import Path

from ..external import find_program
from ..outputs import downloads_dir


def command(url, out, pot_script=None, pot_server=None, audio_only=False):
    script = pot_script or (None if pot_server else os.getenv("PIANOKIT_POT_SCRIPT"))
    server = pot_server or (None if script else os.getenv("PIANOKIT_POT_SERVER"))
    if script and server:
        raise ValueError("Choose one PO-token provider")
    cmd = [find_program("yt-dlp"), "--no-overwrites",
           "--remote-components", "ejs:github", "-P", str(out)]
    if script or server:
        user_site = Path(site.getusersitepackages())
        if (user_site / "yt_dlp_plugins").is_dir():
            cmd += ["--plugin-dirs", str(user_site.parent)]
    if script:
        cmd += ["--extractor-args", f"youtubepot-bgutilscript:script_path={script}"]
    if server:
        cmd += ["--extractor-args", f"youtubepot-bgutilhttp:base_url={server}"]
    if audio_only:
        cmd += ["-f", "bestaudio"]
    return cmd + ["--", url]


def run(args):
    out = Path(args.out or downloads_dir())
    cmd = command(args.url, out, args.pot_script, args.pot_server, args.audio_only)
    out.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run(cmd, check=True, timeout=900)
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(
            "Download failed. An outdated yt-dlp may be unable to handle YouTube's player. "
            "Update with python3 -m pip install --user -U yt-dlp on Python 3.11 or later, "
            "or replace the standalone executable with the latest official release (see README)."
        ) from exc
