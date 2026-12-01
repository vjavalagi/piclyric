"""Photo -> songs. Jev makes the judgments; this module decides what to do with them."""

import asyncio
import io

import PIL.Image
from typesafe_sdk import AsyncTypeSafeClient, Image

from . import questions as q
from .vocab import matching_lines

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


async def lyrics_match(client: AsyncTypeSafeClient, photo: Image, song: dict) -> float:
    """Stage 2: probability that this song's lyrics refer to something in the photo."""
    response = await client.system_one(
        model=q.MODEL,
        state={
            "photo": photo,
            "song": {"title": song["name"], "artist": song["artist"], "lyrics": song["lyrics"]},
        },
        questions={"match": q.lyrics_match_photo()},
        extra_headers=q.IMAGE_HEADERS,
    )
    return response.nouls["match"].noul


async def recommend(image_bytes: bytes, library: list[dict]) -> dict:
    songs = [s for s in library if s.get("lyrics") and s.get("things")]
    vocab = sorted({t for s in songs for t in s["things"]})
    if not vocab:
        return {"detected": {}, "songs": [], "note": "No songs with matchable lyrics. Sync your library first."}

    photo = prepare_image(image_bytes)

    async with AsyncTypeSafeClient() as client:
        probs = await detect_things(client, photo, vocab)
        present = {t: p for t, p in probs.items() if p > q.PRESENT_THRESHOLD}
        if not present:
            return {"detected": {}, "songs": [], "note": "Nothing in the photo matched anything your lyrics mention."}

        # Shortlist: songs mentioning a detected thing, strongest overlap first.
        overlap = {s["id"]: sum(present.get(t, 0) for t in s["things"]) for s in songs}
        shortlist = sorted((s for s in songs if overlap[s["id"]] > 0), key=lambda s: overlap[s["id"]], reverse=True)
        shortlist = shortlist[: q.SHORTLIST_SIZE]

        sem = asyncio.Semaphore(8)

        async def score(song: dict) -> float:
            async with sem:
                return await lyrics_match(client, photo, song)

        scores = await asyncio.gather(*(score(s) for s in shortlist))

    ranked = sorted(zip(shortlist, scores), key=lambda pair: pair[1], reverse=True)
    picks = [
        {
            "name": s["name"],
            "artist": s["artist"],
            "url": s["url"],
            "image": s["image"],
            "match": round(p, 3),
            "because": sorted(set(s["things"]) & present.keys()),
            "lines": matching_lines(s["lyrics"], set(s["things"]) & present.keys()),
        }
        for s, p in ranked
        if p >= q.MATCH_THRESHOLD
    ][: q.TOP_N]

    return {
        "detected": {t: round(p, 3) for t, p in sorted(present.items(), key=lambda kv: -kv[1])},
        "songs": picks,
        "shortlisted": len(shortlist),
    }
