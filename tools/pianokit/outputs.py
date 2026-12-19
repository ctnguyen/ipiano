"""Output locations and preflight checks for generated files."""

from datetime import date, datetime
from pathlib import Path
from typing import Iterable


def generation_dir(song: str | Path) -> Path:
    return Path("output") / Path(song).stem


def analysis_dir(source: str | Path) -> Path:
    return Path("output/analysis") / Path(source).stem


def downloads_dir() -> Path:
    return Path("output/downloads")


def dated_targets(
    song: str | Path,
    output_stem: str | None = None,
    *,
    date_string: str | None = None,
    out: str | Path | None = None,
    pdf: bool = True,
    video: bool = True,
) -> dict[str, Path]:
    """Compute all requested targets without creating any files or directories."""
    stamp = date.today().strftime("%Y%m%d") if date_string is None else date_string
    if len(stamp) != 8 or not stamp.isascii() or not stamp.isdigit():
        raise ValueError("Date must be YYYYMMDD")
    datetime.strptime(stamp, "%Y%m%d")
    stem = Path(song).stem if output_stem is None else output_stem
    if not stem or stem in {".", ".."} or "/" in stem or "\\" in stem:
        raise ValueError("Output stem must be a filename stem")
    directory = generation_dir(song) if out is None else Path(out)
    targets = {}
    if pdf:
        targets["pdf"] = directory / f"{stem}_{stamp}.pdf"
    if video:
        targets["video"] = directory / f"{stem}_{stamp}.mp4"
    return targets


def refuse_existing(paths: Iterable[Path]) -> None:
    """Check the complete set of targets before any output is written."""
    existing = [str(path) for path in paths if path.exists() or path.is_symlink()]
    if existing:
        raise FileExistsError("Refusing to overwrite: " + ", ".join(existing))
