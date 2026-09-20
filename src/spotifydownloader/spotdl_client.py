"""Fetch and download Spotify playlists via spotdl."""

from pathlib import Path

from spotdl import Spotdl
from spotdl.types.song import Song
from spotdl.utils.formatter import create_file_name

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


def download_songs(client: Spotdl, songs: list[Song]) -> list[tuple[Song, Path | None]]:
    return client.download_songs(songs)
