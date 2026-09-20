import argparse

from spotifydownloader.repl import run


def main() -> None:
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
    args = parser.parse_args()
    run(args.playlist_url)
