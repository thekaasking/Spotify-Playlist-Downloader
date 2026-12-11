"""Interactive REPL: paste a public Spotify playlist URL, get an MP3 folder."""

import time
from collections import Counter

from spotdl import Spotdl
from spotdl.types.playlist import PlaylistError

from spotifydownloader.config import ConfigError, load_config
from spotifydownloader.download_log import (
    close_log,
    log_song_result,
    log_summary,
    open_log,
)
from spotifydownloader.playlist_file import write_m3u8
from spotifydownloader.spotdl_client import (
    create_client,
    download_songs,
    expected_path,
    failure_category,
    fetch_playlist_songs,
    tool_versions,
)

EXIT_COMMANDS = {"quit", "exit", "q"}

# Consecutive bot-check failures (with no success in between) before giving up.
BOT_CHECK_LIMIT = 5


def process_playlist(client: Spotdl, playlist_url: str) -> None:
    start = time.monotonic()
    print("Reading playlist (this can take a few minutes)...")

    try:
        songs, fetch_errors = fetch_playlist_songs(client, playlist_url)
    except PlaylistError as exc:
        print(f"Could not read playlist: {exc}")
        return
    except Exception as exc:
        print(f"Failed to fetch playlist from Spotify: {exc}")
        return

    for error in fetch_errors:
        print(f"Skipped while reading playlist: {error}")

    if not songs:
        print("No tracks found in that playlist.")
        return

    playlist_name = songs[0].list_name or "playlist"
    print(f"Found {len(songs)} track(s) in '{playlist_name}'.")

    already_present = []
    to_download = []
    duplicates = []
    tracks = {}  # filename -> (song, path), in playlist order
    for song in songs:
        path = expected_path(client, song)
        # casefold: Windows drives treat names differing only in case as one file
        key = str(path).casefold()
        if key in tracks:
            duplicates.append(song)
            continue
        tracks[key] = (song, path)
        if path.exists():
            already_present.append(song)
        else:
            to_download.append(song)

    target_dir = expected_path(client, songs[0]).parent
    logger, handler = open_log(target_dir)
    logger.info("Playlist: %s (%s)", playlist_name, playlist_url)
    logger.info("Versions: %s", tool_versions())
    logger.info("Tracks found: %d", len(songs))
    for error in fetch_errors:
        logger.error("Skipped while reading playlist: %s", error)
    logger.info("Full track list: %s", [song.display_name for song in songs])

    if already_present:
        print(f"{len(already_present)} track(s) already downloaded, skipping:")
        for song in already_present:
            print(f"  - {song.display_name}")
            log_song_result(logger, song, "SKIP (already present)")

    if duplicates:
        print(f"Skipping {len(duplicates)} duplicate track(s).")
        for song in duplicates:
            log_song_result(logger, song, "SKIP (duplicate)")

    succeeded = []
    failed = []
    causes = Counter()
    bot_checks_in_a_row = 0
    try:
        if to_download:
            print(f"Downloading {len(to_download)} track(s)...")
            results = download_songs(client, to_download)
            for number, (song, path, reason) in enumerate(results, start=1):
                status = "OK" if path is not None else "FAIL"
                print(f"[{number}/{len(to_download)}] {status} {song.display_name}")
                log_song_result(logger, song, status, reason)

                if path is not None:
                    succeeded.append(song)
                    bot_checks_in_a_row = 0
                    continue

                failed.append(song)
                category = failure_category(reason)
                causes[category] += 1
                if category == "bot check":
                    bot_checks_in_a_row += 1
                if bot_checks_in_a_row >= BOT_CHECK_LIMIT:
                    message = (
                        "YouTube is blocking you, stopping early. Try again later, "
                        "or without a VPN."
                    )
                    print(message)
                    logger.error(message)
                    break
    except Exception as exc:
        print(f"Download failed: {exc}")
        logger.error("Download failed: %s", exc)
    except KeyboardInterrupt:
        print("\nInterrupted.")
        logger.warning("Interrupted by user")
        raise
    finally:
        elapsed = time.monotonic() - start

        print("\nSummary:")
        print(f"  Already present: {len(already_present)}")
        print(f"  Downloaded:      {len(succeeded)}")
        print(f"  Failed:          {len(failed)}")
        not_attempted = len(to_download) - len(succeeded) - len(failed)
        if not_attempted:
            print(f"  Not attempted:   {not_attempted}")
            logger.info("Not attempted: %d", not_attempted)
        if duplicates:
            print(f"  Duplicates:      {len(duplicates)}")
        if causes:
            breakdown = ", ".join(f"{n} {cause}" for cause, n in causes.most_common())
            print(f"  Failure causes:  {breakdown}")
            logger.info("Failure causes: %s", breakdown)
        if failed:
            print("  Failed track(s):")
            for song in failed:
                print(f"    - {song.display_name}")
        print(f"  Time elapsed:    {elapsed:.1f}s")
        try:
            playlist_file = write_m3u8(target_dir, list(tracks.values()))
            print(f"  Playlist file: {playlist_file}")
        except OSError as exc:
            print(f"  Could not write playlist file: {exc}")
            logger.error("Could not write playlist file: %s", exc)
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
        try:
            process_playlist(client, playlist_url)
        except KeyboardInterrupt:
            raise SystemExit(130) from None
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

        try:
            process_playlist(client, url)
        except KeyboardInterrupt:
            # Exit: spotdl's event loop still holds the interrupted downloads.
            break
