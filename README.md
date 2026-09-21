# spotifydownloader

Small REPL tool: paste a public Spotify playlist URL, it reads the tracklist and downloads the audio with spotdl.

Built this (together with Claude) because I wanted to download some music to practice DJing with. Rekordbox allows you to stream directly from Spotify, but it doesn't let you export the tracks to local files for offline use. Also because spotsaver.net put "download all songs in a playlist" behind a premium paywall, so this fills the gap.

## Setup

Runs under WSL (not native Windows) because spotdl needs ffmpeg and a working Deno/yt-dlp toolchain, which are easier to keep sane on Linux.

```bash
cp .env.example .env
# fill in SPOTIFY_CLIENT_ID / SPOTIFY_CLIENT_SECRET from https://developer.spotify.com/dashboard
uv sync
```

You'll also need ffmpeg on PATH inside WSL (`sudo apt install ffmpeg` or similar).

## Running

REPL mode:

```bash
uv run spotifydownloader
```

```text
playlist url> https://open.spotify.com/playlist/37i9dQZF1DXcBWIGoYBM5M
Found 50 track(s) in 'my playlist'.
Downloading 50 track(s)...

Summary:
  Already present: 0
  Downloaded:      48
  Failed:          2
  Failed track(s):
    - Some Artist - Some Track
    - Another Artist - Another Track
  Time elapsed:    263.4s
  Log: downloads/my playlist/spotifydownloader.log

playlist url> quit
```

Or one-shot from the CLI, skipping the REPL entirely:

```bash
uv run spotifydownloader "https://open.spotify.com/playlist/37i9dQZF1DXcBWIGoYBM5M"
```

Downloads land in `<DOWNLOAD_DIR>/<playlist name>/`, defaulting to `downloads/` (relative to wherever you run the app) - override with `--output-dir`/`-o`, or the `DOWNLOAD_DIR` env var (the CLI flag wins if both are set). Re-running against the same playlist skips tracks that are already on disk instead of re-downloading them.

Since the app runs under WSL, pointing `DOWNLOAD_DIR` at a Windows folder needs its WSL `/mnt/` form, not a drive letter - e.g. your Windows `Music\Downloads` folder is `/mnt/c/Users/<user>/Music/Downloads`. This repo's own `.env` sets `DOWNLOAD_DIR` there so downloads show up alongside everything else in Windows' Music folder.

Each playlist folder gets its own `spotifydownloader.log`, appended to on every run, with a timestamped line per track (already-present/downloaded/failed, plus album/duration/URL) and a summary line with the elapsed time.

## Why no official Spotify API for playlist reading

Spotify's official Web API refuses to list the tracks of any playlist your account doesn't own - a 403, even for playlists that are fully public. That would break the entire point of this tool (downloading *other* people's playlists), so it doesn't use the official API for that step at all.

Instead it uses spotdl's own playlist reader, which talks to the same internal endpoint the public web player (open.spotify.com) itself uses. No login, no OAuth, works for any public playlist. Your `SPOTIFY_CLIENT_ID`/`SECRET` are still needed - spotdl uses those (via plain client-credentials, no user login) for track metadata and search when downloading.

## Layout

- `spotdl_client.py` - playlist URL → songs, songs → downloaded audio, and the already-on-disk check (spotdl)
- `download_log.py` - the per-playlist log file
- `repl.py` - the loop that ties input to output, prints progress/summary
- `config.py` - env var loading
- `__init__.py` - argparse entry point (REPL vs. one-shot playlist URL, `--output-dir`)

## License

MIT, see [LICENSE](LICENSE).

Use at your own risk. This downloads audio from third-party sources, which may violate Spotify's Terms of Service and/or copyright law depending on what you download and where you live - that's on you, not this project.
