# The Daily Eight

A news crossword with one setter, eight intersecting words and three very different readers. Each should get five or six right. An average of 5.5 can hide a game that was miserable for two of them, so I score each reader separately.

## Run it

Python 3.12, standard library only. From this folder:

```sh
python run.py --out demo --submit 2027-01-02
python -m unittest -v
```

Open **demo/play.html** locally. Play a puzzle first, then expand **Inside the setter**. Compare initial and trained scores, switch readers, and step through guesses to see which crossings were already known. The page is self-contained. The top-level [play.html](play.html) is a copy for the reference run. Download the repository to play.

The command runs five rounds of feedback and three evaluations with the learned rates frozen. The optional date checks that the newest article set is from the previous day. It does not fetch new news.

## Generate fresh clues with Gemini

```sh
python run.py --gemini --submit 2027-01-02
```

The terminal prompts for a hidden API key if `GEMINI_API_KEY` is unset. Keep the key out of the repository. By default [gemini.py](gemini.py) uses `gemini-3.5-flash-lite` through the [Gemini Interactions API](https://aistudio.google.com/docs/structured-output). Use `--model` to override it. Each request includes one day of public headlines, short news summaries and allowed fills. Expect eight requests plus possible retries, subject to account quota and pricing.

The API supplies candidate clues. Python verifies that each answer belongs to its story and rejects answer leaks, blanks, overlong clues and clues with no source terms. These checks cannot prove every paraphrase is true. Review the final clues against their linked articles. The model cannot see player histories, choose a board, assign a score or change the rules.

The run writes to **live/**. Inspect `live/play.html` or rerun the exact saved candidates without a key:

```sh
python run.py --bank live/bank --out replay
```

Accepted batches are cached by date and a hash of the request, including model, schema and source text. Retry the same command after a transient outage. Use a new output folder for fresh generations. A failed API call stops the run, so the two modes cannot be confused. The review ZIP includes the accepted clues, puzzles, viewer and logs. It omits credentials and request headers.

## Reference experiment

The checked-in results use the **offline extractive generator**. It turns short summaries into definitions or missing-word clues. Fresh Gemini generations are a separate experiment and their scores can change. Both paths use the same player, learning rule and grid constraints.

| News date | Initial scores | Trained scores | Headline fills, initial → trained |
|---|---|---|---|
| [28 Dec](results/final-1.json) | 8 / 8 / 8 | 6 / 7 / 6 | 8 → 5 |
| [29 Dec](results/final-2.json) | 5 / 5 / 5 | 6 / 6 / 5 | 3 → 5 |
| [1 Jan](results/final-3.json) | 6 / 6 / 6 | 6 / 6 / 6 | 5 → 5 |

Scores are in sports, entertainment and current affairs order. The number in range rose from **6/9 to 8/9**. Summed distance from the target band fell from 6 to 1. The improvement on seed 42 comes from a single date. On each day the [untrained setter](results/baseline) had the same candidate grids, players and editorial tie-breakers. Its solve probabilities stayed at 0.5.

I repeated the experiment on [20 other seeds](results/robustness.json). The trained setter put 167 of 180 scores in range compared with 88 initially. It won 19 comparisons and lost one. This measures sensitivity to grid search on the same stories. It says little about other news days or human solvers. Run `python robustness.py` to repeat that check.

One miss explains why I kept the per-guess traces. On 28 December the entertainment reader got **DELHI** on a flight clue. The word occurred in an unrelated entertainment article. With the crossings D and I it became the best guess. Without them the same reader proposed THREE. My difficulty model overlooks this kind of overlap.

## What learns

1. **Choose a puzzle.** [grid.py](grid.py) tries 360 seeded starts, crossing matching letters at right angles. It rejects repeated words, duplicate stories, extra runs, side contact and grids larger than 9×9. [creator.py](creator.py) discards layouts that disclose another answer in a clue.
2. **Estimate difficulty.** Each reader has three rates for headline answers, details in their section and details elsewhere. Sum eight rates per reader for a score forecast. Minimise the sum of squared deviations from 5.5 plus the worst squared deviation. Smaller terms favour variety, legibility and crossings. The creator never tries a board on the players during search.
3. **Play once.** [game.py](game.py) keeps the key and passes masked slots to [player.py](player.py). Players use all headlines and an index of full articles in their own section. They rank words using rare terms shared with the clue, adjacent names, frequency, length and known letters. Each picks the most confident remaining clue. A correct guess reveals letters and resets the miss streak. The respective limits are 3, 4 and 6. Each new puzzle starts with fresh readers.
4. **Update.** For each evidence type the pooled rate is `(hits + 1) / (attempts + 2)`. Each reader’s estimate is `(reader_hits + 3 × pooled_rate) / (reader_attempts + 3)`. Pooling steadies estimates based on very few examples. A blank is a miss. An unattempted clue supplies no evidence. See the [generated log](results/improvement_log.md) and [counters](results/improvement_log.json).
5. **Freeze.** After five updates the creator reads three later dates without further learning. The [comparison](results/comparison.json) includes predicted scores, actual scores, crossings and the number of candidate layouts. The tests check for answer leakage, altered stopping rules, accidental learning on final dates and differences on replay. API tests use simulated network responses.

With the separately supplied format checker beside run.py:

```sh
python check_puzzle.py demo/final-1.json demo/final-2.json demo/final-3.json
```

## Data and limits

The [dated news inputs](data) contain 12 articles per day, four in each section, selected from [The Indian Express archives](https://indianexpress.com/archive/2027/01/01/). The article links and dates are retained. AI helped curate the news, write short leads, implement the code and test it. The players never see the leads, selected story IDs or any clue bank. Their indexes keep word counts and adjacent names from full articles. They lose sentence meaning, remember spelling perfectly and try each slot only once. The model estimates accuracy conditional on attempting a clue and ignores early exits when predicting a total.

To use a new issue, supply a JSON Lines file with `published_date`, `title`, `topic`, `url`, `body` and optionally `summary`. Use `sports`, `entertainment` or `current_affairs`. Run `python news.py stories.jsonl my_data/YYYY-MM-DD.json` in an existing directory, then supply eight dated files via `--data my_data --out scratch`. Sparse inputs can fail to yield eight connected words. In that case the program stops rather than inventing an answer.

Jayant Jagtap
