"""Train on five issues. Freeze the policy before opening the last three."""
import argparse
import json
from pathlib import Path
from datetime import date, timedelta

from creator import Policy
from report import improvement_log
from game import play
from news import load_day
from player import LIMITS

ROOT = Path(__file__).resolve().parent


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf8")


def evaluate(model, stories, label, seed):
    puzzle, details = model.create(stories, label, seed)
    puzzle["plays"] = [play(puzzle["words"], stories, p) for p in LIMITS]
    scores = [p["words_solved"] for p in puzzle["plays"]]
    details.update(date=puzzle["news_date"], scores=scores,
                   in_band=sum(5 <= n <= 6 for n in scores),
                   distance=sum(max(5-n, n-6, 0) for n in scores))
    return puzzle, details


def train(files, out, seed):
    policy = Policy()
    history = []
    for i, path in enumerate(files, 1):
        stories = load_day(path)
        label = f"round-{i}"
        puzzle, record = evaluate(policy, stories, label, seed)
        record["round"] = i
        record["before"] = policy.describe()
        policy.learn(puzzle)
        record["after"] = policy.describe()
        record["gave_up"] = [p["persona"] for p in puzzle["plays"] if p["gave_up"]]
        history.append(record)
        save(out / "training" / (label + ".json"), puzzle)
        print(label, record["date"], record["scores"], record["headlines"], "headline fills")
    save(out / "improvement_log.json", history)
    (out / "improvement_log.md").write_text(improvement_log(history), encoding="utf8")
    return policy


def run(data, out, seed, submit):
    files = sorted(data.glob("????-??-??.json"))
    if len(files) != 8:
        raise ValueError("Supply exactly eight dated issues")
    if submit and (submit - timedelta(days=1)).isoformat() != files[-1].stem:
        raise ValueError("Last issue must be the day before submission")
    for path in files:
        date.fromisoformat(path.stem)
    policy = train(files[:5], out, seed)
    frozen = policy.describe()
    comparison = []
    for i, path in enumerate(files[5:], 1):
        stories = load_day(path)
        label = f"final-{i}"
        puzzle, learned = evaluate(policy, stories, label, seed)
        save(out / (label + ".json"), puzzle)
        # The baseline sees the identical candidate layouts, without feedback.
        base, initial = evaluate(Policy(), stories, label, seed)
        save(out / "baseline" / (label + ".json"), base)
        comparison.append(dict(initial=initial, learned=learned))
        print(label, learned["date"], learned["scores"], "initial", initial["scores"])
    assert frozen == policy.describe()
    save(out / "comparison.json", comparison)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "data")
    parser.add_argument("--out", type=Path, default=ROOT / "results")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--submit", type=date.fromisoformat)
    args = parser.parse_args()
    run(args.data, args.out, args.seed, args.submit)
