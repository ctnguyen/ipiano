import os
import subprocess
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import patch

from pianokit.utilities import download, omr, verify_audio


class UtilitiesCommandTests(unittest.TestCase):
    def test_download_provider_options(self):
        with patch("pianokit.utilities.download.find_program", return_value="yt-dlp"), \
                patch.dict(os.environ, {}, clear=True):
            base = download.command("url", "out")
            self.assertNotIn("--extractor-args", base)
            self.assertNotIn("--plugin-dirs", base)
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

    def test_download_adds_user_plugin_directory_for_configured_provider(self):
        with tempfile.TemporaryDirectory() as plugin_dir, \
                patch.object(download, "find_program", return_value="/bin/yt-dlp"), \
                patch.object(download.site, "getusersitepackages",
                             return_value=str(Path(plugin_dir) / "site-packages")), \
                patch.dict(os.environ, {}, clear=True):
            self.assertNotIn("--plugin-dirs", download.command("url", "out", pot_script="/provider.js"))
            (Path(plugin_dir) / "site-packages" / "yt_dlp_plugins").mkdir(parents=True)
            self.assertNotIn("--plugin-dirs", download.command("url", "out"))
            for provider in ({"pot_script": "/provider.js"}, {"pot_server": "http://localhost:4416"}):
                cmd = download.command("url", "out", **provider)
                self.assertEqual(cmd[cmd.index("--plugin-dirs") + 1], plugin_dir)
                self.assertFalse(any("player_client" in arg for arg in cmd))

    def test_download_failure_suggests_updating_yt_dlp(self):
        with tempfile.TemporaryDirectory() as out, \
                patch.object(download, "find_program", return_value="/bin/yt-dlp"), \
                patch.dict(os.environ, {}, clear=True), \
                patch.object(download.subprocess, "run",
                             side_effect=subprocess.CalledProcessError(1, "yt-dlp")):
            args = Namespace(url="url", out=out, pot_script=None, pot_server=None, audio_only=False)
            with self.assertRaisesRegex(RuntimeError, "outdated yt-dlp.*pip install.*standalone"):
                download.run(args)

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
