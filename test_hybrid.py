"""Contract tests use recorded editorial inputs and simulated network responses."""
import io
import json
import os
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.error import HTTPError

from clues import validate, fills
from creator import Policy
from gemini import generate, online, request_body
from news import load_day
from run import ROOT, issue, run
from news import tokens, STOP


def fixtures(day):
    # Artificial transport fixture only. No saved or generated model text is needed.
    items = []
    stories = load_day(ROOT / "data" / (day + ".json"))
    for i, story in enumerate(stories):
        terms = tokens(story["summary"])
        for word in fills(story):
            anchors = [t for t in terms if t not in STOP and word not in t][:4]
            clue = "Test words from " + " ".join(anchors)
            try:
                validate(stories, i, word, clue)
            except ValueError:
                continue
            items.append(dict(story=i, answer=word, clue=clue))
    return items


class HybridTests(unittest.TestCase):
    def setUp(self):
        self.path = ROOT / "data" / "2026-12-21.json"
        self.stories = load_day(self.path)
        self.bank = TemporaryDirectory()
        self.addCleanup(self.bank.cleanup)
        self.out = Path(self.bank.name)

    def test_reject_bad_clues(self):
        for index, word, text in [
            (-1, "PUNE", "City hosting the Grand Tour"),
            (0, "GHOST", "City hosting the Grand Tour"),
            (0, "PUNE", "Which Pune city hosts the Grand Tour"),
            (0, "PUNE", "The city of Pu-ne hosts the Tour"),
            (0, "PUNE", "The ___ cycling bid beat Groningen"),
            (0, "PUNE", "Brand with distinctive perfume bottles"),
        ]:
            with self.subTest(text=text), self.assertRaises(ValueError):
                validate(self.stories, index, word, text)

    def test_minimal_prompt(self):
        prompt = request_body(issue(self.path), "example")["input"]
        self.assertIn(self.stories[0]["title"], prompt)
        for key in ('"plays"', '"index"', '"url"', '"clues"', '"persona"', '"words_solved"'):
            self.assertNotIn(key, prompt)

    def test_cache_binds_model_and_input(self):
        items = fixtures(self.path.stem)
        with patch("gemini.generate", return_value=items + [items[0], {}]) as api:
            for model in ("a", "a", "b"):
                online(self.stories, self.out, model)
            self.stories[0]["title"] += " today"
            online(self.stories, self.out, "b")
            self.assertEqual(api.call_count, 3)
            self.assertEqual(len(list(self.out.glob("*.json"))), 3)
            self.assertEqual(sum(len(s["clues"]) for s in self.stories), len(items))

    def test_invalid_batch_does_not_poison_cache(self):
        with patch("gemini.generate", return_value=[{}]), self.assertRaises(ValueError):
            online(self.stories, self.out)
        self.assertFalse(list(self.out.iterdir()))

    @patch.dict(os.environ, {"GEMINI_API_KEY": "test-placeholder"})
    @patch("gemini.time.sleep")
    @patch("gemini.urlopen")
    def test_retries_rate_limit_and_parses_structured_steps(self, call, sleep):
        items = fixtures(self.path.stem)
        part = {"type": "text", "text": json.dumps({"clues": items})}
        response = {"steps": [{"type": "model_output", "content": [part]}]}
        call.side_effect = [HTTPError("test", 429, "limit", {}, None),
                            io.BytesIO(json.dumps(response).encode())]
        self.assertEqual(generate(b"{}"), items)
        self.assertEqual(call.call_count, 2)
        self.assertNotIn("test-placeholder", call.call_args.args[0].full_url)

    def test_replay_makes_no_network_requests(self):
        with patch("gemini.urlopen", side_effect=AssertionError), redirect_stdout(io.StringIO()):
            run(ROOT / "data", self.out, 42, None)
        self.assertTrue((self.out / "play.html").exists())

    def test_online_path_including_eight_dates_and_cache(self):
        batches = [fixtures(path.stem) for path in sorted((ROOT / "data").glob("*.json"))]
        with patch("gemini.generate", side_effect=batches) as api, redirect_stdout(io.StringIO()):
            for _ in range(2):
                run(ROOT / "data", self.out, 42, None, model="simulated")
            self.assertEqual(api.call_count, 8)
        with redirect_stdout(io.StringIO()):
            run(ROOT / "data", self.out / "replay", 42, None, bank=self.out / "bank")
        from zipfile import ZipFile
        with ZipFile(self.out / "for-review.zip") as z:
            self.assertEqual(len(z.namelist()), 24)
            self.assertFalse(any(".env" in name for name in z.namelist()))
        for n in range(1, 4):
            file = f"final-{n}.json"
            self.assertEqual((self.out / file).read_bytes(), (self.out / "replay" / file).read_bytes())

    def test_live_run_protects_reference(self):
        with self.assertRaises(ValueError):
            run(ROOT / "data", ROOT / "results", 42, None, model="simulated")

    def test_feedback_changes_selection_with_fixed_candidates(self):
        # A synthetic negative control. Same stories, same layouts, opposite histories.
        data = issue(self.path)
        counts = []
        for good in ("headline", "specialist"):
            policy = Policy()
            for p in policy.describe():
                for feature in ("headline", "specialist", "outside"):
                    policy.attempts[p, feature] = 20
                    policy.hits[p, feature] = 20 if feature == good else 0
            _, audit = policy.create(data, "control", 42)
            counts.append(audit["headlines"])
        self.assertGreater(counts[0], counts[1])


if __name__ == "__main__":
    unittest.main()
