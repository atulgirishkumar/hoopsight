# hoopsight

Basketball video in, JSON out. Local CLI, one run per game, every intermediate
result written to disk so you can inspect it, cache it, and swap it for ground
truth.

Model weights come from `hoopsight-models` via `models.yaml`. This repo owns
the pipeline, the logic, the geometry, and the rules — never training.

## Core idea — one DAG, two directory conventions

`stages/` and `features/` are a *convention*, not two mechanisms:

- **`stages/`** — expensive, touch pixels or models, produce reusable
  intermediate artifacts
- **`features/`** — cheap, pure arithmetic over artifacts, produce
  customer-facing JSON

Both register as nodes in the same graph. `hoopsight run box-score` means
"resolve everything `box-score` needs, skip what's fresh, run the rest." The
runner doesn't know or care which directory a node lives in.

## Stage contract

A stage is a normal function plus two lists saying what it needs and what it
makes.

```python
# core/stages/events.py

REQUIRES = ("tracks", "hoop")       # artifacts I read
PRODUCES = ("candidate_events",)    # artifacts I write

def run(ctx):
    tracks = ctx.load("tracks")
    hoop   = ctx.load("hoop")
    ...
    ctx.save("candidate_events", events)
```

Features look identical — same three names, different directory. `ctx` is what
the runner hands in: the resolved config, the artifact load/save pair, and a
logger. That's the entire surface a contributor has to learn.

**What it buys.** Today you have to remember `1 → 2 → 2.5 → 3 → 4 → 5`, and
forgetting step 4 makes step 5 fail in a confusing way. The runner reads
`REQUIRES` and works the order out itself:

```bash
hoopsight run candidate-events    # runs whatever's missing, skips what's already there
```

The dict at the top of `runner.py` maps a node name to its module; `REQUIRES`
and `PRODUCES` supply the edges it topo-sorts over.


## Repo layout

Flat package, eight files of actual infrastructure — everything else is a
stage, a feature, or a constant.

```
hoopsight/
├── pyproject.toml                # uv, deps; installs the `hoopsight` command
├── README.md
├── models.yaml                   # the seam with hoopsight-models
├── configs/
│   ├── default.yaml
│   ├── nba_broadcast.yaml
│   ├── fiba.yaml
│   └── high_school.yaml
├── docs/                       
├── models/                       # git-lfs, resolved via models.yaml
└── core/
    ├── __init__.py
    ├── cli.py                    # `hoopsight run`, `hoopsight run-stage`, `hoopsight list`
    ├── config.py                 # RunConfig dataclass, YAML + model-registry lookups
    ├── runner.py                 # ~100-150 lines: node registry, topo sort, skip-existing, --force
    ├── schemas.py                # one dataclass per artifact shape — the team's shared contract
    ├── specs.py                  # court dimensions + game rules, per league (NBA/FIBA/NCAA/HS)
    ├── viz.py                    # court diagram + overlay drawing, shared by every spatial feature
    ├── util.py                   # geometry, io, timing helpers
    ├── eval.py                   # metrics + ablation vs labels/ ground truth
    ├── stages/
    │   ├── detect_track.py
    │   ├── resolve_players.py
    │   ├── teams.py
    │   ├── court.py               # strategy: manual | fixed_auto | broadcast_auto
    │   ├── possession.py
    │   ├── events.py
    │   ├── describe.py
    │   └── positions.py
    └── features/
        ├── box_score.py
        ├── shot_chart.py
        ├── trajectories.py
        ├── cutups.py
        └── report.py
```

## Work directory

One directory per run. Everything about that run lives inside it.

```
runs/lakers-2026-08-01/
├── run.yaml              # fully resolved config snapshot
├── manifest.json         # artifact -> {path, fingerprint, node, version,
│                         #              produced_at, duration_s}
├── artifacts/
│   ├── video_meta.json   detections.parquet   tracks.parquet
│   ├── identities.json   teams.json           court.json
│   ├── possessions.json  events.json          box_score.json
├── media/
│   ├── clips/event_0.mp4
│   └── plots/shot_chart.png
└── logs/run.log
```

`run.yaml` plus `manifest.json` make a run reproducible and diffable — you can
tell exactly why two runs differ, and which node produced the difference.

## Storage format — Parquet for the tabular artifacts

A full game is roughly 30 fps × 2400 s × 12 boxes ≈ **900k rows**. As JSONL
that's 150–200 MB, and every downstream stage re-parses all of it. Parquet is
~10–15 MB, columnar, and 20–50× faster to load.

- **Parquet** — `detections`, `tracks`, `poses` (anything per-frame tabular)
- **JSON** — `teams`, `court`, `events`, `box_score` (small, humans read these)

The POC leaned hard on `cat`-ability, and Parquet loses it. The mitigation is
an explicit escape hatch:

```bash
hoopsight inspect tracks --work runs/lakers/ --as jsonl
```
