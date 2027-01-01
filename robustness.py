"""Repeat the same experiment on fixed news with 20 alternate layout seeds."""
import io
from contextlib import redirect_stdout
from tempfile import TemporaryDirectory
from pathlib import Path
import json
from run import ROOT, run, save


def repeat():
    runs = []
    with TemporaryDirectory() as tmp:
        out = Path(tmp)
        for seed in range(20):
            with redirect_stdout(io.StringIO()):
                run(ROOT / "data", out, seed, None)
            rows = json.loads((out / "comparison.json").read_text(encoding="utf8"))
            record = {"seed": seed}
            for metric in ("in_band", "distance"):
                for model in ("initial", "learned"):
                    record[f"{model}_{metric}"] = sum(r[model][metric] for r in rows)
            runs.append(record)
    save(ROOT / "results" / "robustness.json", runs)
    for field in list(runs[0])[1:]:
        print(field, sum(s[field] for s in runs))
    for name, sign in (("better", 1), ("tied", 0), ("worse", -1)):
        print(name, sum((r["learned_in_band"] > r["initial_in_band"]) -
                        (r["learned_in_band"] < r["initial_in_band"]) == sign for r in runs))


if __name__ == "__main__":
    repeat()
