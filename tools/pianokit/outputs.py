"""Output locations and preflight checks for generated files."""

from datetime import datetime
from pathlib import Path
import re
from typing import Iterable


SONGS_DIR = Path(__file__).resolve().parents[2] / "songs"
H1 = re.compile(r"^ {0,3}#(?:[ \t]+(.*)|$)")
FENCE = re.compile(r"^ {0,3}(`{3,}(?!.*`)|~{3,})(.*)$")
MAX_NAME_BYTES = 255


def generation_dir(song: str | Path) -> Path:
    return Path("output") / Path(song).stem


def analysis_dir(source: str | Path) -> Path:
    return Path("output/analysis") / Path(source).stem


def downloads_dir() -> Path:
    return Path("output/downloads")


def song_title(song, score) -> str:
    path = Path(song).resolve()
    slug = path.parent.name
    if path == SONGS_DIR / slug / f"{slug}.musicxml":
        readme = path.with_name("README.md")
        try:
            lines = readme.read_text(encoding="utf-8-sig").split("\n")
        except (OSError, UnicodeError) as exc:
            raise ValueError(f"Cannot read song title from {readme}: {exc}") from exc
        fence = None
        for line in lines:
            mark = FENCE.match(line)
            if fence:
                if mark and mark[1].startswith(fence) and not mark[2].strip():
                    fence = None
                continue
            if mark:
                fence = mark[1]
                continue
            heading = H1.fullmatch(line)
            if heading:
                title = re.sub(r"(?:^|[ \t]+)#+[ \t]*$", "", heading[1] or "").strip()
                return _validate_title(title, readme)
        raise ValueError(f"Missing level-one heading in {readme}")

    root = score.tree.getroot()
    for origin, value in (("work-title", root.findtext("work/work-title")),
                          ("movement-title", root.findtext("movement-title")),
                          ("output-stem", score.metadata.get("output-stem")),
                          ("file name", Path(song).stem)):
        if value and value.strip():
            return _validate_title(value.strip(), f"{song} ({origin})")
    raise ValueError(f"Missing song title in {song}")


def _validate_title(title, source):
    if (not title or title in {".", ".."}
            or re.search(r'[<>:"/\\|?*\x00-\x1f\x7f]', title)):
        raise ValueError(
            f"Invalid song title {title!r} in {source}: it names the generated files, so it cannot "
            'be empty, "." or "..", or contain < > : " / \\ | ? * or control characters')
    size = len(f"{title}_YYYYmmDDThhmmss.mp4".encode("utf-8"))
    if size > MAX_NAME_BYTES:
        raise ValueError(f"Song title {title!r} in {source} is too long: the generated file name "
                         f"takes {size} bytes in UTF-8, and the limit is {MAX_NAME_BYTES}")
    return title


def timestamped_targets(
    song: str | Path,
    title: str,
    timestamp: datetime,
    *,
    out: str | Path | None = None,
    pdf: bool = True,
    video: bool = True,
) -> dict[str, Path]:
    """Compute all requested targets without creating any files or directories."""
    _validate_title(title, song)
    stamp = timestamp.strftime("%Y%m%dT%H%M%S")
    directory = generation_dir(song) if out is None else Path(out)
    targets = {}
    if pdf:
        targets["pdf"] = directory / f"{title}_{stamp}.pdf"
    if video:
        targets["video"] = directory / f"{title}_{stamp}.mp4"
    return targets


def refuse_existing(paths: Iterable[Path]) -> None:
    """Check the complete set of targets before any output is written."""
    existing = [str(path) for path in paths if path.exists() or path.is_symlink()]
    if existing:
        raise FileExistsError("Refusing to overwrite: " + ", ".join(existing))
