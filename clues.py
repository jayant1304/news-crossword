"""Extract possible fills first. Only a verified word and story can enter the grid."""
from dataclasses import dataclass
import re

from news import STOP, tokens

GENERIC = set("""Indian India American earlier falling the his her they players actor
customers casting reports restrictions cheaper five he user users cruise saturday
test tests world cup year home new national open championship film former club
sports minister president team company match title""".upper().split())


@dataclass(frozen=True)
class Entry:
    story: int
    answer: str
    clue: str
    topic: str
    public: bool
    quality: float


def fills(story):
    headline = set(tokens(story["title"]))
    counts = story["index"]["terms"]
    out = {}
    for raw in re.findall(r"\b[a-zA-Z]{3,9}\b", story["summary"]):
        word = raw.upper()
        if word in STOP or word in GENERIC or word in out:
            continue
        if not raw[0].isupper() and (word not in headline or counts.get(word, 0) < 3):
            continue
        if word in headline or word in counts:
            out[word] = word in headline
    return out


def validate(stories, index, answer, clue):
    if type(index) is not int or not 0 <= index < len(stories):
        raise ValueError("Unknown story")
    story = stories[index]
    options = fills(story)
    if not isinstance(answer, str) or answer not in options:
        raise ValueError("Answer unavailable in this story")
    if not isinstance(clue, str) or not 4 <= len(clue.split()) <= 16 or len(clue) > 115:
        raise ValueError("Invalid clue length")
    if any(ch in clue for ch in "_|<>\r\n") or "://" in clue:
        raise ValueError("Use a direct clue")
    terms = tokens(clue)
    if answer in "".join(terms):
        raise ValueError("Clue discloses its answer")
    source = set(tokens(story["title"] + " " + story["summary"]))
    if not (set(terms) - STOP) & source:
        raise ValueError("No supporting term in the news")
    # Prefer readable lengths and concrete clues. Difficulty comes from feedback.
    quality = int(4 <= len(answer) <= 7) + int(5 <= len(terms) <= 11)
    quality += min(len((set(terms) - STOP) & source), 4) / 4
    return Entry(index, answer, clue.strip(), story["topic"], options[answer], quality)


def candidates(stories):
    if not any("clues" in story for story in stories):
        yield from extractive(stories)
        return
    for i, story in enumerate(stories):
        for word, text in story.get("clues", {}).items():
            yield validate(stories, i, word, text)


def attach(stories, rows):
    """Load the candidate bank on the creator side, before any player sees a puzzle."""
    banks = [{} for _ in stories]
    for row in rows:
        index, word, clue = row.strip().split("|", 2)
        entry = validate(stories, int(index), word, clue)
        if word in banks[entry.story]:
            raise ValueError(f"Duplicate candidate {word}")
        banks[entry.story][word] = entry.clue
    if sum(map(bool, banks)) < 8:
        raise ValueError("Need accepted clues for at least eight distinct stories")
    for story, bank in zip(stories, banks):
        story["clues"] = bank
    return stories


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


def extractive(stories):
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
