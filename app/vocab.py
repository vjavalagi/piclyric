"""Concrete, photographable things and the words lyrics use for them.

Only things your library's lyrics actually mention get asked about, so this list can grow freely.
"""

import re

# Canonical name (what Jev is asked about) -> words that count as a mention in lyrics.
VOCAB: dict[str, list[str]] = {
    "snake": ["snake", "snakes", "serpent", "viper", "cobra", "python"],
    "dog": ["dog", "dogs", "puppy", "pup"],
    "cat": ["cat", "cats", "kitten"],
    "horse": ["horse", "horses", "pony", "stallion"],
    "bird": ["bird", "birds", "dove", "doves", "eagle", "crow", "raven"],
    "fish": ["fish", "shark", "sharks"],
    "lion": ["lion", "lions"],
    "tiger": ["tiger", "tigers"],
    "butterfly": ["butterfly", "butterflies"],
    "spider": ["spider", "spiders"],
    "car": ["car", "cars", "whip", "benz", "lambo", "ferrari", "porsche", "bentley", "coupe"],
    "motorcycle": ["motorcycle", "bike", "harley"],
    "airplane": ["plane", "planes", "jet", "airplane"],
    "boat": ["boat", "yacht", "ship"],
    "train": ["train", "trains", "subway"],
    "money": ["money", "cash", "dollars", "bands", "racks", "hundreds"],
    "diamond": ["diamond", "diamonds", "ice", "rocks"],
    "chain or necklace": ["chain", "chains", "necklace", "pendant"],
    "watch": ["watch", "rolex", "patek", "ap"],
    "ring": ["ring", "rings"],
    "gun": ["gun", "guns", "pistol", "glock", "rifle"],
    "knife": ["knife", "blade", "sword"],
    "phone": ["phone", "iphone", "cellphone"],
    "guitar": ["guitar"],
    "piano": ["piano"],
    "microphone": ["mic", "microphone"],
    "headphones": ["headphones"],
    "camera": ["camera"],
    "book": ["book", "books"],
    "flower": ["flower", "flowers", "rose", "roses", "daisy", "lily"],
    "tree": ["tree", "trees", "palm", "palms", "forest"],
    "ocean or sea": ["ocean", "sea", "waves", "tide"],
    "beach": ["beach", "sand", "shore"],
    "river or lake": ["river", "lake", "stream"],
    "mountain": ["mountain", "mountains", "hill", "hills"],
    "snow": ["snow", "snowflake", "blizzard"],
    "rain": ["rain", "raining", "storm"],
    "sun": ["sun", "sunshine", "sunrise", "sunset"],
    "moon": ["moon", "moonlight"],
    "stars in the sky": ["stars", "starry"],
    "fire": ["fire", "flames", "burning", "blaze"],
    "city skyline": ["city", "skyline", "skyscraper", "downtown"],
    "bridge": ["bridge"],
    "house": ["house", "mansion", "crib", "home"],
    "church": ["church", "chapel"],
    "road or highway": ["road", "highway", "freeway", "street"],
    "bed": ["bed", "sheets"],
    "pool": ["pool", "swimming"],
    "mirror": ["mirror"],
    "clock": ["clock"],
    "window": ["window", "windows"],
    "door": ["door", "doors"],
    "wine or champagne": ["wine", "champagne", "bubbly", "moet", "rosé"],
    "beer": ["beer", "beers"],
    "coffee": ["coffee", "espresso"],
    "cigarette or smoke": ["cigarette", "smoke", "smoking"],
    "cake": ["cake", "birthday"],
    "pizza": ["pizza"],
    "fruit": ["cherry", "cherries", "peach", "peaches", "apple", "apples", "strawberry", "strawberries", "lemon", "watermelon"],
    "candy": ["candy", "sugar", "lollipop"],
    "sneakers": ["sneakers", "kicks", "jordans", "shoes"],
    "sunglasses": ["sunglasses", "shades"],
    "hat": ["hat", "cap", "fitted"],
    "dress": ["dress", "gown"],
    "jacket": ["jacket", "coat", "leather"],
    "crown": ["crown", "throne"],
    "heart shape": ["heart", "hearts"],
    "cross": ["cross", "crucifix"],
    "skull": ["skull", "skeleton", "bones"],
    "angel": ["angel", "angels", "wings"],
    "devil or demon": ["devil", "demon", "demons"],
    "balloon": ["balloon", "balloons"],
    "party or crowd": ["party", "club", "crowd"],
    "basketball": ["basketball", "hoop", "hoops"],
    "football": ["football"],
    "soccer ball": ["soccer"],
    "baby": ["baby"],
    "couple kissing": ["kiss", "kissing"],
}

_PATTERNS = {
    thing: re.compile(r"\b(" + "|".join(re.escape(w) for w in words) + r")\b", re.IGNORECASE)
    for thing, words in VOCAB.items()
}


def things_mentioned(lyrics: str) -> set[str]:
    """Canonical things whose words appear in the lyrics."""
    return {thing for thing, pattern in _PATTERNS.items() if pattern.search(lyrics)}


def mention_count(lyrics: str, thing: str) -> int:
    return len(_PATTERNS[thing].findall(lyrics))


def matching_lines(lyrics: str, things: set[str], limit: int = 2) -> list[str]:
    """A few lyric lines that mention any of the given things, for display."""
    lines = []
    for line in lyrics.splitlines():
        # Choruses repeat; show distinct lines.
        if line.strip() not in lines and any(_PATTERNS[t].search(line) for t in things):
            lines.append(line.strip())
            if len(lines) >= limit:
                break
    return lines
