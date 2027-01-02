"""Fixed retrieval player. The module has no access to the grid or answer key."""
from collections import Counter
from dataclasses import dataclass
from math import log
import re
from news import STOP, tokens

LIMITS = {"sports_fan": 3, "entertainment_fan": 4, "current_affairs_fan": 6}


@dataclass(frozen=True)
class Slot:
    id: str
    clue: str
    cells: tuple[tuple[int, int], ...]


@dataclass
class Reading:
    headline: Counter
    body: dict
    pairs: set
    names: set

    def vocabulary(self):
        return self.headline.keys() | self.body.keys()


def reading_list(stories, persona):
    """Strip source metadata and the creator's summaries at the boundary."""
    result = []
    for s in stories:
        words = tokens(s["title"])
        # "Smith seals" should not have the same weight as "Steve Smith".
        raw = re.findall("[A-Za-z]+", s["title"])
        names = {w.upper() for w in raw if w[0].isupper()}
        pairs = {(a + " " + b).upper() for a, b in zip(raw, raw[1:])
                 if a[0].isupper() and b[0].isupper()}
        idx = s["index"] if persona == s["topic"] + "_fan" else {}
        pairs.update(idx.get("pairs", []))
        names.update(w for pair in pairs for w in pair.split())
        result.append(Reading(Counter(words), dict(idx.get("terms", {})), pairs, names))
    return result


class Player:
    def __init__(self, readings):
        self.readings = readings
        df = Counter(term for r in readings for term in r.vocabulary())
        self.idf = {t: 1 + log((1 + len(readings)) / (1 + n)) for t, n in df.items()}

    def guess(self, slot, letters):
        """Rank possible fills by story relevance, local context and crossings."""
        prompt = tokens(slot.clue)
        query = set(prompt) - STOP
        pattern = [letters.get(cell) for cell in slot.cells]
        fixed = len(pattern) - pattern.count(None)
        scores = {}
        for r in self.readings:
            words = r.vocabulary()
            relevance = sum(self.idf[w] * (1 if w in r.headline else .62)
                            for w in sorted(query & words))
            if relevance == 0 and fixed < 2:
                continue
            for candidate in words - STOP - set(prompt):
                if len(candidate) != len(pattern):
                    continue
                if any(k and k != ch for k, ch in zip(pattern, candidate)):
                    continue
                # A clue mentioning "Rohit" supports SHARMA if that pair was read.
                adjacent = any(candidate + " " + w in r.pairs or
                               w + " " + candidate in r.pairs for w in query)
                evidence = (relevance + 4 * adjacent + (candidate in r.names)
                            + 1.4 * (candidate in r.headline)
                            + .45 * log(1 + r.body.get(candidate, 0)) + 1.6 * fixed)
                scores[candidate] = max(evidence, scores.get(candidate, 0))
        ranked = sorted(scores, key=lambda w: (-scores[w], w))
        if not ranked or scores[ranked[0]] < 3:
            return 0, ""
        best = ranked[0]
        margin = scores[best] - scores[ranked[1]] if len(ranked) > 1 else 4
        return scores[best] + min(margin, 4), best

    def choose(self, slots, letters):
        # Re-evaluate the unsolved clues after every confirmed crossing.
        def option(slot):
            confidence, guess = self.guess(slot, letters)
            return confidence, slot.id, guess
        _, key, guess = max(map(option, slots))
        return key, guess
