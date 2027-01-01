# The Daily Eight

A 9×9 news crossword that learns how much of a story to expect readers to know. There are eight connected answers, three readers and one rule of thumb for a good puzzle. Each reader should get five or six right.

## Try it

Open **play.html** in a browser to play the three saved puzzles offline. You can also load a fresh puzzle JSON. The browser is for human play only. The simulated players run entirely in Python.

To reproduce the experiment, run the following from this directory with Python 3.12. No packages, API keys or network connection are needed.

```sh
python run.py --submit 2027-01-01
```

This runs five updates and three frozen evaluations, including a matched baseline. The optional date checks the last issue against the day before submission. Use `python run.py` to replay without checking a submission date.

```sh
python -m unittest -v
python robustness.py
```

The second command is optional. It runs 20 more experiments on the same eight dates and writes `results/robustness.json`. The primary run uses seed 42. Use `python run.py --seed 17 --out scratch` to explore a different seed without overwriting the reference results.

With the original format checker in the project directory, run

```sh
python check_puzzle.py results/final-1.json results/final-2.json results/final-3.json
```

The checker is supplied separately. All three reference files passed it.

## What happened

Read the [five-round log](results/improvement_log.md) for each update, or inspect the [raw measurements](results/improvement_log.json). Each score triple is sports, entertainment, current affairs.

| Unseen issue | Initial creator | Learned creator | Readers in range after learning |
|---|---|---|---|
| [28 Dec](results/final-1.json) | 8 / 8 / 8 | 6 / 7 / 6 | 2 of 3 |
| [29 Dec](results/final-2.json) | 5 / 4 / 5 | 6 / 6 / 6 | 3 of 3 |
| [31 Dec](results/final-3.json) | 8 / 7 / 6 | 6 / 5 / 5 | 3 of 3 |

The initial creator had 3 of 9 scores in range. After training it had 8 of 9. Summed distance to the nearest acceptable score fell from 10 to 1. In each comparison both versions saw the same stories and the same randomly generated layouts. The initial creator uses identical editorial preferences with every success rate set to 0.5. See [comparison.json](results/comparison.json) and [baseline puzzles](results/baseline).

One miss was especially revealing. On 28 December the entertainment fan got 7-Across, a flight clue, from the pattern D___I. DELHI was in its vocabulary because of the Palash Sen story. A model based on which section a word came from misses these overlaps.

With seeds 0 through 19, the learned creator put 162 of 180 scores in range, compared with 70 of 180 initially. It did better on 19 seeds and tied on one. These repeats vary the layouts on the same articles. Three days is still a very small test set.

## Follow one round

1. **Read the issue.** Each day has 12 stories, four per section. `clues.py` extracts names and repeated headline terms from short factual summaries. It checks that every answer appears in the source headline or article index and removes any clue that spells out its own answer.
2. **Make candidate grids.** `grid.py` starts from a word and adds matching letters perpendicular to existing words. It rejects side contact, extensions, duplicate answers, reuse of a story and boards larger than 9×9. It tries 360 seeded starts. `creator.py` also discards boards where another clue gives away an answer.
3. **Choose once.** For each reader, add up the predicted chance of solving each entry. Minimise the sum of squared deviations from 5.5 plus the largest squared deviation. Small tie-breakers reward topic balance, clear entries and crossings. The creator commits to one puzzle before seeing guesses.
4. **Play.** `game.py` passes only slot IDs, clues, coordinates and correctly guessed letters to `player.py`. Every reader gets all headlines and a search index of the articles in their section. The player ranks possible words by rare clue terms shared with a story, neighbouring words, frequency, length and crossing letters. It tries the most confident remaining clue once. Only the referee knows which guesses are correct. It stops a reader after 3, 4 or 6 consecutive misses respectively. Each new game starts empty.
5. **Update.** `Policy.learn` counts hits and attempts by reader and evidence type (headline, specialist detail, outside detail). For each type, the pooled rate is `(hits + 1) / (attempts + 2)`. A reader’s rate is `(reader_hits + 3 × pooled_rate) / (reader_attempts + 3)`. Pooling stabilises rare categories. Blank guesses are misses. Unreached clues contribute nothing. The next board uses the updated nine rates. No layout quota or target score enters the player.

The model never calls the player during search. The player has no persistent state. Training reads the first five issues only. The final evaluation never calls `learn`. The tests replay each submitted board from the fifth-round state and verify that the traces reproduce with the players in reverse order.

## News and limitations

The data comes from the dated archives of *The Indian Express*, December 2026. Each row keeps the archive publication date, article headline and URL. Some pages show a later update time. The source dates are the dates in the [daily archive](https://indianexpress.com/archive/2026/12/31/). The other archive pages use the same URL pattern.

I used AI to help select stories, write short leads and develop the code. The input is a curated news feed. Story selection and editorial rewriting happen before the experiment. The generator chooses the fills, builds the clues and fits the grid at runtime. The leads contain no marked answer slots, target difficulty or expected player outcomes.

The bundled reading indexes store term counts and adjacent name pairs extracted from the full article text. They omit raw article prose. The player never sees the editorial summary, source link, selected story ID or answer grid. It can remember spelling perfectly but struggles with synonyms, can guess an unrelated word of the right length, and never returns to a missed clue.

To supply another issue, prepare one JSON object per line with `published_date`, `title`, `topic`, `url`, `body` (the full article), and optionally `summary`. The first two sentences of the body are the fallback lead. Run `python news.py stories.jsonl my_data/YYYY-MM-DD.json` in an existing output folder. Use dates as filenames and the topics `sports`, `entertainment` and `current_affairs`. Provide eight distinct dated files to `python run.py --data my_data --out scratch`. Short, varied names help. A sparse issue with no legal grid raises an error instead of inventing fills.

Jayant Jagtap
