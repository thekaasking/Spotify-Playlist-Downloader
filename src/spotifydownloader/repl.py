"""Interactive REPL: paste a public Spotify playlist URL, get an MP3 folder."""

import time

from spotdl import Spotdl
from spotdl.types.playlist import PlaylistError

from spotifydownloader.config import ConfigError, load_config
from spotifydownloader.download_log import (
    close_log,
    log_song_result,
    log_summary,
    open_log,
)
from spotifydownloader.spotdl_client import (
    create_client,
    download_songs,
    expected_path,
    fetch_playlist_songs,
)

EXIT_COMMANDS = {"quit", "exit", "q"}


def process_playlist(client: Spotdl, playlist_url: str) -> None:
    start = time.monotonic()

    try:
        songs = fetch_playlist_songs(client, playlist_url)
    except PlaylistError as exc:
        print(f"Could not read playlist: {exc}")
        return
    except Exception as exc:
        print(f"Failed to fetch playlist from Spotify: {exc}")
        return

    if not songs:
        print("No tracks found in that playlist.")
        return

    playlist_name = songs[0].list_name or "playlist"
    print(f"Found {len(songs)} track(s) in '{playlist_name}'.")

    already_present = []
    to_download = []
    for song in songs:
        if expected_path(client, song).exists():
            already_present.append(song)
        else:
            to_download.append(song)

    target_dir = expected_path(client, songs[0]).parent
    logger, handler = open_log(target_dir)
    logger.info("Playlist: %s (%s)", playlist_name, playlist_url)
    logger.info("Tracks found: %d", len(songs))
    logger.info("Full track list: %s", [song.display_name for song in songs])

    if already_present:
        print(f"{len(already_present)} track(s) already downloaded, skipping:")
        for song in already_present:
            print(f"  - {song.display_name}")
            log_song_result(logger, song, "SKIP (already present)")

    succeeded = []
    failed = []
    try:
        if to_download:
            print(f"Downloading {len(to_download)} track(s)...")
            results = download_songs(client, to_download)
            for song, path in results:
                if path is not None:
                    succeeded.append(song)
                    log_song_result(logger, song, "OK")
                else:
                    failed.append(song)
                    log_song_result(logger, song, "FAIL")
    except Exception as exc:
        print(f"Download failed: {exc}")
        logger.error("Download failed: %s", exc)
    finally:
        elapsed = time.monotonic() - start

        print("\nSummary:")
        print(f"  Already present: {len(already_present)}")
        print(f"  Downloaded:      {len(succeeded)}")
        print(f"  Failed:          {len(failed)}")
        if failed:
            print("  Failed track(s):")
            for song in failed:
                print(f"    - {song.display_name}")
        print(f"  Time elapsed:    {elapsed:.1f}s")
        print(f"  Log: {target_dir / 'spotifydownloader.log'}\n")

        log_summary(
            logger,
            playlist_name,
            playlist_url,
            total=len(songs),
            already_present=len(already_present),
            downloaded=len(succeeded),
            failed=len(failed),
            elapsed_seconds=elapsed,
        )
        close_log(logger, handler)


def run(
    playlist_url: str | None = None, output_dir_override: str | None = None
) -> None:
    try:
        config = load_config(output_dir_override)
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
        except EOFError, KeyboardInterrupt:
            print()
            break

        if not url:
            continue
        if url.lower() in EXIT_COMMANDS:
            break

        process_playlist(client, url)
