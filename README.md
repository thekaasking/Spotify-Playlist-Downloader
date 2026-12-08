# spotifydownloader

Small REPL tool: paste a public Spotify playlist URL, it reads the tracklist and downloads the audio with `spotdl`.

Unlike [savify](https://github.com/LaurenceRawlings/savify), the other free option, this only falls back to a loose, unscored YouTube match for tracks spotdl's stricter matching can't find - see [vs. savify](#vs-savify).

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

Or a single track, with `--track`/`-t`:

```bash
uv run spotifydownloader --track "https://open.spotify.com/track/<id>"
```

Downloads land in `<DOWNLOAD_DIR>/<playlist name>/`, defaulting to `downloads/` (relative to wherever you run the app) - override with `--output-dir`/`-o`, or the `DOWNLOAD_DIR` env var (the CLI flag wins if both are set). Re-running against the same playlist skips tracks that are already on disk instead of re-downloading them.

Since the app runs under WSL, pointing `DOWNLOAD_DIR` at a Windows folder needs its WSL `/mnt/` form, not a drive letter - e.g. your Windows `Music\Downloads` folder is `/mnt/c/Users/<user>/Music/Downloads`. This repo's own `.env` sets `DOWNLOAD_DIR` there so downloads show up alongside everything else in Windows' Music folder.

Tracks that map to the same filename are downloaded once. Each run also (re)writes `<playlist name>.m3u8` in the playlist folder, listing the downloaded tracks in Spotify order. If YouTube starts demanding a bot check, the run stops early; re-run later to pick up the rest.

Each playlist folder gets its own `spotifydownloader.log`, appended to on every run, with a timestamped line per track (already-present/downloaded/failed, plus album/duration/URL) and a summary line with the elapsed time.

## When spotdl can't find a match

spotdl normally matches each track by searching YouTube Music's catalog and scoring results against *all* of the track's credited artists. That fails for some tracks - e.g. a remix where Spotify credits the remixer as an extra artist, but the uploaded video's title/credits don't include them, so every candidate gets rejected as a non-match even though a good video exists.

When that happens, this tool retries with a plain YouTube search for `<primary artist> - <title> audio` (no artist-list scoring, just trusting YouTube's own ranking for the top hit - the same approach [savify](https://github.com/LaurenceRawlings/savify) uses), then embeds the correct Spotify metadata onto whatever audio that finds. Use `--track` to test this against a single track without running a whole playlist.

## vs. savify

[savify](https://github.com/LaurenceRawlings/savify) is the other well-known free/open-source Spotify-playlist-to-MP3 tool (spotsaver.net is the paid one this project was built to avoid paying for). Concretely, vs. this repo:

| Aspect | savify | this tool |
| --- | --- | --- |
| Matching | Loose YouTube search (`ytsearch:<artist> - <title> audio`, takes the #1 hit, no scoring) for **every** track | spotdl's stricter YouTube Music catalog match + similarity scoring first; falls back to the same loose search savify always uses, but only for tracks that fail the strict match |
| Tags embedded | title, artist, album, track/disc number, cover art | all of that, plus genre, ISRC, lyrics, and Spotify popularity (via spotdl's tagger, used for every track including fallback ones) |
| Workflow | General-purpose: single tracks, albums, artists, liked songs | Built around playlists specifically: per-playlist subfolders, skip-already-downloaded on re-run, and a persistent per-playlist log (`spotifydownloader.log`) with a timestamped OK/FAIL/SKIP line per track |
| Maintenance | Last commit 2021 | Built on spotdl/yt-dlp, both with releases within the last month |

Net effect: savify's "always loose match" means every track in a playlist carries some risk of grabbing the wrong video (wrong remix, a lyric video, etc.), not just the edge cases. This tool only takes that risk for the tracks that genuinely need it.

## Why no official Spotify API for playlist reading

Spotify's official Web API refuses to list the tracks of any playlist your account doesn't own - a 403, even for playlists that are fully public. That would break the entire point of this tool (downloading *other* people's playlists), so it doesn't use the official API for that step at all.

Instead it uses spotdl's own playlist reader, which talks to the same internal endpoint the public web player (open.spotify.com) itself uses. No login, no OAuth, works for any public playlist. Your `SPOTIFY_CLIENT_ID`/`SECRET` are still needed - spotdl uses those (via plain client-credentials, no user login) for track metadata and search when downloading.

## Layout

- `spotdl_client.py` - playlist URL → songs, songs → downloaded audio (with the YouTube fallback search for songs spotdl's own matching misses), and the already-on-disk check (spotdl)
- `download_log.py` - the per-playlist log file
- `playlist_file.py` - the `.m3u8` playlist file
- `repl.py` - the loop that ties input to output, prints progress/summary
- `config.py` - env var loading
- `__init__.py` - argparse entry point (REPL vs. one-shot playlist/track URL, `--track`, `--output-dir`)

## License

MIT, see [LICENSE](LICENSE).

Use at your own risk. This downloads audio from third-party sources, which may violate Spotify's Terms of Service and/or copyright law depending on what you download and where you live - that's on you, not this project.
