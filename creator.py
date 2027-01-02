"""Learn a solve-rate model from attempts, then rank layouts without playing them."""
from collections import Counter
from dataclasses import dataclass, field

from clues import candidates
from grid import layouts, export
from news import tokens
from player import LIMITS


def bucket(public, topic, who):
    if public:
        return "headline"
    return "specialist" if topic + "_fan" == who else "outside"


@dataclass
class Policy:
    hits: Counter = field(default_factory=Counter)
    attempts: Counter = field(default_factory=Counter)

    def rates(self):
        # Pool sparse categories across players, then shrink each persona toward
        # that mean with the weight of three observations.
        result = {}
        for kind in ("headline", "specialist", "outside"):
            total = sum(self.attempts[p, kind] for p in LIMITS)
            mean = (1 + sum(self.hits[p, kind] for p in LIMITS)) / (2 + total)
            for p in LIMITS:
                result[p, kind] = (self.hits[p, kind] + 3*mean) / (self.attempts[p, kind]+3)
        return result

    def describe(self):
        return {p: {kind: round(r, 4) for (who, kind), r in self.rates().items() if who == p}
                for p in LIMITS}

    def learn(self, puzzle):
        words = {w["id"]: w for w in puzzle["words"]}
        for play in puzzle["plays"]:
            who = play["persona"]
            for a in play["attempts"]:
                w = words[a["word"]]
                visible = w["answer"] in tokens(w["source"]["title"])
                kind = bucket(visible, w["topic"], who)
                self.attempts[who, kind] += 1
                self.hits[who, kind] += int(a["guess"] == w["answer"])

    def evidence(self):
        return {p: {k: [self.hits[p, k], self.attempts[p, k]]
                    for k in ("headline", "specialist", "outside")} for p in LIMITS}

    def create(self, stories, puzzle_id, seed):
        pool = list(candidates(stories))
        if len({e.story for e in pool}) < 8:
            raise ValueError("Need at least eight different stories with usable entries")
        rates = self.rates()
        best, count = None, 0
        for layout, crosses in layouts(pool, seed):
            entries = [p.entry for p in layout]
            # Do not let another clue print a fill verbatim.
            answers = {e.answer for e in entries}
            if any(answers.intersection(tokens(e.clue)) for e in entries):
                continue
            count += 1
            topics = Counter(e.topic for e in entries)
            expected = {p: sum(rates[p, bucket(e.public, e.topic, p)] for e in entries)
                        for p in LIMITS}
            errors = [abs(v - 5.5) for v in expected.values()]
            # Avoid sacrificing one reader for a good average. Editorial terms
            # break near-ties in favour of legible, varied, well-crossed boards.
            imbalance = sum(abs(topics[p[:-4]] - 8/3) for p in LIMITS)
            score = (-sum(e**2 for e in errors) - max(errors)**2
                     - .18*imbalance + .12*(crosses - 7) + .05*sum(e.quality for e in entries))
            if best is None or score > best[0]:
                best = score, layout, expected, crosses
        if not best:
            raise ValueError("No connected layout found. Add more short news items.")
        _, layout, expected, crosses = best
        grid, words = export(layout, stories)
        details = dict(candidates=len(pool), layouts=count, crossings=crosses,
                       details_by_topic=dict(Counter(p.entry.topic for p in layout
                                                     if not p.entry.public)),
                       headlines=sum(p.entry.public for p in layout),
                       forecast={k: round(v, 2) for k, v in expected.items()})
        puzzle = dict(puzzle_id=puzzle_id, news_date=stories[0]["published_date"],
                      grid=grid, words=words)
        return puzzle, details
