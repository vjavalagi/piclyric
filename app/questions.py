"""Every question Jev is asked, plus the thresholds code applies to the answers.

Keep wording and thresholds here so they can be audited and tuned in one place.
"""

from typesafe_sdk import Noul, NoulCriteria

MODEL = "jev-latest"
# Image input is behind an opt-in header at the time of writing.
IMAGE_HEADERS = {"TypeSafe-Danger-Zone-Images": "true"}

# A Noul above this reads as "yes, that thing is in the photo".
PRESENT_THRESHOLD = 0.7
# Re-ranked songs below this aren't shown at all, even if fewer than TOP_N remain.
MATCH_THRESHOLD = 0.3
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


def lyrics_match_photo() -> Noul:
    """Stage 2: one request per candidate song, with the photo and that song's lyrics in state."""
    return Noul(
        instructions="Do the lyrics in `song.lyrics` refer to something that is shown in `photo`?",
        criteria=NoulCriteria(
            true="A line of the lyrics names or describes an object, animal, place, or scene that is visible in the photo.",
            false="The lyrics only share a general mood with the photo, or mention things that are not in it.",
        ),
    )
