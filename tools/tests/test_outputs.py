from contextlib import redirect_stderr
from datetime import datetime
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import xml.etree.ElementTree as ET
from unittest.mock import patch

from pianokit.cli import main
from pianokit.generator.video import render_frame
from pianokit.outputs import analysis_dir, downloads_dir, song_title, timestamped_targets
from pianokit.score import read_score


STAMP = datetime(2026, 12, 30, 10, 45, 12)
TITLE = "Nữ Nhi Tình"
BASENAME = f"{TITLE}_20261230T104512"
FIXTURE = Path(__file__).parent / "data/score.musicxml"


class OutputTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        songs = self.directory / "songs"
        self.song = songs / "example/example.musicxml"
        self.song.parent.mkdir(parents=True)
        self.song.write_bytes(FIXTURE.read_bytes())
        self.readme = self.song.with_name("README.md")
        self.readme.write_text(f"## Intro\n\n#   {TITLE}   ##\n# Another title\n",
                               encoding="utf-8")
        for patcher in (patch("pianokit.outputs.SONGS_DIR", songs),
                        patch("sys.stdout", new_callable=StringIO)):
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_names_and_destinations(self):
        self.assertEqual(timestamped_targets(self.song, TITLE, STAMP), {
            "pdf": Path(f"output/example/{BASENAME}.pdf"),
            "video": Path(f"output/example/{BASENAME}.mp4"),
        })
        self.assertEqual(analysis_dir("source/example.mp4"), Path("output/analysis/example"))
        self.assertEqual(downloads_dir(), Path("output/downloads"))

    def test_generation_selection_and_one_clock_reading(self):
        for flags, extensions in (([], ("pdf", "mp4")), (["--pdf"], ("pdf",)),
                                  (["--video"], ("mp4",))):
            out = self.directory / ("both" if not flags else flags[0][2:])
            with (self.subTest(flags=flags),
                  patch("pianokit.generator.datetime") as clock,
                  patch("pianokit.generator.sheet.render_pdf") as pdf,
                  patch("pianokit.generator.video.render_video") as video,
                  patch("pianokit.generator.voices.check_voice"),
                  patch("pianokit.generator.voices.write_voice")):
                clock.now.return_value = STAMP
                main(["generate", str(self.song), "--out", str(out), "--plain", *flags])
                clock.now.assert_called_once_with()
                self.assertEqual(pdf.called, "pdf" in extensions)
                self.assertEqual(video.called, "mp4" in extensions)
                if pdf.called:
                    pdf.assert_called_once_with(str(self.song), out / f"{BASENAME}.pdf")
                if video.called:
                    self.assertEqual(video.call_args.args[4], out / f"{BASENAME}.mp4")
                    self.assertEqual(video.call_args.args[5].title, TITLE)

    def test_generation_default_destination_and_fresh_timestamp(self):
        with (patch("pianokit.generator.datetime") as clock,
              patch.object(Path, "mkdir") as mkdir,
              patch("pianokit.generator.sheet.render_pdf") as pdf):
            clock.now.side_effect = [STAMP, STAMP.replace(second=13)]
            for second in (12, 13):
                main(["generate", str(self.song), "--pdf"])
                pdf.assert_called_with(
                    str(self.song), Path(f"output/example/{TITLE}_20261230T1045{second}.pdf"))
            self.assertEqual(clock.now.call_count, 2)
            mkdir.assert_called_with(parents=True, exist_ok=True)

    def test_preflight_refuses_before_either_target_is_written(self):
        for suffix in ("pdf", "mp4"):
            path = self.directory / f"{BASENAME}.{suffix}"
            path.touch()
            with (self.subTest(suffix=suffix),
                  patch("pianokit.generator.datetime") as clock,
                  patch.object(Path, "mkdir") as mkdir,
                  patch("pianokit.generator.sheet.render_pdf") as pdf,
                  patch("pianokit.generator.video.render_video") as video):
                clock.now.return_value = STAMP
                with self.assertRaisesRegex(FileExistsError, "Refusing to overwrite"):
                    main(["generate", str(self.song), "--out", str(self.directory)])
                mkdir.assert_not_called()
                pdf.assert_not_called()
                video.assert_not_called()
            path.unlink()

    def test_entry_points_resolve_repository_and_standalone_titles(self):
        source = self.directory / "standalone.musicxml"
        source.write_bytes(FIXTURE.read_bytes())
        source.with_name("README.md").write_text("# Unrelated", encoding="utf-8")
        score = read_score(source)
        expected = score.tree.getroot().findtext("work/work-title")
        for song, title in ((self.song, TITLE), (source, expected)):
            out = self.directory / song.stem
            with (self.subTest(song=song),
                  patch("pianokit.generator.datetime") as clock,
                  patch("pianokit.generator.sheet.render_pdf") as pdf,
                  patch("pianokit.generator.video.render_frame", wraps=render_frame) as frame):
                clock.now.return_value = STAMP
                main(["generate", str(song), "--pdf", "--out", str(out)])
                pdf.assert_called_once_with(str(song), out / f"{title}_20261230T104512.pdf")
                main(["preview", str(song), "--frame", "0", "--plain", "--out", str(out)])
                self.assertEqual(frame.call_args.args[4].title, title)
                self.assertTrue((out / "preview_f0.png").is_file())

    def test_standalone_title_fallback_order(self):
        source = self.directory / "standalone.musicxml"
        score = read_score(self.song)
        root = score.tree.getroot()
        root.clear()
        work = ET.SubElement(ET.SubElement(root, "work"), "work-title")
        movement = ET.SubElement(root, "movement-title")
        work.text, movement.text = "Work title", "Movement title"
        score.metadata["output-stem"] = "Legacy stem"
        for field, title in ((work, "Work title"), (movement, "Movement title")):
            self.assertEqual(song_title(source, score), title)
            field.text = "  "
        self.assertEqual(song_title(source, score), "Legacy stem")
        del score.metadata["output-stem"]
        self.assertEqual(song_title(source, score), "standalone")

    def test_missing_or_unsafe_repository_heading(self):
        score = read_score(self.song)
        self.readme.unlink()
        with self.assertRaisesRegex(ValueError, "Cannot read song title"):
            song_title(self.song, score)
        for heading in ("## Only a subheading", "#   ", "# ../unsafe", "# a\\b", "# a:b"):
            self.readme.write_text(heading, encoding="utf-8")
            with self.subTest(heading=heading), self.assertRaisesRegex(ValueError, "README.md"):
                song_title(self.song, score)

    def test_heading_in_a_fenced_block_is_not_the_title(self):
        score = read_score(self.song)
        for block in ("```sh\n# comment\n```", "~~~\n# comment\n~~~",
                      "````\n```\n# comment\n````", "```\n~~~\n# comment\n```"):
            self.readme.write_text(f"{block}\n# {TITLE}\n", encoding="utf-8")
            with self.subTest(block=block):
                self.assertEqual(song_title(self.song, score), TITLE)

    def test_unsafe_standalone_title_names_its_source(self):
        source = self.directory / "standalone.musicxml"
        score = read_score(self.song)
        score.tree.getroot().find("work/work-title").text = "Sonata: I. Allegro"
        with self.assertRaises(ValueError) as error:
            song_title(source, score)
        for part in ("'Sonata: I. Allegro'", f"{source} (work-title)", '< > : " / \\ | ? *'):
            self.assertIn(part, str(error.exception))

    def test_title_length_counts_the_complete_file_name_in_bytes(self):
        score = read_score(self.song)
        longest = "ữ" * 78 + "n"
        self.readme.write_text(f"# {longest}", encoding="utf-8")
        self.assertEqual(song_title(self.song, score), longest)
        name = timestamped_targets(self.song, longest, STAMP)["video"].name
        self.assertEqual(len(name.encode("utf-8")), 255)
        self.readme.write_text(f"# {longest}n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "README.md is too long: .* 256 bytes"):
            song_title(self.song, score)

    def test_removed_date_flag(self):
        with redirect_stderr(StringIO()) as error, self.assertRaises(SystemExit) as exc:
            main(["generate", str(self.song), "--date", "20261230"])
        self.assertEqual(exc.exception.code, 2)
        self.assertIn("unrecognized arguments: --date", error.getvalue())
