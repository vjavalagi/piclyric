"""Every question Jev is asked, plus the thresholds code applies to the answers.

Keep wording and thresholds here so they can be audited and tuned in one place.
"""

from typesafe_sdk import Noul, NoulCriteria, Score

MODEL = "jev-latest"
# Image input is behind an opt-in header at the time of writing.
IMAGE_HEADERS = {"TypeSafe-Danger-Zone-Images": "true"}

# A Noul above this reads as "yes, that thing is in the photo".
PRESENT_THRESHOLD = 0.7
TOP_N = 3
# Upper bound on songs sent to the re-rank stage.
SHORTLIST_SIZE = 30


def thing_in_photo(thing: str) -> Noul:
    """Stage 1: one Noul per vocabulary word, all in a single request over the photo."""
    return Noul(
        instructions=f"Is there a {thing} in `photo`?",
        criteria=NoulCriteria(
            true=f"A {thing} is visible in the photo, as a real object, a picture of one, or clothing printed with one.",
            false=f"No {thing} appears anywhere in the photo.",
        ),
    )


def prominence_in_song(thing: str) -> Score:
    """Stage 2: how central a thing from the photo is to a song. One request per song, one question per thing."""
    return Score(
        instructions=f"How prominent is a {thing} in the song `song`?",
        criteria=[
            f"A {thing} comes up in a single passing line.",
            f"A {thing} comes up in a few separate lines.",
            f"A {thing} is a recurring image, such as in the hook or chorus.",
            f"The song is centered on a {thing}, or its title names one.",
        ],
    )
