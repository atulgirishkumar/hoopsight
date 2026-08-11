"""Node registry, topo sort, skip-existing, --force. This is the entire DAG
engine: `hoopsight run box-score` means "resolve everything box-score needs,
skip what's fresh, run the rest." This module doesn't know or care whether a
node lives under stages/ or features/ — REQUIRES/PRODUCES are the only edges.
"""

from __future__ import annotations

import hashlib
import logging
from datetime import datetime
from pathlib import Path
from types import ModuleType

import yaml

from core import schemas, util
from core.config import RunConfig
from core.features import box_score, cutups, report, shot_chart, trajectories
from core.stages import (
    court,
    describe,
    detect_track,
    events,
    positions,
    possession,
    resolve_players,
    team_labels,
    teams,
)

# node name -> module. Node names are the artifact each module's PRODUCES is
# named after (kebab-case); a module producing more than one artifact (e.g.
# detect_track) is reachable by any of them.
NODES: dict[str, ModuleType] = {
    "detections": detect_track,
    "tracks": detect_track,
    "identities": resolve_players,
    "teams": teams,
    "team-labels": team_labels,
    "court": court,
    "possessions": possession,
    "candidate-events": events,
    "events": describe,
    "positions": positions,
    "box-score": box_score,
    "shot-chart": shot_chart,
    "trajectories": trajectories,
    "cutups": cutups,
    "report": report,
}


class Context:
    """What a stage/feature's `run(ctx)` gets: resolved config, artifact
    load/save, and a logger."""

    def __init__(self, cfg: RunConfig):
        self.cfg = cfg
        self.work_dir = cfg.work_dir
        self.artifacts_dir = util.ensure_dir(self.work_dir / "artifacts")
        self.media_dir = util.ensure_dir(self.work_dir / "media")
        util.ensure_dir(self.work_dir / "logs")

        self.log = logging.getLogger(cfg.run_name)
        self.log.setLevel(logging.INFO)
        if not self.log.handlers:
            handler = logging.FileHandler(self.work_dir / "logs" / "run.log")
            handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
            self.log.addHandler(handler)
            self.log.addHandler(logging.StreamHandler())

        self.manifest_path = self.work_dir / "manifest.json"
        self.manifest: dict = util.read_json(self.manifest_path) if self.manifest_path.exists() else {}

    def artifact_path(self, name: str) -> Path:
        ext = "parquet" if schemas.ARTIFACT_FORMATS[name] == "parquet" else "json"
        return self.artifacts_dir / f"{name}.{ext}"

    def has(self, name: str) -> bool:
        return self.artifact_path(name).exists()

    def load(self, name: str):
        path = self.artifact_path(name)
        if schemas.ARTIFACT_FORMATS[name] == "parquet":
            import pandas as pd

            return pd.read_parquet(path)
        return util.read_json(path)

    def save(self, name: str, data) -> None:
        path = self.artifact_path(name)
        if schemas.ARTIFACT_FORMATS[name] == "parquet":
            data.to_parquet(path, index=False)
        else:
            util.write_json(path, data)

    def write_run_yaml(self) -> None:
        with open(self.work_dir / "run.yaml", "w") as f:
            yaml.safe_dump(self.cfg.as_dict(), f, sort_keys=False)

    def record_manifest(self, module: ModuleType, duration_s: float) -> None:
        produced_at = datetime.now().isoformat()
        for name in module.PRODUCES:
            path = self.artifact_path(name)
            self.manifest[name] = {
                "path": str(path.relative_to(self.work_dir)),
                "fingerprint": hashlib.sha256(path.read_bytes()).hexdigest()[:16],
                "node": module.__name__,
                "version": getattr(module, "VERSION", 1),
                "produced_at": produced_at,
                "duration_s": duration_s,
            }
        util.write_json(self.manifest_path, self.manifest)


def _artifact_producers() -> dict[str, ModuleType]:
    producers: dict[str, ModuleType] = {}
    for module in set(NODES.values()):
        for artifact in module.PRODUCES:
            producers[artifact] = module
    return producers


def resolve_order(target_node: str) -> list[ModuleType]:
    """Topo-sorted list of modules needed to satisfy `target_node`, ending
    with the node itself."""
    if target_node not in NODES:
        raise KeyError(f"unknown node {target_node!r} — see `hoopsight list`")

    producers = _artifact_producers()
    order: list[ModuleType] = []
    done: set[str] = set()
    visiting: set[str] = set()

    def visit(module: ModuleType) -> None:
        if module.__name__ in done:
            return
        if module.__name__ in visiting:
            raise RuntimeError(f"circular dependency at {module.__name__}")
        visiting.add(module.__name__)
        for req in module.REQUIRES:
            if req not in producers:
                raise KeyError(f"{module.__name__} requires {req!r}, but no node produces it")
            visit(producers[req])
        visiting.discard(module.__name__)
        done.add(module.__name__)
        order.append(module)

    visit(NODES[target_node])
    return order


def run(target_node: str, cfg: RunConfig) -> Context:
    ctx = Context(cfg)
    ctx.write_run_yaml()
    for module in resolve_order(target_node):
        fresh = all(ctx.has(name) for name in module.PRODUCES)
        if fresh and not cfg.force:
            ctx.log.info(f"skip {module.__name__} (have {', '.join(module.PRODUCES)})")
            continue
        ctx.log.info(f"run  {module.__name__} -> {', '.join(module.PRODUCES)}")
        with util.timed() as t:
            module.run(ctx)
        ctx.record_manifest(module, t["duration_s"])
    return ctx


def run_stage(node: str, cfg: RunConfig) -> Context:
    """Run exactly this node's module, ignoring the dependency chain — for
    re-running one stage after hand-editing an upstream artifact."""
    if node not in NODES:
        raise KeyError(f"unknown node {node!r} — see `hoopsight list`")
    ctx = Context(cfg)
    module = NODES[node]
    ctx.log.info(f"run-stage {module.__name__} -> {', '.join(module.PRODUCES)}")
    with util.timed() as t:
        module.run(ctx)
    ctx.record_manifest(module, t["duration_s"])
    return ctx


def list_nodes() -> list[dict]:
    return [
        {"node": name, "requires": module.REQUIRES, "produces": module.PRODUCES}
        for name, module in sorted(NODES.items())
    ]
