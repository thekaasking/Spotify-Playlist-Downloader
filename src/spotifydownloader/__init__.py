import argparse
import sys

from spotifydownloader.repl import run


def main() -> None:
    # Without this, our prints can get buffered and interleave out of order
    # with spotdl's own (async, unbuffered) progress/error logging whenever
    # stdout isn't a live terminal (piped, redirected to a file, etc.).
    sys.stdout.reconfigure(line_buffering=True)

    parser = argparse.ArgumentParser(
        prog="spotifydownloader",
        description="Download a public Spotify playlist as local audio files.",
    )
    parser.add_argument(
        "playlist_url",
        nargs="?",
        default=None,
        help="Spotify playlist URL to download directly, skipping the REPL.",
    )
    parser.add_argument(
        "-t",
        "--track",
        dest="track_url",
        default=None,
        help="Download a single Spotify track URL directly, instead of a "
        "playlist (handy for testing the YouTube fallback search on one "
        "track without running a whole playlist).",
    )
    parser.add_argument(
        "-o",
        "--output-dir",
        default=None,
        help="Folder to save downloads to (default: $DOWNLOAD_DIR or 'downloads').",
    )
    args = parser.parse_args()
    if args.playlist_url and args.track_url:
        parser.error("pass either a playlist URL or --track, not both")
    run(args.track_url or args.playlist_url, output_dir_override=args.output_dir)
