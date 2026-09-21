"""Fetch and download Spotify playlists via spotdl."""

import logging
from pathlib import Path

from spotdl import Spotdl
from spotdl.types.song import Song
from spotdl.utils.formatter import create_file_name
from yt_dlp import YoutubeDL

logger = logging.getLogger(__name__)

# {list-name} organizes downloads into a per-playlist subfolder of output_dir.
OUTPUT_TEMPLATE = "{list-name}/{artists} - {title}.{output-ext}"


def create_client(client_id: str, client_secret: str, output_dir: str) -> Spotdl:
    return Spotdl(
        client_id=client_id,
        client_secret=client_secret,
        downloader_settings={"output": f"{output_dir}/{OUTPUT_TEMPLATE}"},
    )


def fetch_playlist_songs(client: Spotdl, playlist_url: str) -> list[Song]:
    """Return the songs in a public Spotify playlist.

    Goes through spotdl's own `search()` (which resolves playlist URLs via
    spotdl's unofficial playlist reader, not the official Spotify Web API
    directly) rather than the official API: the official API refuses to list
    tracks for any playlist the authenticated account doesn't own, even
    public ones, which would break the main use case here (downloading other
    people's playlists). This path also tags each song with the playlist's
    name/position, which the output template above relies on.
    """

    return client.search([playlist_url])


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


def youtube_fallback_url(song: Song) -> str | None:
    """Find a plausible YouTube video for `song` via a plain YouTube search.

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
        logger.debug("YouTube fallback search failed for %s: %s", song.display_name, exc)
        return None

    entries = (info or {}).get("entries") or []
    if not entries:
        return None

    entry = entries[0]
    return entry.get("webpage_url") or f"https://www.youtube.com/watch?v={entry['id']}"


def download_songs(client: Spotdl, songs: list[Song]) -> list[tuple[Song, Path | None]]:
    """Download `songs`, retrying any that spotdl's own search couldn't match
    with a plain YouTube fallback search (see `youtube_fallback_url`)."""

    results = client.download_songs(songs)

    retried = []
    for song, path in results:
        if path is not None:
            retried.append((song, path))
            continue

        fallback_url = youtube_fallback_url(song)
        if fallback_url is None:
            retried.append((song, path))
            continue

        logger.debug("Retrying %s via YouTube fallback: %s", song.display_name, fallback_url)
        song.download_url = fallback_url
        retried.append(client.download(song))

    return retried
