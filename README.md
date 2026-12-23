# Pic Lyric

Upload a photo, get songs from your Spotify playlists whose lyrics mention what's in it. Built for picking the music sticker on an Instagram Story.

## How it works

1. **Sync**: pulls every song in the Spotify playlists you created and fetches lyrics from [LRCLIB](https://lrclib.net), cached in `data/library.json`. Non-English songs are excluded.
2. **Detect** (Jev): one request asks "Is there a {thing} in `photo`?" for every thing in `app/vocab.py` that your lyrics mention.
3. **Shortlist** (code): songs mentioning a detected thing (probability > 0.7), weighted so rare things (a snake) count more than common ones (a hat). Top 30 go on.
4. **Re-rank** (Jev): one request per shortlisted song scores how central each detected thing is to the song, from one passing line to what the song is about. Code combines that with detection and rarity; top 3 win.

All question wording and thresholds live in `app/questions.py`.

## Setup

Requires Python 3.11+.

1. TypeSafe key: create one at https://console.typesafe.ai/
2. Spotify app: at https://developer.spotify.com/dashboard create an app, select **Web API**, and add the redirect URI `http://127.0.0.1:8000/callback`.
3. `cp .env.example .env` and fill in the three keys.
4. Install and run:

   ```sh
   python3.12 -m venv .venv
   .venv/bin/pip install -r requirements.txt
   .venv/bin/uvicorn app.main:app --reload
   ```

5. Open http://127.0.0.1:8000 (use `127.0.0.1`, not `localhost`; Spotify requires the exact redirect host), connect Spotify, click **Sync library**, upload a photo.
