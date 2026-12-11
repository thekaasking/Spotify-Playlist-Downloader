"""Fetch and download Spotify playlists via spotdl."""

import logging
import re
from collections.abc import Generator
from contextlib import contextmanager
from importlib.metadata import version
from pathlib import Path

from spotapi import client as spotapi_client
from spotdl import Spotdl
from spotdl.types.song import Song
from spotdl.utils.formatter import create_file_name
from yt_dlp import YoutubeDL

logger = logging.getLogger(__name__)

# {list-name} organizes downloads into a per-playlist subfolder of output_dir.
OUTPUT_TEMPLATE = "{list-name}/{artists} - {title}.{output-ext}"

# Parallel downloads. Kept below spotdl's default of 4 because large playlists
# can trip YouTube's "confirm you're not a bot" check.
DOWNLOAD_THREADS = 2

# Songs handed to spotdl at a time; results are only available per batch.
BATCH_SIZE = 4


@contextmanager
def _capture_records(logger_name: str, level: int) -> Generator[list[str]]:
    """Collect the messages a spotdl logger emits while the block runs."""

    messages: list[str] = []

    class Collector(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            if record.levelno >= level:
                messages.append(record.getMessage())

    target = logging.getLogger(logger_name)
    handler = Collector()
    previous_level = target.level
    target.addHandler(handler)
    target.setLevel(level)
    try:
        yield messages
    finally:
        target.removeHandler(handler)
        target.setLevel(previous_level)


def _clean_error(message: str) -> str:
    """Make a spotdl/yt-dlp error fit on one log line."""

    message = re.sub(r"\x1b\[[0-9;]*m", "", message)
    message = message.split(". Use --cookies")[0]  # drop yt-dlp's long how-to
    return " ".join(message.split()).removeprefix("ERROR: ")


def tool_versions() -> str:
    return ", ".join(f"{name} {version(name)}" for name in ("spotdl", "yt-dlp"))


def _cache_fallback_secret() -> None:
    """Stop spotapi refetching its login secret on nearly every request.

    spotapi downloads the secret from a third-party site and only caches a
    successful fetch, so while that site is failing it retries (and logs an
    error) constantly. Keep its built-in fallback for the rest of this run.
    """

    secret = spotapi_client.get_latest_totp_secret()
    if secret is spotapi_client._FALLBACK_SECRET:
        spotapi_client._secret_cache = secret
        spotapi_client._cache_expiry = float("inf")


def create_client(client_id: str, client_secret: str, output_dir: str) -> Spotdl:
    return Spotdl(
        client_id=client_id,
        client_secret=client_secret,
        downloader_settings={
            "output": f"{output_dir}/{OUTPUT_TEMPLATE}",
            "threads": DOWNLOAD_THREADS,
            # spotdl's progress bar garbles when downloading in batches
            "simple_tui": True,
        },
    )


def fetch_playlist_songs(
    client: Spotdl, playlist_url: str
) -> tuple[list[Song], list[str]]:
    """Return the songs in a public Spotify playlist, plus an error message for
    each track spotdl dropped because it couldn't load its metadata.

    Goes through spotdl's own `search()` (which resolves playlist URLs via
    spotdl's unofficial playlist reader, not the official Spotify Web API
    directly) rather than the official API: the official API refuses to list
    tracks for any playlist the authenticated account doesn't own, even
    public ones, which would break the main use case here (downloading other
    people's playlists). This path also tags each song with the playlist's
    name/position, which the output template above relies on.
    """

    _cache_fallback_secret()
    with _capture_records("spotdl.utils.search", logging.ERROR) as errors:
        songs = client.search([playlist_url])
    # spotdl returns songs in whatever order their metadata finished loading
    songs.sort(key=lambda song: song.list_position or 0)
    return songs, [_clean_error(error) for error in errors]


def expected_path(client: Spotdl, song: Song) -> Path:
    """The file path spotdl would save `song` to, without downloading it."""

    settings = client.downloader.settings
    return create_file_name(
        song=song,
        template=settings["output"],
        file_extension=settings["format"],
        restrict=settings["restrict"],
        file_name_length=settings["max_filename_length"],
    )


def youtube_fallback_url(song: Song) -> tuple[str | None, str | None]:
    """Find a plausible YouTube video for `song` via a plain YouTube search.

    Returns `(url, None)`, or `(None, reason)` if there's nothing to retry.

    spotdl's normal matching searches YouTube Music's catalog and scores
    results against *all* of a song's credited artists (e.g. Spotify credits
    a remixer as an extra artist). When the uploaded video's own title/
    credits don't line up with that full artist list, YTM (and spotdl's
    scoring) can reject every candidate and report zero results, even though
    a matching video exists on YouTube proper.

    This mirrors what savify (github.com/LaurenceRawlings/savify) does
    instead: a plain YouTube search for "<primary artist> - <title> audio"
    via yt-dlp, trusting YouTube's own search ranking for the top hit rather
    than re-scoring results against every credited artist ourselves.
    """

    query = f"ytsearch1:{song.artist} - {song.name} audio"
    options = {"quiet": True, "no_warnings": True, "noplaylist": True}
    try:
        with YoutubeDL(options) as ydl:
            info = ydl.extract_info(query, download=False)
    except Exception as exc:
        return None, f"search failed: {_clean_error(str(exc))}"

    entries = (info or {}).get("entries") or []
    if not entries:
        return None, "search returned no results"

    entry = entries[0]
    url = entry.get("webpage_url") or f"https://www.youtube.com/watch?v={entry['id']}"
    return url, None


def _failure_reason(errors: list[str], causes: list[str], song: Song) -> str:
    """Explain why `song` failed.

    spotdl's error for a failed download only names the URL ("YT-DLP download
    error - <url>"); what yt-dlp actually said is only in a debug record, so
    match the two up by video id.
    """

    prefix = f"{song.url} - "
    error = next(
        (e.removeprefix(prefix) for e in reversed(errors) if e.startswith(prefix)),
        None,
    )
    if error is None:
        return "spotdl reported no error"

    video = re.search(r"watch\?v=([\w-]+)", error)
    if video:
        for cause in reversed(causes):
            if f" {video[1]}: " in cause:
                return f"{_clean_error(error)} ({_clean_error(cause)})"

    return _clean_error(error)


def failure_category(reason: str) -> str:
    if "Sign in to confirm" in reason:
        return "bot check"
    if "No results found" in reason:
        return "no match"
    return "other"


def download_songs(
    client: Spotdl, songs: list[Song]
) -> Generator[tuple[Song, Path | None, str | None]]:
    """Download `songs`, retrying any that spotdl's own search couldn't match
    with a plain YouTube fallback search (see `youtube_fallback_url`).

    Yields `(song, path, failure_reason)` as each batch progresses; the reason
    is None on success. Stop iterating to skip the remaining work.
    """

    errors = client.downloader.errors
    del errors[:]  # spotdl never clears these between playlists

    with _capture_records("spotdl.providers.audio.base", logging.DEBUG) as causes:
        for index in range(0, len(songs), BATCH_SIZE):
            results = client.download_songs(songs[index : index + BATCH_SIZE])

            # Report successes first, so none go unlogged if the caller stops
            # partway through the failures.
            for song, path in results:
                if path is not None:
                    yield song, path, None

            for song, path in results:
                if path is not None:
                    continue

                reason = _failure_reason(errors, causes, song)
                fallback_url, search_problem = youtube_fallback_url(song)
                if fallback_url is None:
                    yield song, None, f"{reason}; fallback {search_problem}"
                    continue

                song.download_url = fallback_url
                song, path = client.download(song)
                if path is None:
                    retry_reason = _failure_reason(errors, causes, song)
                    reason = f"{reason}; fallback {retry_reason}"
                yield song, path, None if path else reason
