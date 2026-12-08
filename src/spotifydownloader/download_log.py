"""Per-playlist download log file."""

import logging
from pathlib import Path

from spotdl.types.song import Song

LOG_FILENAME = "spotifydownloader.log"


def open_log(target_dir: Path) -> tuple[logging.Logger, logging.Handler]:
    """Create a logger that writes to `<target_dir>/spotifydownloader.log`.

    Returns the logger along with its handler, so the caller can close and
    detach the handler once done (each playlist run gets its own handler
    rather than sharing one long-lived logger)."""

    target_dir.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger(f"spotifydownloader.{id(target_dir)}.{target_dir}")
    logger.setLevel(logging.INFO)
    logger.propagate = False

    handler = logging.FileHandler(target_dir / LOG_FILENAME, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)

    return logger, handler


def close_log(logger: logging.Logger, handler: logging.Handler) -> None:
    logger.removeHandler(handler)
    handler.close()


def log_song_result(
    logger: logging.Logger, song: Song, status: str, reason: str | None = None
) -> None:
    logger.info(
        "%s | %s | album=%s | duration=%ss | url=%s%s",
        status,
        song.display_name,
        song.album_name,
        song.duration,
        song.url,
        f" | reason={reason}" if reason else "",
    )


def log_summary(
    logger: logging.Logger,
    playlist_name: str,
    playlist_url: str,
    total: int,
    already_present: int,
    downloaded: int,
    failed: int,
    elapsed_seconds: float,
) -> None:
    logger.info(
        "Summary for '%s' (%s): %d total, %d already present, "
        "%d downloaded, %d failed, %.1fs elapsed",
        playlist_name,
        playlist_url,
        total,
        already_present,
        downloaded,
        failed,
        elapsed_seconds,
    )
