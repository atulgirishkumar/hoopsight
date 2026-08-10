# Hoopsight 🏀

Basketball video in, JSON out. Local CLI, one run per game, every intermediate
result written to disk so you can inspect it, cache it, and swap it for ground
truth.

## Scope boundary

This repo owns the pipeline: orchestration, geometry, game rules, and the CLI.
It never trains models — those come from `hoopsight-models` via `models.yaml`.

| In this repo | Not in this repo |
|---|---|
| Pipeline stages, runner, CLI | Datasets, training, experiments |
| Court geometry, game rules, profiles | Model export and publishing |
| Extrinsic eval — event F1, box-score MAE | Intrinsic eval — mAP, per-class recall |

See [Model registry seam](#model-registry-seam) below, and
[`docs/hoopsight_model_readme.md`](docs/hoopsight_model_readme.md) for the full
training-repo story.

## Core idea — one DAG, two directory conventions

`stages/` and `features/` are a *convention*, not two mechanisms:

- **`stages/`** — expensive, touch pixels or models, produce reusable
  intermediate artifacts
- **`features/`** — cheap, pure arithmetic over artifacts, produce
  customer-facing JSON

Both register as nodes in the same graph. `hoopsight run box-score` means
"resolve everything `box-score` needs, skip what's fresh, run the rest." The
runner doesn't know or care which directory a node lives in.

## Quickstart

One-time setup:

```bash
cd hoopsight
uv sync
```

Every new terminal:

```bash
source .venv/bin/activate
```

Then:

```bash
hoopsight list
hoopsight run box-score --video ../videos/la_vs_gs_part1.mp4 --name run1
```

(`uv sync` only needs re-running after `pyproject.toml`/`uv.lock` changes —
not every terminal.)

## Pipeline nodes

Each node is named after the artifact it produces. `hoopsight run <node>`
topo-sorts `REQUIRES` back to whatever's missing and runs only that.

| Node | Requires | Produces |
|---|---|---|
| `detections` | — | detections |
| `tracks` | — | tracks |
| `identities` | tracks | identities |
| `teams` | tracks, identities | teams |
| `court` | detections | court |
| `possessions` | tracks, court | possessions |
| `candidate-events` | tracks, court | candidate_events |
| `events` | candidate_events | events |
| `positions` | tracks, court | positions |
| `box-score` | events, teams | box_score |
| `shot-chart` | positions, court | shot_chart |
| `trajectories` | positions | trajectories |
| `cutups` | events | cutups |
| `report` | box_score | report |

Run `hoopsight list` for the live version of this table straight from the
registry (`core/runner.py`'s `NODES` dict) — the source of truth if this
drifts.

Two ways to run a node, plus a re-run switch:

- `hoopsight run <node> --video V --name N` — resolves and runs the whole
  chain, skipping any artifact already on disk.
- `hoopsight run-stage <node> --video V --name N` — runs exactly this node,
  ignoring its dependency chain. Use after hand-editing an upstream artifact.
- `--force` — re-run even if artifacts already exist.
- `--profile <name>` — pick a config from `configs/` (default: `default`).

## Work directory & outputs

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

**Storage format** — Parquet for the tabular artifacts (`detections`,
`tracks`, anything per-frame), JSON for everything small enough for a human to
read (`teams`, `court`, `events`, `box_score`). A full game is roughly
30 fps × 2400 s × 12 boxes ≈ 900k rows; as JSONL that's 150–200 MB and every
downstream stage re-parses all of it, where Parquet is ~10–15 MB, columnar,
and 20–50× faster to load.

To read a Parquet artifact without leaving the terminal:

```bash
hoopsight inspect tracks --work runs/lakers-2026-08-01 --as jsonl
```

## Configuration

Precedence, lowest to highest: `configs/default.yaml` → `configs/<profile>.yaml`
→ explicit overrides. The merged result is what gets snapshotted to
`run.yaml` in the work directory.

A profile sets `league` (keys into `specs.py`'s court dimensions/rules),
`domain` (keys into `models.yaml`), `court_strategy` (`manual` | `fixed_auto`
| `broadcast_auto`), plus per-node tuning under `detector:`, `teams:`,
`court:`, `events:`, `describe:`. `nba_broadcast.yaml` is the validated
baseline (tuned against `videos/lakers_game.mp4`); `fiba.yaml` and
`high_school.yaml` are copies waiting on their own footage to tune against.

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
    ├── cli.py                    # `hoopsight run`, `hoopsight run-stage`, `hoopsight list`, `hoopsight inspect`
    ├── config.py                 # RunConfig dataclass, YAML + model-registry lookups
    ├── runner.py                 # node registry, topo sort, skip-existing, --force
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

## Model registry seam

Model weights are never trained here — they come from `hoopsight-models` via
one file, `models.yaml`, pinned by SHA-256:

```yaml
detector-nba_broadcast-v1:
  task: detect
  domain: nba_broadcast
  formats:
    pt: {path: "models/BODD_yolov8n_0001.pt"}
  model_card: null
```

Naming convention: `{task}-{domain}-v{n}`, integers, never reused. The
registry holds only what this repo needs to load and correctly use a model
(task slot, domain, file location) — everything else (architecture, training
data, provenance) lives in the model card over in `hoopsight-models`.

`git log models.yaml` is the deployment history: a version bump is a reviewed
PR with a measured before/after, and rollback is one revert. Full detail —
dataset layout, training/eval/publish flow, when to retrain vs. fix pipeline
logic — lives in [`docs/hoopsight_model_readme.md`](docs/hoopsight_model_readme.md).

## Contributing

### Stage contract

A stage (or feature — same contract, different directory) is a normal
function plus two lists saying what it needs and what it makes.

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

`ctx` (`core/runner.py`'s `Context`) is the entire surface a contributor has
to learn:

- `ctx.load(name)` / `ctx.save(name, data)` — artifact I/O; format (Parquet vs
  JSON) is looked up from `schemas.ARTIFACT_FORMATS`, so stages never touch
  paths or serialization directly.
- `ctx.has(name)` — whether an artifact already exists (what the runner uses
  to decide skip-vs-run).
- `ctx.log` — a logger writing to both stdout and `logs/run.log`.
- `ctx.cfg` — the resolved `RunConfig` for this run.

### Adding a new node

1. Write the module under `stages/` or `features/` with `REQUIRES`,
   `PRODUCES`, and `run(ctx)`.
2. Add its output artifact(s) to `schemas.ARTIFACT_FORMATS` in `schemas.py`
   (and a dataclass, if the shape is worth documenting).
3. Register the node in the `NODES` dict at the top of `core/runner.py` —
   this is the only place node names map to modules; `REQUIRES`/`PRODUCES`
   supply the edges the topo sort resolves.

`hoopsight list` reads straight from `NODES`, so a correctly-registered node
shows up there automatically.

See [`docs/roadmap.md`](docs/roadmap.md) for what capability to build next and
what it depends on.
