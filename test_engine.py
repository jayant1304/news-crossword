import io
import json
from contextlib import redirect_stdout
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from clues import candidates
from creator import Policy
from game import mask, play
from news import index_story, tokens
from player import LIMITS, Player, reading_list
from run import ROOT, run, issue


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


class EngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = TemporaryDirectory()
        cls.out = Path(cls.folder.name)
        with redirect_stdout(io.StringIO()):
            run(ROOT / "data", cls.out, 42, date(2027, 1, 2))
        cls.puzzles = [read(p) for p in sorted(cls.out.rglob("*.json"))
                       if p.stem.startswith(("round-", "final-"))]

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_published_run_replays(self):
        for path in self.out.rglob("*"):
            if path.is_file():
                original = ROOT / "results" / path.relative_to(self.out)
                if path.name == "play.html":
                    original = ROOT / "play.html"
                self.assertEqual(path.read_text(encoding="utf8"), original.read_text(encoding="utf8"))

    def test_sources_and_geometry(self):
        self.assertEqual(len(self.puzzles), 11)
        for puzzle in self.puzzles:
            grid = puzzle["grid"]
            self.assertEqual(len(grid), 9)
            for row in grid:
                self.assertRegex(row, r"^[A-Z#]{9}$")
            stories = issue(ROOT / "data" / (puzzle["news_date"] + ".json"))
            possible = {(stories[e.story]["url"], e.answer, e.clue) for e in candidates(stories)}
            words = puzzle["words"]
            self.assertEqual(len({w["source"]["url"] for w in words}), 8)
            self.assertEqual(len({w["answer"] for w in words}), 8)
            starts = sorted({(w["row"], w["col"]) for w in words})
            slots = mask(words)
            self.assertEqual(len(slots), 8)
            occupied = set()
            for w in words:
                num = starts.index((w["row"], w["col"])) + 1
                self.assertEqual(w["id"], str(num)+w["direction"][0].upper())
                self.assertIn((w["source"]["url"], w["answer"], w["clue"]), possible)
                self.assertEqual(puzzle["news_date"], w["source"]["published_date"])
                self.assertNotIn(w["answer"], "".join(tokens(w["clue"])))
                cells = slots[w["id"]].cells
                occupied.update(cells)
                self.assertEqual(w["answer"], "".join(grid[y-1][x-1] for y, x in cells))
            self.assertEqual(len(occupied), 81 - sum(r.count("#") for r in grid))
            reached = {next(iter(occupied))}
            while True:
                expanded = reached | {p for p in occupied if any(
                    abs(p[0]-q[0])+abs(p[1]-q[1]) == 1 for q in reached)}
                if reached == expanded:
                    break
                reached = expanded
            self.assertEqual(reached, occupied)

    def test_cannot_read_other_sections_or_key(self):
        item = index_story(dict(title="Lions reach final", body="Nadia wins in Rome.",
                                topic="sports", url="https://example.org/report",
                                published_date="2026-12-21", summary="Private summary"))
        sports = reading_list([item], "sports_fan")[0]
        arts = reading_list([item], "entertainment_fan")[0]
        self.assertIn("NADIA", sports.vocabulary())
        self.assertNotIn("NADIA", arts.vocabulary())
        self.assertIn("LIONS", arts.vocabulary())
        self.assertNotIn("PRIVATE", sports.vocabulary())
        self.assertFalse(arts.body)
        for slot in mask(self.puzzles[0]["words"]).values():
            self.assertEqual(set(vars(slot)), {"id", "cells", "clue"})

    def test_each_limit_even_when_blanks(self):
        words = self.puzzles[0]["words"]
        with patch.object(Player, "choose", lambda self, slots, letters: (slots[0].id, "")):
            for name, limit in LIMITS.items():
                record = play(words, [], name)
                self.assertEqual(len(record["attempts"]), limit)
                self.assertTrue(record["gave_up"])
                self.assertEqual(record["words_solved"], 0)

    def test_correct_guess_resets_streak(self):
        words = self.puzzles[0]["words"]
        guesses = iter(["", "", words[2]["answer"], "", "", ""])
        with patch.object(Player, "choose", lambda self, slots, letters: (slots[0].id, next(guesses))):
            record = play(words, [], "sports_fan")
        self.assertTrue(record["gave_up"])
        self.assertEqual(len(record["attempts"]), 6)
        self.assertEqual(record["words_solved"], 1)

    def test_only_observed_attempts_update_rates(self):
        model = Policy()
        for record in read(self.out / "improvement_log.json"):
            puzzle = read(self.out / "training" / f"round-{record['round']}.json")
            self.assertEqual(record["before"], model.describe())
            previous = sum(model.attempts.values())
            model.learn(puzzle)
            self.assertEqual(sum(model.attempts.values()) - previous,
                             sum(len(p["attempts"]) for p in puzzle["plays"]))
            self.assertEqual(record["after"], model.describe())
        for i in range(1, 4):
            puzzle = read(self.out / f"final-{i}.json")
            data = issue(ROOT / "data" / (puzzle["news_date"]+".json"))
            again, _ = model.create(data, puzzle["puzzle_id"], 42)
            self.assertEqual(puzzle["words"], again["words"])

    def test_plays_reproduce_without_memory(self):
        for p in self.puzzles:
            data = issue(ROOT / "data" / (p["news_date"]+".json"))
            for trace in reversed(p["plays"]):
                self.assertEqual(play(p["words"], data, trace["persona"]), trace)

    def test_submission_date_guard(self):
        with self.assertRaises(ValueError):
            run(ROOT / "data", self.out, 42, date(2027, 1, 3))


if __name__ == "__main__":
    unittest.main()
