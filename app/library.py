"""Songs from the Spotify playlists you created, joined with lyrics from LRCLIB and cached on disk."""

import asyncio
import json
import re
from pathlib import Path

import httpx
import spotipy

from .vocab import things_mentioned

CACHE = Path(__file__).resolve().parent.parent / "data" / "library.json"
LRCLIB = "https://lrclib.net/api"
USER_AGENT = "piclyric/0.1 (https://github.com/vjavalagi/piclyric)"

# Share of words in the lyrics that are common English words. English lyrics in your library score
# 0.35+, while Punjabi, Hindi, French and Spanish ones score 0.15 or less.
ENGLISH_THRESHOLD = 0.25
COMMON_ENGLISH = set("""
the a an and or but i you me my your we our us he she it they them his her its their is am are was were be been
to of in on at for with from by up down out over into about this that these those what when where who why how not
no don't do does did have has had can could will would should just like all so if then than there here now got get
go going know love baby yeah oh feel want need say said see make take come one time way back off too only still
never ever i'm it's
""".split())
_WORD = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)?")


def is_english(lyrics: str) -> bool:
    words = _WORD.findall(lyrics.lower())
    return sum(w in COMMON_ENGLISH for w in words) / max(len(words), 1) >= ENGLISH_THRESHOLD


# Outcome of a lyrics lookup. Only FOUND and NOT_FOUND are final; ERROR is retried on the next sync.
FOUND, NOT_FOUND, ERROR = "found", "not_found", "error"


def load() -> list[dict]:
    if CACHE.exists():
        return json.loads(CACHE.read_text())
    return []


def _track(t: dict | None) -> dict | None:
    if not t or t.get("type", "track") != "track" or t.get("is_local") or not t.get("id"):
        return None
    return {
        "id": t["id"],
        "name": t["name"],
        "artist": t["artists"][0]["name"],
        "album": t["album"]["name"],
        "duration": round(t["duration_ms"] / 1000),
        "url": t["external_urls"].get("spotify"),
        "image": (t["album"]["images"] or [{}])[0].get("url"),
    }


def _pages(sp: spotipy.Spotify, page: dict):
    while page:
        yield from page["items"]
        page = sp.next(page) if page.get("next") else None


def spotify_tracks(sp: spotipy.Spotify) -> tuple[list[dict], list[str]]:
    """Every song in playlists you created, de-duplicated. Returns (tracks, names of skipped playlists)."""
    me = sp.current_user()["id"]
    tracks: dict[str, dict] = {}
    skipped = []
    for playlist in _pages(sp, sp.current_user_playlists(limit=50)):
        if playlist["owner"]["id"] != me:
            skipped.append(playlist["name"])
            continue
        try:
            for item in _pages(sp, sp.playlist_items(playlist["id"], limit=100, additional_types=("track",))):
                # Newer API responses name the field "item"; older ones "track".
                if t := _track(item.get("track") or item.get("item")):
                    tracks.setdefault(t["id"], t)
        except spotipy.SpotifyException:
            skipped.append(playlist["name"])

    return list(tracks.values()), skipped


async def _lyrics(client: httpx.AsyncClient, track: dict) -> tuple[str, str | None]:
    params = {
        "track_name": track["name"],
        "artist_name": track["artist"],
        "album_name": track["album"],
        "duration": track["duration"],
    }
    r = await client.get(f"{LRCLIB}/get", params=params)
    if r.status_code == 200 and r.json().get("plainLyrics"):
        return FOUND, r.json()["plainLyrics"]
    if r.status_code not in (200, 404):
        return ERROR, None
    # Exact match failed (album or duration differ); fall back to a looser search.
    r = await client.get(f"{LRCLIB}/search", params={"track_name": track["name"], "artist_name": track["artist"]})
    if r.status_code != 200:
        return ERROR, None
    for hit in r.json():
        if hit.get("plainLyrics"):
            return FOUND, hit["plainLyrics"]
    return NOT_FOUND, None


def _save(library: list[dict]) -> None:
    for t in library:
        t["english"] = bool(t.get("lyrics")) and is_english(t["lyrics"])
        # Non-English songs are kept in the cache but never matched.
        t["things"] = sorted(things_mentioned(t["lyrics"])) if t["english"] else []
    CACHE.parent.mkdir(exist_ok=True)
    CACHE.write_text(json.dumps(library))


async def sync(sp: spotipy.Spotify) -> dict:
    """Fetch tracks, and lyrics for any track without a final lookup result."""
    cached = {t["id"]: t for t in load()}
    tracks, skipped = spotify_tracks(sp)

    library = [cached.get(t["id"], t) for t in tracks]
    todo = [t for t in library if t.get("lyrics_status") not in (FOUND, NOT_FOUND)]

    sem = asyncio.Semaphore(4)
    done = 0

    async with httpx.AsyncClient(headers={"User-Agent": USER_AGENT}, timeout=45) as client:
        async def fill(track: dict) -> None:
            async with sem:
                for attempt in range(3):
                    try:
                        track["lyrics_status"], track["lyrics"] = await _lyrics(client, track)
                    except httpx.HTTPError:
                        track["lyrics_status"], track["lyrics"] = ERROR, None
                    if track["lyrics_status"] != ERROR:
                        break
                    await asyncio.sleep(2 ** attempt)
            # Checkpoint so an interrupted first sync keeps what it fetched.
            nonlocal done
            done += 1
            if done % 200 == 0:
                _save(library)

        await asyncio.gather(*(fill(t) for t in todo))

    _save(library)
    status = [t.get("lyrics_status") for t in library]
    return {
        "tracks": len(library),
        "with_lyrics": status.count(FOUND),
        "english": sum(t["english"] for t in library),
        "no_lyrics_available": status.count(NOT_FOUND),
        "lookup_errors": status.count(ERROR),
        "skipped_playlists": skipped,
    }
