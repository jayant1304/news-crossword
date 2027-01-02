"""Train on five issues. Freeze the policy before opening the last three."""
import argparse
import json
from pathlib import Path
from datetime import date, timedelta

from clues import attach
from creator import Policy
from gemini import online, DEFAULT_MODEL
from report import improvement_log, viewer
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


def issue(path, bank=None, model=None):
    stories = load_day(path)
    if model:
        return online(stories, bank, model)
    if bank is None:
        return stories
    rows = (bank / (path.stem + ".txt")).read_text(encoding="utf8").splitlines()
    return attach(stories, rows)


def save_bank(stories, out):
    lines = [f"{i}|{word}|{clue}" for i, s in enumerate(stories) for word, clue in s["clues"].items()]
    folder = out / "bank"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / (stories[0]["published_date"] + ".txt")).write_text("\n".join(lines) + "\n", encoding="utf8")


def bundle(out, files, model):
    # Explicit allow-list. Never include environment files, HTTP headers or raw articles.
    from zipfile import ZipFile, ZIP_DEFLATED
    names = ["comparison.json", "improvement_log.md", "improvement_log.json", "play.html"]
    names += [f"bank/{p.stem}.txt" for p in files]
    names += [f"training/round-{n}.json" for n in range(1, 6)]
    names += [f"{folder}final-{n}.json" for folder in ("", "baseline/") for n in range(1, 4)]
    path = out / "for-review.zip"
    with ZipFile(path, "w", ZIP_DEFLATED) as z:
        for name in names:
            z.write(out / name, name)
        z.writestr("origin.txt", model or "Local replay")
    print("Review archive:", path)


def train(files, out, seed, bank, model):
    policy = Policy()
    history = []
    for i, path in enumerate(files, 1):
        stories = issue(path, bank, model)
        if bank:
            save_bank(stories, out)
        label = f"round-{i}"
        puzzle, record = evaluate(policy, stories, label, seed)
        record["round"] = i
        record["before"] = policy.describe()
        policy.learn(puzzle)
        record["after"] = policy.describe()
        record["cumulative_hits_attempts"] = policy.evidence()
        record["gave_up"] = [p["persona"] for p in puzzle["plays"] if p["gave_up"]]
        history.append(record)
        save(out / "training" / (label + ".json"), puzzle)
        print(label, record["date"], record["scores"], record["headlines"], "headline fills")
    save(out / "improvement_log.json", history)
    (out / "improvement_log.md").write_text(improvement_log(history), encoding="utf8")
    return policy


def run(data, out, seed, submit, model=None, bank=None):
    if (model or bank) and out.resolve() == (ROOT / "results").resolve():
        raise ValueError("Use --out live to preserve the reference run.")
    if model:
        bank = out / "clues"
    files = sorted(data.glob("????-??-??.json"))
    if len(files) != 8:
        raise ValueError("Supply exactly eight dated issues")
    if submit and (submit - timedelta(days=1)).isoformat() != files[-1].stem:
        raise ValueError("Last issue must be the day before submission")
    for path in files:
        date.fromisoformat(path.stem)
    policy = train(files[:5], out, seed, bank, model)
    frozen = policy.describe()
    comparison = []
    for i, path in enumerate(files[5:], 1):
        stories = issue(path, bank, model)
        if bank:
            save_bank(stories, out)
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
    origin = model or ("Local clue bank" if bank else "Extractive control")
    destination = ROOT if out.resolve() == (ROOT / "results").resolve() else out
    viewer(ROOT / "play.html", out, seed, origin, destination)
    if model or bank:
        bundle(out, files, model)
    for metric in ("in_band", "distance"):
        print(metric, "initial -> learned", *(sum(row[key][metric] for row in comparison)
                                              for key in ("initial", "learned")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "data")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--submit", type=date.fromisoformat)
    parser.add_argument("--gemini", action="store_true", help="Draft new clues using GEMINI_API_KEY")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--bank", type=Path, help="Replay a folder of saved API clue files")
    args = parser.parse_args()
    if args.gemini and args.bank:
        parser.error("Choose either --gemini or --bank")
    if not args.out:
        args.out = ROOT / ("live" if args.gemini or args.bank else "results")
    try:
        run(args.data, args.out, args.seed, args.submit, args.model if args.gemini else None, args.bank)
    except (ValueError, RuntimeError, OSError, KeyError) as error:
        parser.error(str(error))
