# Undervisited Radar — Rank the Next Roblox Breakout

![bounty](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)
![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/0xidan/undervisited-radar/rank.svg)
![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/0xidan/undervisited-radar/reward.svg)

**It ranks a game by what happened to the 40 most similar games last time —
and it stays silent in a week where nothing is going to break out.**

An entry for the make.fun bounty
[Undervisited Radar: Rank the Next Roblox Breakout](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4).
The program reads one snapshot of Roblox game records and prints a ranked
shortlist of at most 10 game ids: the games under 25,000 visits most likely
to pass 100,000 visits within the 30 days after the snapshot.

## How it works

- **10 features per game** — recent level, growth over the whole 14-day
  window and over its recent half, week-over-week ratio, favourites per
  visit, average session length, age, share of zero days, the gap between
  a flat month at the current level and the visits still needed, and
  total visits.
- **A reference set of 2,325 games** — every eligible game of the 12
  public practice snapshots, each with the outcome make.fun published
  for it, stored as text data in `reference-data.json` (per game: the 10
  features plus its realised log margin, log of visits gained in the
  following 30 days over visits needed to reach 100,000).
- **k-nearest neighbours, k = 40** — a game's score is the
  distance-weighted average of its 40 nearest reference games' realised
  margins, so a score near 0 means "games like this one typically made
  it". Straight-line growth extrapolations were tried first and ranked
  the true breakouts far worse; what similar games actually did is the
  stronger signal in this data.
- **The week decides the list length.** In a week where nothing breaks
  out, any pick scores 0 and an empty list scores 1. Such weeks show in
  the data: the whole platform's daily visits drift down, established
  games included. The program measures that drift from the established
  games (25,000+ visits); below 0.90 it prints an empty list. Otherwise
  it estimates the week's breakout count from the drift and prints about
  that many picks (3–10), because picks past the true number of
  breakouts dilute the score.

## Measured on the public examples

Against the kit's own checker, on the 13 public examples (bar 0.4 on the
practice snapshots, 1.0 on the brief's example): **12 of 13 pass**.
Per example: the brief's example 1.00; quiet weeks 0.47 / 0.34 / 0.47;
normal weeks 0.45 / 0.62 / 0.61; viral weeks 0.73 / 0.94 / 0.68; the
three no-breakout weeks 1.00 each (empty lists). Leave-one-snapshot-out
cross-validation of the same pipeline (each practice week predicted
from the other eleven) averages 0.62 of the maximum score per week.

## Running it

Python 3.13, standard library only, offline, deterministic (two runs
write identical bytes; ~0.5 s per snapshot against a 2 s cap).

The program follows the make.fun program harness: it reads every
`*.in` snapshot in the input directory (`MAKEFUN_INPUT_DIR`, default
`/input`) and writes `{"ranked": [...]}` to the matching `*.out` file
in the output directory (`MAKEFUN_OUTPUT_DIR`, default `/output`).

```
MAKEFUN_INPUT_DIR=snapshots MAKEFUN_OUTPUT_DIR=answers python3 main.py
```

## Files

- `main.py` — the program: features, neighbour scoring, week-drift policy.
- `reference-data.json` — the fitted reference set described above.
- `LICENSE` — MIT.
