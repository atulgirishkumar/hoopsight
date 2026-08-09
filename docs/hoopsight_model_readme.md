# hoopsight-models

Produces model weights. Knows nothing about basketball logic, stats, or
pipeline orchestration — that lives in `hoopsight`.

## Scope boundary

| In this repo | Not in this repo |
|---|---|
| Datasets, training, experiments | Pipeline stages, runner, CLI |
| Export and publishing | Court geometry, game rules, profiles |
| **Intrinsic** eval — mAP, per-class recall | **Extrinsic** eval — event F1, box-score MAE |

Test: *could you delete this repo and still measure whether the pipeline
works?* If yes, it belongs here.

## Model inventory

| Slot | Status | Notes |
|---|---|---|
| `detect` | trained (BODD) | ball + hoop recall is the metric that matters; resolution beats model size |
| `reid` | off-the-shelf, weak | trained on pedestrians; can't separate two uniforms — fix via jersey numbers instead |
| `jersey_ocr` | POC uses VLM, ~19 min/game | top replacement target; score on precision-at-high-confidence, not accuracy |
| `scoreboard_ocr` | not built (Phase 1) | highest leverage — gives free ground truth |
| `court_kp` | not built (Phase 2) | enables auto homography |
| `shot_outcome` | not built (Phase 1) | use yolo |
| `pose` | off-the-shelf (Phase 6) | fine-tune only if occlusion measurably hurts |

## Domains

`fiba`, `local_gym`, `high_school`.

Start with **one model across all domains**. Split only when per-domain eval
shows a real gap — each split doubles retraining and evaluation cost forever.
When you split, fine-tune a shared base rather than training from scratch.

Court dimensions and game rules are **not** part of the model; they live in
`hoopsight` profiles.

## Training repo layout

```
hoopsight-models/
├── pyproject.toml
├── datasets/
│   ├── registry.yaml         # dataset_id -> source, version, hash, license, domain
│   ├── ingest/               # converters: BODD, roboflow, mined/ from hoopsight
│   └── splits/               # committed, deterministic — split by GAME, never by frame
├── configs/
│   ├── detector/{broadcast_v2,fiba_v3,gym_v1}.yaml
│   ├── jersey_ocr/crnn_v2.yaml
│   └── court_kp/fiba_v1.yaml
├── src/hoopsight_models/
│   ├── train.py  evaluate.py  export.py  publish.py
│   ├── data/                 # augmentation, domain transforms
│   └── tasks/{detector,jersey,scoreboard,court_kp,pose}/
├── experiments/              # one dir per run: config + metrics + model_card.md
└── scripts/
```

Datasets are not committed — DVC or HF Datasets. The repo holds only
`registry.yaml` and split manifests.

Every experiment dir must be reproducible from its contents alone.

## The registry — the only seam

One file, `models.yaml`, in the **code** repo. Weights on HF or S3, pinned by
SHA-256.

Rule: the registry holds **only what the code repo needs to load and correctly
use the model.** Everything else is provenance and lives in the model card.

```yaml
detector-fiba-v3:
  task: detect            # which backend slot it fills
  domain: fiba            # which footage it's for; cross-check against profile
  formats:
    pt:   {url: "hf://hoopsight/detector-fiba/v3/best.pt",   sha256: "a1b2…"}
    onnx: {url: "hf://hoopsight/detector-fiba/v3/best.onnx", sha256: "c3d4…"}
  model_card: "hf://hoopsight/detector-fiba/v3/model_card.md"
```

Naming: `{task}-{domain}-v{n}`, integers, never reused.

**The registry describes what the file doesn't know about itself.** A
checkpoint knows its classes, its input resolution, its architecture. It does
not know which pipeline slot it fills, which footage domain it's for, where to
download it, or whether it's the blessed version. That's the whole test for
whether a field belongs here.


## Publishing — how a model gets promoted

```
train  →  experiments/2026-08-20-detector-fiba-v3/
             │
             ▼  scripts/publish.py
   export (.pt + onnx) → sha256 → upload → model card
             │
             ▼
   opens a PR on `hoopsight` bumping models.yaml
             │
             ▼
   hoopsight CI: golden tests + `hoopsight eval` on held-out games
   posts the extrinsic scorecard diff as a PR comment
             │
             ▼
   merge = promotion
```

- Promotion is a reviewed PR with a measured before/after.
- `git log models.yaml` **is** the deployment history.
- Weights are never overwritten. New version, new ID, new SHA.
- Rollback is one revert.
- `publish.py` is the only sanctioned way weights leave this repo.

Intrinsic metrics justify a **training run**. Extrinsic metrics justify a
**release**.

## When to train at all

```
run `hoopsight eval --ablate`
  │
  ├─ bottleneck is NOT the detector
  │     └─► fix in `hoopsight`: rules, thresholds, geometry, possession logic
  │
  └─ bottleneck IS the detector
        ├─ low recall, one domain only   ─► fine-tune that domain
        ├─ low recall, all domains       ─► base model / architecture
        └─ recall fine, boxes imprecise  ─► resolution / NMS, NOT retraining
```

