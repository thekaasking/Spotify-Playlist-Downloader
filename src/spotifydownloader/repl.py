"""Interactive REPL: paste a public Spotify playlist URL, get an MP3 folder."""

from spotdl import Spotdl
from spotdl.types.playlist import PlaylistError

from spotifydownloader.config import ConfigError, load_config
from spotifydownloader.spotdl_client import create_client, download_songs, fetch_playlist_songs

EXIT_COMMANDS = {"quit", "exit", "q"}


def process_playlist(client: Spotdl, playlist_url: str) -> None:
    try:
        songs = fetch_playlist_songs(playlist_url)
    except PlaylistError as exc:
        print(f"Could not read playlist: {exc}")
        return
    except Exception as exc:
        print(f"Failed to fetch playlist from Spotify: {exc}")
        return

    if not songs:
        print("No tracks found in that playlist.")
        return

    print(f"Found {len(songs)} track(s). Downloading...")
    try:
        download_songs(client, songs)
    except Exception as exc:
        print(f"Download failed: {exc}")
        return

    print("Done.\n")


def run(playlist_url: str | None = None) -> None:
    try:
        config = load_config()
    except ConfigError as exc:
        print(f"Configuration error: {exc}")
        return

    client = create_client(config.client_id, config.client_secret, config.output_dir)

    if playlist_url:
        process_playlist(client, playlist_url)
        return

    print("spotifydownloader — paste a public Spotify playlist URL to download it.")
    print(f"Downloads are saved to: {config.output_dir}/")
    print("Type 'quit' to exit.\n")

    while True:
        try:
            url = input("playlist url> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break

        if not url:
            continue
        if url.lower() in EXIT_COMMANDS:
            break

        process_playlist(client, url)
