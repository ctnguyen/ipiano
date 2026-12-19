import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pianokit.utilities import download, omr, verify_audio


class UtilitiesCommandTests(unittest.TestCase):
    def test_download_provider_options(self):
        with patch("pianokit.utilities.download.find_program", return_value="yt-dlp"), \
                patch.dict(os.environ, {}, clear=True):
            base = download.command("url", "out")
            self.assertIn("youtube:player_client=mweb", base)
            self.assertIn("ejs:github", base)
            self.assertIn("bestaudio", download.command("url", "out", audio_only=True))
            self.assertFalse(any("youtubepot" in s for s in base))
            for field, env, value, flag in [
                ("pot_script", "PIANOKIT_POT_SCRIPT", "/provider.js",
                 "youtubepot-bgutilscript:script_path="),
                ("pot_server", "PIANOKIT_POT_SERVER", "http://localhost:4416",
                 "youtubepot-bgutilhttp:base_url="),
            ]:
                self.assertIn(flag + value, download.command("url", "out", **{field: value}))
                with patch.dict(os.environ, {env: value}):
                    self.assertIn(flag + value, download.command("url", "out"))

    def test_extract_audio_command(self):
        with tempfile.TemporaryDirectory() as tmp, \
                patch("pianokit.utilities.verify_audio.find_program", return_value="ffmpeg"), \
                patch("pianokit.utilities.verify_audio.subprocess.run") as run:
            out = Path(tmp) / "out.wav"
            verify_audio.extract_audio("in.mp4", out)
            self.assertEqual(run.call_args.args[0], ["ffmpeg", "-v", "error", "-n", "-i",
                "in.mp4", "-map", "0:a:0", "-vn", "-c:a", "pcm_s16le", str(out)])

    def test_omr_command(self):
        with tempfile.TemporaryDirectory() as tmp, \
                patch("pianokit.utilities.omr.find_program", return_value="Audiveris"), \
                patch("pianokit.utilities.omr.subprocess.run") as run:
            def export(cmd, **kwargs):
                self.assertEqual(cmd[:4], ["Audiveris", "-batch", "-export", "-output"])
                self.assertEqual(cmd[5:], ["--", str(Path("in.pdf").resolve())])
                (Path(cmd[4]) / "score.xml").write_text("<score-partwise/>")
            run.side_effect = export
            omr.omr("in.pdf", Path(tmp) / "out.musicxml")
            run.assert_called_once()
