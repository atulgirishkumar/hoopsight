"""One dataclass per artifact shape — the team's shared contract.

`ARTIFACT_FORMATS` tells the runner's `Context.load`/`save` (runner.py) how to
serialize each artifact by name: "parquet" for per-frame tabular data,
"json" for everything else. Stages only need to know the artifact name;
the format lookup happens once, here.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class VideoMeta:
    path: str
    fps: float
    frame_count: int
    width: int
    height: int
    duration_sec: float


@dataclass
class Detection:
    """One row of `detections.parquet` / `tracks.parquet`.

    `tracks.parquet` is the subset of `detections.parquet` where `track_id`
    is not null (currently: player, referee — the classes the detector's
    accompanying tracker assigns a persistent id to).
    """

    frame: int
    time_sec: float
    class_name: str  # "basketball" | "hoop" | "player" | "referee"
    confidence: float
    bbox: list[float]  # [x1, y1, x2, y2]
    track_id: int | None = None


@dataclass
class CourtConfig:
    """`court.json` — not a homography yet (Phase 2), just the "ball is near
    the hoop" threshold, expressed relative to the hoop's detected width so it
    survives a panning broadcast camera zooming in and out."""

    strategy: str  # "manual" | "fixed_auto" | "broadcast_auto"
    near_factor: float
    min_near_px: float
    min_hoop_conf: float
    frames_with_hoop: int
    median_hoop_width_px: float


@dataclass
class CandidateEvent:
    start_sec: float
    end_sec: float
    shooter_track_id: int | None


@dataclass
class Event(CandidateEvent):
    result: str = "unclear"  # "made" | "missed" | "unclear"


@dataclass
class TeamTally:
    attempts: int = 0
    makes: int = 0


@dataclass
class BoxScore:
    team_A: TeamTally = field(default_factory=TeamTally)
    team_B: TeamTally = field(default_factory=TeamTally)
    unassigned: TeamTally = field(default_factory=TeamTally)


# artifact name -> serialization format used by runner.Context.load/save
ARTIFACT_FORMATS: dict[str, str] = {
    "video_meta": "json",
    "detections": "parquet",
    "tracks": "parquet",
    "identities": "json",
    "teams": "json",
    "team_labels": "json",
    "court": "json",
    "possessions": "json",
    "candidate_events": "json",
    "events": "json",
    "box_score": "json",
    "shot_chart": "json",
    "trajectories": "json",
    "cutups": "json",
    "report": "json",
}
