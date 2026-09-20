"""Fetch and download Spotify playlists via spotdl."""

from spotdl import Spotdl
from spotdl.types.playlist import Playlist
from spotdl.types.song import Song


def create_client(client_id: str, client_secret: str, output_dir: str) -> Spotdl:
    return Spotdl(
        client_id=client_id,
        client_secret=client_secret,
        downloader_settings={"output": f"{output_dir}/{{artists}} - {{title}}.{{output-ext}}"},
    )


def fetch_playlist_songs(playlist_url: str) -> list[Song]:
    """Return the songs in a public Spotify playlist.

    Uses spotdl's own playlist reader rather than the official Spotify Web
    API directly: the official API refuses to list tracks for any playlist
    the authenticated account doesn't own, even public ones, which would
    break the main use case here (downloading other people's playlists).
    """

    playlist = Playlist.from_url(playlist_url, fetch_songs=False)
    return playlist.songs


def download_songs(client: Spotdl, songs: list[Song]) -> None:
    client.download_songs(songs)
