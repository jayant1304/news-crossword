"""Seeded search over legal, connected layouts. Coordinates float until export."""
from collections import defaultdict
from dataclasses import dataclass
from random import Random

from clues import Entry

SIZE = 9
DIRECTIONS = {"across": (0, 1), "down": (1, 0)}


@dataclass(frozen=True)
class Placement:
    entry: Entry
    row: int
    col: int
    direction: str

    def cells(self):
        dy, dx = DIRECTIONS[self.direction]
        for j, ch in enumerate(self.entry.answer):
            yield (self.row + j*dy, self.col + j*dx), ch


def legal(p, board, bounds):
    y, x = p.row, p.col
    dy, dx = DIRECTIONS[p.direction]
    n = len(p.entry.answer)
    top, left, bottom, right = bounds
    if (max(bottom, y + dy*(n-1)) - min(top, y) >= SIZE or
            max(right, x + dx*(n-1)) - min(left, x) >= SIZE):
        return False
    if (y-dy, x-dx) in board or (y+n*dy, x+n*dx) in board:
        return False
    for (r, c), ch in p.cells():
        if (r, c) in board:
            if board[r, c] != ch or (r+dy, c+dx) in board or (r-dy, c-dx) in board:
                return False
        elif (r+dx, c+dy) in board or (r-dx, c-dy) in board:
            return False
    return True


def layouts(entries, seed, trials=360):
    """Restart on a dead end. Every new entry crosses an existing one."""
    rng = Random(seed)
    index = defaultdict(list)
    for e in entries:
        for i, ch in enumerate(e.answer):
            index[ch].append((e, i))
    for _ in range(trials):
        first = rng.choice(entries)
        placed = [Placement(first, 0, 0, "across")]
        board = dict(placed[0].cells())
        used = {first.story}
        answers = {first.answer}
        while len(placed) < 8:
            rows, cols = zip(*board)
            bounds = min(rows), min(cols), max(rows), max(cols)
            anchors = list(board)
            rng.shuffle(anchors)
            found = None
            for r, c in anchors:
                across = (r, c-1) in board or (r, c+1) in board
                down = (r-1, c) in board or (r+1, c) in board
                if across and down:
                    continue
                direction = "down" if across else "across"
                dy, dx = DIRECTIONS[direction]
                choices = index[board[r, c]].copy()
                rng.shuffle(choices)
                for e, pos in choices:
                    if e.story in used or e.answer in answers:
                        continue
                    p = Placement(e, r-pos*dy, c-pos*dx, direction)
                    if legal(p, board, bounds):
                        found = p
                        break
                if found:
                    break
            if not found:
                break
            placed.append(found)
            board.update(found.cells())
            used.add(found.entry.story)
            answers.add(found.entry.answer)
        if len(placed) == 8:
            crossings = sum(len(p.entry.answer) for p in placed) - len(board)
            yield placed, crossings


def export(placed, stories):
    board = {cell: ch for p in placed for cell, ch in p.cells()}
    rows, cols = zip(*board)
    def origin(axis):
        return min(axis) - (SIZE - (max(axis) - min(axis) + 1)) // 2
    y, x = origin(rows), origin(cols)
    grid = ["".join(board.get((r+y, c+x), "#") for c in range(SIZE)) for r in range(SIZE)]
    words, numbers = [], {}
    for p in sorted(placed, key=lambda p: (p.row, p.col, p.direction)):
        e = p.entry
        number = numbers.setdefault((p.row, p.col), len(numbers) + 1)
        source = {k: stories[e.story][k] for k in ("title", "url", "published_date")}
        words.append(dict(id=str(number) + p.direction[0].upper(), direction=p.direction,
                          row=p.row-y+1, col=p.col-x+1, answer=e.answer, clue=e.clue,
                          topic=e.topic, source=source))
    return grid, words
