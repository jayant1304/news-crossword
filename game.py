"""Only the referee checks answers. A correct guess fills its own cells."""
from player import LIMITS, Player, Slot, reading_list


def mask(words):
    slots = {}
    for w in words:
        dr, dc = (0, 1) if w["direction"] == "across" else (1, 0)
        cells = tuple((w["row"] + i*dr, w["col"] + i*dc)
                      for i in range(len(w["answer"])))
        slots[w["id"]] = Slot(w["id"], w["clue"], cells)
    return slots


def play(words, stories, persona):
    agent = Player(reading_list(stories, persona))
    remaining = mask(words)
    key = {w["id"]: w["answer"] for w in words}
    attempts, letters = [], {}
    misses = solved = 0
    limit = LIMITS[persona]
    while remaining and misses < limit:
        label, guess = agent.choose(list(remaining.values()), letters.copy())
        slot = remaining.pop(label)
        attempts.append({"word": label, "guess": guess})
        if guess == key[label]:
            letters.update(zip(slot.cells, guess))
            solved += 1
            misses = 0
        else:
            misses += 1
    return dict(persona=persona, attempts=attempts, gave_up=misses >= limit, words_solved=solved)
