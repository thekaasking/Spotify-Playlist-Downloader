"""Configuration loading for spotifydownloader."""

import os
from dataclasses import dataclass

from dotenv import load_dotenv


class ConfigError(Exception):
    """Raised when required configuration is missing."""


@dataclass
class Config:
    client_id: str
    client_secret: str
    output_dir: str


def load_config(output_dir_override: str | None = None) -> Config:
    """Load configuration from the environment (and a .env file, if present).

    `output_dir_override` (e.g. from a CLI flag) wins over `DOWNLOAD_DIR`,
    which wins over the "downloads" default.
    """

    load_dotenv()

    client_id = os.environ.get("SPOTIFY_CLIENT_ID")
    client_secret = os.environ.get("SPOTIFY_CLIENT_SECRET")

    if not client_id or not client_secret:
        raise ConfigError(
            "SPOTIFY_CLIENT_ID and SPOTIFY_CLIENT_SECRET must be set "
            "(see .env.example)."
        )

    output_dir = output_dir_override or os.environ.get("DOWNLOAD_DIR", "downloads")

    return Config(client_id=client_id, client_secret=client_secret, output_dir=output_dir)
