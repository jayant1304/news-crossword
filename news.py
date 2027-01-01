"""Build a small reading index from each article. No puzzle or persona inputs."""
import argparse
from collections import Counter
from datetime import date
import json
from pathlib import Path
import re

STOP = set("""
a an the to of in and on for at by with without is are was were or from its has
have had into after today but it that this not how what when will over up his her
their he she they out says as his about why who which our under him them then my
you we did came most more could new two other during off among all against since
also said can than some just first last one would if only so here been being
before down may took now did yet made back between still through year gets me
i us these those there any where while about no be your get do
""".upper().split())


def tokens(text):
    return re.findall(r"[A-Za-z]+", text.upper())


def reading_index(text):
    """Lossy features for retrieval. Keep counts and adjacent name pairs, no prose."""
    counts = Counter(t for t in tokens(text) if t not in STOP and len(t) >= 3)
    names = set(re.findall(r"\b[A-Z][a-zA-Z]{2,}\b", text))
    names = {n.upper() for n in names} & counts.keys()
    # Rare proper nouns matter even if they occur just once.
    terms = {k: v for k, v in sorted(counts.items()) if v > 1 or k in names}
    pairs = set()
    for line in text.splitlines():
        words = tokens(line)
        pairs.update(a + " " + b for a, b in zip(words, words[1:])
                     if a in names and b in names)
    return dict(terms=terms, pairs=sorted(pairs))


def index_story(row):
    day = date.fromisoformat(row["published_date"])
    assert row["url"].startswith("https://")
    assert row["topic"] in ("sports", "entertainment", "current_affairs", "other")
    title = row["title"].strip()
    body = row["body"].strip()
    summary = row.get("summary") or ". ".join(body.split(". ")[:2])
    return dict(title=title, url=row["url"], published_date=day.isoformat(),
                topic=row["topic"], summary=summary, index=reading_index(body))


def load_day(path):
    rows = json.loads(Path(path).read_text(encoding="utf8"))
    if len({s["url"] for s in rows}) != len(rows) or len({s["published_date"] for s in rows}) != 1:
        raise ValueError("Use distinct articles from exactly one publication date")
    if Path(path).stem != rows[0]["published_date"]:
        raise ValueError("The issue filename must match its publication date")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Index a day of news from JSON Lines")
    parser.add_argument("articles", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    rows = [index_story(json.loads(line))
            for line in args.articles.read_text(encoding="utf8").splitlines() if line.strip()]
    args.out.write_text("[\n" + ",\n".join(json.dumps(r, ensure_ascii=False)
                        for r in rows) + "\n]\n", encoding="utf8")
