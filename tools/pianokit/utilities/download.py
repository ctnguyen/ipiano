"""Download source material with the configured PO-token provider."""
import os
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
           "--extractor-args", "youtube:player_client=mweb",
           "--remote-components", "ejs:github", "-P", str(out)]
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
        raise RuntimeError("Download failed; check --pot-script / PIANOKIT_POT_SCRIPT "
                           "or --pot-server / PIANOKIT_POT_SERVER (default http://127.0.0.1:4416)") from exc
