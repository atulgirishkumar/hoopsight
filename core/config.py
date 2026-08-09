"""RunConfig: YAML config loading + models.yaml registry lookups.

Precedence, lowest to highest: configs/default.yaml -> configs/<profile>.yaml
-> explicit overrides passed to `load_config`. The merged result is what gets
snapshotted to `run.yaml` in the work directory (see runner.py).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
CONFIGS_DIR = REPO_ROOT / "configs"
MODELS_YAML = REPO_ROOT / "models.yaml"


@dataclass
class RunConfig:
    run_name: str
    video_path: str
    league: str
    domain: str
    court_strategy: str
    detector: dict = field(default_factory=dict)
    teams: dict = field(default_factory=dict)
    court: dict = field(default_factory=dict)
    events: dict = field(default_factory=dict)
    describe: dict = field(default_factory=dict)
    work_root: str = "runs"
    force: bool = False

    @property
    def work_dir(self) -> Path:
        return Path(self.work_root) / self.run_name

    def as_dict(self) -> dict:
        d = dict(self.__dict__)
        d["work_dir"] = str(self.work_dir)
        return d


def _load_yaml(path: Path) -> dict:
    with open(path) as f:
        return yaml.safe_load(f) or {}


def _deep_merge(base: dict, override: dict) -> dict:
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def load_config(
    run_name: str,
    video_path: str,
    profile: str = "default",
    work_root: str = "runs",
    force: bool = False,
    overrides: dict | None = None,
) -> RunConfig:
    merged = _load_yaml(CONFIGS_DIR / "default.yaml")
    if profile != "default":
        merged = _deep_merge(merged, _load_yaml(CONFIGS_DIR / f"{profile}.yaml"))
    if overrides:
        merged = _deep_merge(merged, overrides)

    return RunConfig(
        run_name=run_name,
        video_path=video_path,
        league=merged["league"],
        domain=merged["domain"],
        court_strategy=merged["court_strategy"],
        detector=merged.get("detector", {}),
        teams=merged.get("teams", {}),
        court=merged.get("court", {}),
        events=merged.get("events", {}),
        describe=merged.get("describe", {}),
        work_root=work_root,
        force=force,
    )


def resolve_model_path(model_key: str) -> Path:
    """Look up a models.yaml entry and return a local filesystem path to the
    weight file. Only local `path` entries are supported today — `url` entries
    (fetched from hoopsight-models via HF/S3) are the seam for when that repo
    exists, not implemented yet.
    """
    registry = _load_yaml(MODELS_YAML)
    if model_key not in registry:
        raise KeyError(f"no models.yaml entry for {model_key!r} — known: {sorted(registry)}")

    formats = registry[model_key]["formats"]
    pt_entry = formats.get("pt")
    if pt_entry is None:
        raise KeyError(f"models.yaml entry {model_key!r} has no 'pt' format")
    if "path" in pt_entry:
        return REPO_ROOT / pt_entry["path"]
    raise NotImplementedError(
        f"{model_key!r} has a 'url' but no local 'path' — downloading from the "
        "hoopsight-models registry isn't implemented yet; vendor the weight "
        "locally and add a 'path' under its 'pt' format."
    )
