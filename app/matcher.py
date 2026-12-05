"""Photo -> songs. Jev makes the judgments; this module decides what to do with them."""

import asyncio
import io
import math

import PIL.Image
from typesafe_sdk import AsyncTypeSafeClient, Image

from . import questions as q
from .vocab import matching_lines, mention_count

# Jev accepts 280-1568 px per side.
MIN_SIDE, MAX_SIDE = 280, 1568


def prepare_image(data: bytes) -> Image:
    img = PIL.Image.open(io.BytesIO(data))
    img = img.convert("RGB")
    scale = min(1.0, MAX_SIDE / max(img.size))
    scale = max(scale, MIN_SIDE / min(img.size))
    if scale != 1.0:
        img = img.resize((max(MIN_SIDE, round(img.width * scale)), max(MIN_SIDE, round(img.height * scale))))
    # Panoramas too extreme to fit both limits get center-cropped on the long side.
    if max(img.size) > MAX_SIDE:
        w, h = min(img.width, MAX_SIDE), min(img.height, MAX_SIDE)
        left, top = (img.width - w) // 2, (img.height - h) // 2
        img = img.crop((left, top, left + w, top + h))
    return Image.from_pil(img, format="jpeg")


async def detect_things(client: AsyncTypeSafeClient, photo: Image, vocab: list[str]) -> dict[str, float]:
    """Stage 1: probability that each vocabulary thing is in the photo, in one request."""
    ids = {f"thing_{i}": thing for i, thing in enumerate(vocab)}
    response = await client.system_one(
        model=q.MODEL,
        state={"photo": photo},
        questions={qid: q.thing_in_photo(thing) for qid, thing in ids.items()},
        extra_headers=q.IMAGE_HEADERS,
    )
    return {thing: response.nouls[qid].noul for qid, thing in ids.items()}


async def prominence(client: AsyncTypeSafeClient, song: dict, things: list[str]) -> dict[str, float]:
    """Stage 2: how central each photo thing is to this song, from 0 (one passing line) to 3 (what it's about)."""
    ids = {f"thing_{i}": thing for i, thing in enumerate(things)}
    response = await client.system_one(
        model=q.MODEL,
        state={"song": {"title": song["name"], "artist": song["artist"], "lyrics": song["lyrics"]}},
        questions={qid: q.prominence_in_song(thing) for qid, thing in ids.items()},
    )
    return {thing: response.scores[qid].score for qid, thing in ids.items()}


LEVELS = ["one line", "a few lines", "in the hook", "what the song is about"]


async def recommend(image_bytes: bytes, library: list[dict]) -> dict:
    # The same song can appear under several Spotify track IDs; keep one.
    unique = {(s["name"].lower(), s["artist"].lower()): s for s in library if s.get("lyrics") and s.get("things")}
    songs = list(unique.values())
    vocab = sorted({t for s in songs for t in s["things"]})
    if not vocab:
        return {"detected": {}, "songs": [], "note": "No songs with matchable lyrics. Sync your library first."}

    photo = prepare_image(image_bytes)

    async with AsyncTypeSafeClient() as client:
        probs = await detect_things(client, photo, vocab)
        present = {t: p for t, p in probs.items() if p > q.PRESENT_THRESHOLD}
        if not present:
            return {"detected": {}, "songs": [], "note": "Nothing in the photo matched anything your lyrics mention."}

        # Rare things identify the photo better than common ones: a snake is in 50 of your songs, a hat in hundreds.
        df = {t: sum(t in s["things"] for s in songs) for t in present}
        rarity = {t: math.log(len(songs) / df[t]) for t in present}

        def overlap(s: dict) -> float:
            return sum(present[t] * rarity[t] * math.log1p(mention_count(s["lyrics"], t)) for t in present if t in s["things"])

        shortlist = sorted((s for s in songs if overlap(s) > 0), key=overlap, reverse=True)[: q.SHORTLIST_SIZE]

        sem = asyncio.Semaphore(8)

        async def judge(song: dict) -> dict[str, float]:
            async with sem:
                return await prominence(client, song, [t for t in present if t in song["things"]])

        judged = await asyncio.gather(*(judge(s) for s in shortlist))

    def fit(levels: dict[str, float]) -> float:
        return sum(present[t] * rarity[t] * (1 + level) for t, level in levels.items())

    ranked = sorted(zip(shortlist, judged), key=lambda pair: fit(pair[1]), reverse=True)
    picks = []
    for s, levels in ranked[: q.TOP_N]:
        # Lead with the thing that drives the match.
        order = sorted(levels, key=lambda t: present[t] * rarity[t] * (1 + levels[t]), reverse=True)
        picks.append({
            "name": s["name"],
            "artist": s["artist"],
            "url": s["url"],
            "image": s["image"],
            "because": [f"{t}: {LEVELS[round(levels[t])]}" for t in order],
            "lines": matching_lines(s["lyrics"], {order[0]}),
        })

    return {
        "detected": {t: round(p, 3) for t, p in sorted(present.items(), key=lambda kv: -kv[1])},
        "songs": picks,
        "shortlisted": len(shortlist),
    }
