# AGENTS.md

Context for coding agents working in this repo. Setup for humans is in `README.md`.

## What this is

**Pic Lyric**: upload a photo, get 3 songs from the user's own Spotify playlists whose lyrics mention what's in the photo. The goal is picking the music sticker for an Instagram Story. Example: a photo with a snake → "3 Headed Snake" by Gunna. It's a single-user app that runs locally; there is no deployment yet.

Stack: Python 3.12, FastAPI, a single static HTML page, [TypeSafe](https://docs.typesafe.ai) **Jev** for judgments, Spotify Web API via spotipy, lyrics from LRCLIB.

## Pipeline and files

| Step | Who | File |
|---|---|---|
| **Sync**: every song in playlists the user *created*, plus lyrics, cached to `data/library.json` | code | `app/library.py` |
| **English filter**: share of common English words ≥ `ENGLISH_THRESHOLD` (0.25) | code | `app/library.py` |
| **Detect**: one request, photo in state, one Noul per vocabulary thing: "Is there a {thing} in `photo`?" | Jev | `app/matcher.py` |
| **Shortlist**: songs mentioning a detected thing (> 0.7), weighted by rarity (log N/df) × mention count; top 30 | code | `app/matcher.py` |
| **Re-rank**: one request per song, lyrics only (no photo), one Score (0–3) per detected thing: how central it is to the song | Jev | `app/matcher.py` |
| **Pick**: Σ detection × rarity × (1 + prominence); top 3 | code | `app/matcher.py` |

- `app/questions.py`: **all** Jev question wording, the model name, and thresholds. Keep them here.
- `app/vocab.py`: photographable things → the words lyrics use for them ("whip"/"benz" → car). Only things that the synced lyrics mention are asked about, so adding entries is cheap.
- `app/main.py`: routes `/login`, `/callback`, `/status`, `POST /sync`, `POST /recommend`.
- `static/index.html`: upload page with vanilla JS.

## Design rules

- **Jev makes judgments; code makes decisions.** Ask Jev small, observable questions ("Is there a snake?", "How central is a snake to this song?"). Rank, threshold and combine in code. Don't ask Jev "which song fits best?"
- When a result looks wrong, check the pipeline before the wording. The first real bug was the code shortlist dropping the right song before Jev saw it (it ranked #609 of 896), not a bad Jev answer.
- A failed TypeSafe call is an error (HTTP 502), never a "no match".
- Avoid prompt gymnastics: no criteria that name specific test songs, and no thresholds fitted to one photo.
- The installed `typesafe:typesafe-ai` skill and https://docs.typesafe.ai/llms.txt are the reference for the Jev API.

## Gotchas

- **Python:** the system `python3` is 3.8; the TypeSafe SDK needs 3.11+. Always use `.venv/bin/python` (3.12). Run scripts from the repo root with `PYTHONPATH=.`.
- **Images:** need the `TypeSafe-Danger-Zone-Images: true` header (`questions.IMAGE_HEADERS`). `prepare_image` resizes to Jev's 280–1568 px limits.
- **Spotify development mode:** the app can only read playlists the user owns; others return 403, so `spotify_tracks` skips them up front. Liked Songs are intentionally excluded. Use the redirect URI `http://127.0.0.1:8000/callback` (Spotify rejects `localhost`). Changing OAuth scopes in `main.py` forces a reconnect.
- **Sync is slow:** the first run fetches about 5,000 songs and takes 15–30 minutes. It checkpoints every 200 songs. `uvicorn --reload` restarts on any file edit and **kills a running sync**, so check with the user before editing code while a sync runs.
- **LRCLIB:** `lyrics_status` is `found` or `not_found` (final) or `error` (retried on the next sync). Never cache a transient failure as "no lyrics".
- **Duplicates:** the same song appears under several Spotify track IDs. `recommend` de-duplicates by (title, artist).
- **Secrets and data:** `.env`, `data/` (token and lyrics cache) and `.venv/` are git-ignored. Keep it that way.

## Testing

- No automated tests yet. Use a small offline check for code-only logic (vocab, English filter, image resizing).
- **Live TypeSafe requests need the user's permission first.** Say what is sent (photos may show people's faces) and the rough cost. It's cheap: about $0.04 per million input tokens, and one recommendation is about 30 requests.
- **Regression case:** `../Snake.jpg` (outside the repo, in the parent GitHub folder) must return "3 Headed Snake" at #1 with "snake: what the song is about". Run it through `matcher.recommend(open(path, "rb").read(), library.load())` with `.env` loaded.
- **Known weakness:** words with two meanings. "Ring" (jewelry vs. phone) put "Ring Ring" at #3 on the snake photo; "python" and "ice" have the same problem.

## Roadmap

- **v1 (MVP):** the snake test passes. Remaining: escape song titles in `index.html` (they're inserted with `innerHTML`); a Jev check for word sense (does the song use the word in the photo's sense?); re-sync to retry LRCLIB errors.
- **v1.1, Story features:** a big matched lyric line with a Copy button; the music sticker start time from LRCLIB synced lyrics ("start at 1:42"); a phone-friendly upload page; an Open in Spotify button.
- **v2:** hosting so it works from the phone; mood/vibe matching with Jev; a bigger vocabulary or an open-ended tagger; 👍/👎 feedback; scheduled sync.
- **Out of scope:** auto-posting to Instagram (no API for music stickers); other users (Spotify development mode allows only allow-listed accounts); non-English songs.

## Conventions

- Match the existing style: small modules, short docstrings, comments only where the reason isn't obvious.
- Commit only when asked; the user pushes themselves. Commits end with the `Co-Authored-By` attribution line.
