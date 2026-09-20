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


def load_config() -> Config:
    """Load configuration from the environment (and a .env file, if present)."""

    load_dotenv()

    client_id = os.environ.get("SPOTIFY_CLIENT_ID")
    client_secret = os.environ.get("SPOTIFY_CLIENT_SECRET")

    if not client_id or not client_secret:
        raise ConfigError(
            "SPOTIFY_CLIENT_ID and SPOTIFY_CLIENT_SECRET must be set "
            "(see .env.example)."
        )

    output_dir = os.environ.get("DOWNLOAD_DIR", "downloads")

    return Config(client_id=client_id, client_secret=client_secret, output_dir=output_dir)
