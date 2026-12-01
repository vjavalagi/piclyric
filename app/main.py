import os
from pathlib import Path

import spotipy
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse, RedirectResponse
from spotipy.oauth2 import SpotifyOAuth
from typesafe_sdk import TypeSafeError

load_dotenv()

from . import library, matcher  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
app = FastAPI(title="Pic Lyric")

auth = SpotifyOAuth(
    client_id=os.environ["SPOTIFY_CLIENT_ID"],
    client_secret=os.environ["SPOTIFY_CLIENT_SECRET"],
    redirect_uri=os.environ.get("SPOTIFY_REDIRECT_URI", "http://127.0.0.1:8000/callback"),
    scope="playlist-read-private playlist-read-collaborative",
    cache_handler=spotipy.CacheFileHandler(cache_path=str(ROOT / "data" / ".spotify_token")),
    open_browser=False,
)


def spotify() -> spotipy.Spotify:
    if not auth.validate_token(auth.cache_handler.get_cached_token()):
        raise HTTPException(401, "Log in to Spotify first.")
    return spotipy.Spotify(auth_manager=auth)


@app.get("/")
def index():
    return FileResponse(ROOT / "static" / "index.html")


@app.get("/login")
def login():
    (ROOT / "data").mkdir(exist_ok=True)
    return RedirectResponse(auth.get_authorize_url())


@app.get("/callback")
def callback(code: str):
    auth.get_access_token(code, as_dict=False)
    return RedirectResponse("/")


@app.get("/status")
def status():
    tracks = library.load()
    return {
        "logged_in": bool(auth.validate_token(auth.cache_handler.get_cached_token())),
        "tracks": len(tracks),
        "with_lyrics": sum(1 for t in tracks if t.get("lyrics")),
        "english": sum(1 for t in tracks if t.get("english")),
    }


@app.post("/sync")
async def sync():
    return await library.sync(spotify())


@app.post("/recommend")
async def recommend(photo: UploadFile):
    data = await photo.read()
    try:
        return await matcher.recommend(data, library.load())
    except TypeSafeError as e:
        # A failed call is an error, never a "no match".
        raise HTTPException(502, f"TypeSafe request failed: {e}") from e
