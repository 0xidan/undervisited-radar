"""Undervisited Radar — rank the next Roblox breakout.

Reads one snapshot of game records per input file ({"snapshot_date": ...,
"games": [...]}) and writes a ranked shortlist of at most 10 game ids:
the games under 25,000 visits most likely to reach 100,000 visits within
the 30 days after the snapshot, likeliest first.

How it works
------------
Every game is reduced to 10 features describing its level, growth,
engagement and how far it still has to climb (see `features`).  The
program then asks, for each game, what happened to the 40 most similar
games in the reference set (reference-data.json: every eligible game of
the 12 public practice snapshots, with the outcome make.fun published
for it).  A game's score is the distance-weighted average of those
neighbours' realised log margins — log of (visits actually gained in
the next 30 days / visits that were needed to reach 100,000) — so a
score near or above 0 means "games like this one typically made it".

How many picks to print is decided by the week itself.  In a week
where nothing breaks out the only correct answer is an empty list, and
such weeks show in the data: the whole platform drifts down, the
established games included.  The program measures that drift from the
established games (25,000+ visits); below a drift of 0.90 it prints an
empty list.  Otherwise it estimates the week's breakout count from the
drift and prints about that many picks (never fewer than 3, never
more than 10): extra picks past the true number of breakouts dilute
the score, and missing picks leave points on the table.

The program is deterministic, offline, and uses only the standard
library.  Input/output follow the make.fun program harness: snapshots
are the *.in files of the input directory (MAKEFUN_INPUT_DIR, default
/input); answers go to the matching *.out files of the output
directory (MAKEFUN_OUTPUT_DIR, default /output).
"""

import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
K_NEIGHBOURS = 40
NOTHING_DRIFT = 0.90      # below this platform drift, expect no breakout
DRIFT_BASE = 0.86         # drift at which the expected breakout count is 0
DRIFT_PER_BREAKOUT = 40.0 # expected breakouts per unit of drift above base
MIN_PICKS = 3
MAX_PICKS = 10


def lin_slope(xs, ys):
    """Slope of the least-squares line through (xs, ys)."""
    n = len(xs)
    mx = sum(xs) / n
    my = sum(ys) / n
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    sxx = sum((x - mx) ** 2 for x in xs)
    return sxy / sxx if sxx else 0.0


def features(game):
    """The 10 model features of one game record, in reference-set order."""
    daily = game.get("daily_visits") or [0]
    n = len(daily)
    visits = game.get("visits", 0)
    log_series = [math.log(v + 1) for v in daily]
    slope = lin_slope(range(n), log_series)
    half = n // 2
    slope_late = lin_slope(range(n - half), log_series[half:]) if n - half > 1 else slope
    last3 = sum(daily[-3:]) / 3.0
    # Clamp at 1: features() is only ever called on eligible games, but a
    # record at or past 100,000 visits would otherwise take log of a
    # negative gap below.
    need = max(100000 - visits, 1)
    return [
        math.log1p(last3),                                        # level
        slope,                                                    # growth, whole window
        slope_late,                                               # growth, recent half
        math.log((sum(daily[half:]) + 7) / (sum(daily[:half]) + 7)),  # week ratio
        game.get("favorites", 0) / max(visits, 1),                # favourites per visit
        game.get("avg_session_min", 0),                           # session length
        math.log1p(game.get("days_since_release", 1)),            # age
        sum(1 for v in daily if v == 0) / n,                      # share of zero days
        math.log(need / (last3 * 30 + 1)),                        # gap vs a flat month
        math.log1p(visits),                                       # total visits
    ]


def load_reference():
    """The reference set, standardised once: (rows, margins) with each row
    a list of weighted z-scores in feature order."""
    with open(os.path.join(HERE, "reference-data.json"), encoding="utf-8") as fh:
        data = json.load(fh)
    mean, std, weights = data["mean"], data["std"], data["feature_weights"]
    rows, margins = [], []
    for row in data["rows"]:
        rows.append([(row[i] - mean[i]) / std[i] * weights[i] for i in range(10)])
        margins.append(row[10])
    return rows, margins, mean, std, weights


def predict_margin(feat, rows, margins, mean, std, weights):
    """Distance-weighted mean of the K nearest reference games' margins."""
    z = [(feat[i] - mean[i]) / std[i] * weights[i] for i in range(10)]
    dists = []
    kth = math.inf  # current K-th smallest distance, for early cut-off
    for idx, row in enumerate(rows):
        d2 = 0.0
        for a, b in zip(z, row):
            diff = a - b
            d2 += diff * diff
            if d2 > kth:
                break
        if d2 <= kth:
            dists.append((d2, idx))
            if len(dists) > K_NEIGHBOURS:
                dists.sort()
                dists.pop()
                kth = dists[-1][0]
    num = den = 0.0
    for d2, idx in dists:
        w = 1.0 / (math.sqrt(d2) + 0.5)
        num += w * margins[idx]
        den += w
    return num / den if den else -99.0


def platform_drift(games):
    """Median week ratio (last half vs first half of daily visits) over the
    established games; 1.0 when a snapshot has none."""
    ratios = []
    for game in games:
        if game.get("visits", 0) >= 25000:
            daily = game.get("daily_visits") or [0]
            half = len(daily) // 2
            ratios.append((sum(daily[half:]) + 7) / (sum(daily[:half]) + 7))
    if not ratios:
        return 1.0
    ratios.sort()
    mid = len(ratios) // 2
    return ratios[mid] if len(ratios) % 2 else (ratios[mid - 1] + ratios[mid]) / 2


def rank_snapshot(snapshot, ref):
    rows, margins, mean, std, weights = ref
    games = snapshot.get("games", [])
    drift = platform_drift(games)
    if drift < NOTHING_DRIFT:
        return []
    scored = []
    for game in games:
        if game.get("visits", 0) < 25000:
            margin = predict_margin(features(game), rows, margins, mean, std, weights)
            scored.append((-margin, str(game.get("id"))))
    scored.sort()
    expected = max(0.0, drift - DRIFT_BASE) * DRIFT_PER_BREAKOUT
    want = int(min(MAX_PICKS, max(MIN_PICKS, round(expected))))
    return [game_id for _, game_id in scored[:want]]


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    ref = load_reference()
    os.makedirs(out_dir, exist_ok=True)
    for name in sorted(os.listdir(in_dir)):
        if not name.endswith(".in"):
            continue
        with open(os.path.join(in_dir, name), encoding="utf-8") as fh:
            snapshot = json.load(fh)
        answer = {"ranked": rank_snapshot(snapshot, ref)}
        out_path = os.path.join(out_dir, name[:-3] + ".out")
        with open(out_path, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(answer) + "\n")


if __name__ == "__main__":
    main()
