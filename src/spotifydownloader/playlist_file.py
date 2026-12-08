"""Write an .m3u8 playlist that keeps the Spotify track order."""

import re
from pathlib import Path

from spotdl.types.song import Song


def _entry_path(path: Path) -> str:
    """Windows form for files on a Windows drive (Rekordbox runs on Windows),
    otherwise relative to the playlist file, which sits in the same folder."""

    match = re.match(r"/mnt/([a-z])/(.*)", path.resolve().as_posix())
    if match:
        windows_path = match[2].replace("/", "\\")
        return f"{match[1].upper()}:\\{windows_path}"
    return path.name


def write_m3u8(target_dir: Path, tracks: list[tuple[Song, Path]]) -> Path:
    """(Re)write `<target_dir>/<folder name>.m3u8`, listing the tracks on disk."""

    lines = ["#EXTM3U"]
    for song, path in tracks:
        if path.exists():
            lines.append(f"#EXTINF:{song.duration},{song.display_name}")
            lines.append(_entry_path(path))

    playlist_path = target_dir / f"{target_dir.name}.m3u8"
    playlist_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return playlist_path
