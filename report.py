"""Plain-text audit for the five updates. Every number comes from a real run."""
from player import LIMITS


def improvement_log(records):
    lines = ["# Learning log", "",
             "Scores and forecasts run in sports, entertainment, current affairs order.",
             "The target is 5 or 6 of 8 per person. Each rate is the estimated chance",
             "of a correct guess on an attempted clue. Unplayed clues do not count as misses.", ""]
    for record in records:
        lines += [f"## Round {record['round']} · {record['date']}", "",
                  "Solved **" + " / ".join(map(str, record["scores"])) + "** of 8. "
                  + f"{record['in_band']}/3 players in range.",
                  "Reached miss limit — " + (", ".join(record["gave_up"]) or "none") + ".",
                  f"The board used {record['headlines']} headline answers and "
                  f"{8-record['headlines']} from the article text. It had {record['crossings']} crossings.",
                  "", "Estimated success before → after this round", "",
                  "| Reader | Headline | Own section detail | Other section detail |",
                  "|---|---:|---:|---:|"]
        changes = []
        for who in LIMITS:
            row = [who.removesuffix("_fan").replace("_", " ").capitalize()]
            for key in ("headline", "specialist", "outside"):
                old, new = record["before"][who][key], record["after"][who][key]
                row.append(f"{old:.1%} → {new:.1%}")
                changes.append((abs(new-old), row[0], key, new-old))
            lines.append("| " + " | ".join(row) + " |")
        _, name, kind, diff = max(changes)
        category = {"headline":"headline answers", "specialist":"details in their own section",
                    "outside":"details outside their section"}[kind]
        lines += ["", f"Largest update for the {name.lower()} reader on {category} "
                  f"({diff*100:+.1f} percentage points)."]
        if record["round"] < len(records):
            nxt = records[record["round"]]
            lines.append(f"Next selection used {nxt['headlines']} headline answers. "
                         "Forecast for that layout was " +
                         " / ".join(str(x) for x in nxt["forecast"].values()) + ".")
        else:
            lines.append("Froze these nine rates for all three unseen dates.")
        lines.append("")
    return "\n".join(lines)
