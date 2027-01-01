"""Extract grounded slots from a day's editorial leads."""
from dataclasses import dataclass
import re

from news import STOP, tokens

# Sentence starters and generic labels are usually poor fills even when capitalised.
GENERIC = set("""Indian India American earlier falling the his her they players
actor customers casting reports restrictions cheaper five he user users cruise
saturday test tests world cup year home new national open championship film
former club sports minister president team company match title""".upper().split())


@dataclass(frozen=True)
class Entry:
    story: int
    answer: str
    clue: str
    topic: str
    public: bool    # does this exact token occur in the headline?
    quality: float


def render(sentence, match):
    before, after = sentence[:match.start()], sentence[match.end():]
    # An apposition reads better as a straight definition.
    definition = re.match(r" (?:is|was) (?:a|an|the) (.+)", after)
    if not before and definition:
        tail = definition[1]
        return tail[:1].upper() + tail[1:]
    if not before and after.startswith(" hosts "):
        return "Host of " + after[7:]
    if not before and after.startswith(" won "):
        return "Winner of " + after[5:]
    return before + "___" + after


def candidates(stories):
    for i, story in enumerate(stories):
        headline = set(tokens(story["title"]))
        counts = story["index"]["terms"]
        seen = set()
        for sentence in re.split(r"(?<=[.!?])\s+", story["summary"]):
            sentence = sentence.strip().rstrip(".")
            if not 5 <= len(sentence.split()) <= 22:
                continue
            for match in re.finditer(r"\b[a-zA-Z]{3,9}\b", sentence):
                raw = match[0]
                word = raw.upper()
                if word in STOP or word in GENERIC or word in seen:
                    continue
                # Proper names or a repeated headline keyword (e.g., a commodity).
                if not raw[0].isupper() and (word not in headline or counts.get(word, 0) < 3):
                    continue
                if word not in headline and word not in counts:
                    continue
                clue = render(sentence, match)
                if word in "".join(tokens(clue)):
                    continue
                seen.add(word)
                quality = (int(4 <= len(word) <= 7) + int(raw.istitle())
                           + int("___" not in clue) + min(counts.get(word, 0), 6) / 6)
                yield Entry(i, word, clue, story["topic"], word in headline, quality)
