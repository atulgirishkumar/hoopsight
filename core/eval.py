"""Metrics + ablation vs labels/ ground truth.

Not built yet — `labels/` is empty (no hand-annotated ground truth committed
yet). Once it has games with known box scores, `ablate()` is what
hoopsight-models' publish.py (see docs/hoopsight_model_readme.md) calls to
post the extrinsic scorecard diff on a model-promotion PR: run the pipeline
with and without a candidate model swapped in, diff the resulting box scores
against `labels/`, and report whether the swap helped.
"""

from __future__ import annotations

from pathlib import Path


def score_run(work_dir: Path, labels_dir: Path) -> dict:
    """Compare a run's box_score.json against hand-annotated ground truth in
    `labels_dir` for the same game. Returns a dict of metrics (e.g. event F1,
    box-score MAE per stat)."""
    raise NotImplementedError("no labels/ ground truth committed yet")


def ablate(work_dir: Path, labels_dir: Path, node: str, candidate_config: dict) -> dict:
    """Re-run `node` (and everything downstream of it) with `candidate_config`
    swapped in, then diff `score_run` before vs after."""
    raise NotImplementedError("no labels/ ground truth committed yet")
