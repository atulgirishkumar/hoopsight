"""Detect every basketball/hoop/player/referee box in every frame, and give
persistent track IDs to the classes that need them (player, referee).

Ported from the POC's `2_detect_and_track.py`. BODD (this repo's own
basketball detector, see docs/hoopsight_model_readme.md) replaced COCO-pretrained
YOLO early on: COCO found the ball in ~2% of frames vs BODD's ~50% — a 17px
basketball is invisible to a general-purpose detector in wide broadcast footage.
"""

from __future__ import annotations

from core.config import resolve_model_path
from core.util import frames_with_true_timestamps

REQUIRES = ()
PRODUCES = ("detections", "tracks")


def run(ctx) -> None:
    import pandas as pd
    import supervision as sv
    from ultralytics import YOLO

    detector_cfg = ctx.cfg.detector
    model_path = resolve_model_path(detector_cfg["model"])
    conf = detector_cfg.get("conf", 0.10)
    tracked_classes = set(detector_cfg.get("tracked_classes", ["player", "referee"]))

    model = YOLO(str(model_path))
    # ByteTrack ignores detections below its own activation threshold (0.25), which
    # would throw away exactly the low-confidence ball detections `conf` exists to
    # keep — so untracked classes (basketball, hoop) bypass the tracker entirely.
    tracker = sv.ByteTrack()

    rows: list[dict] = []
    for frame_idx, frame, time_sec in frames_with_true_timestamps(ctx.cfg.video_path):
        results = model(frame, verbose=False, conf=conf)[0]
        detections = sv.Detections.from_ultralytics(results)
        names = [model.names[int(c)] for c in detections.class_id]

        untracked = detections[[n not in tracked_classes for n in names]]
        for box, class_id, confidence in zip(untracked.xyxy, untracked.class_id, untracked.confidence):
            rows.append(
                {
                    "frame": frame_idx,
                    "time_sec": round(time_sec, 3),
                    "track_id": None,
                    "class_name": model.names[int(class_id)],
                    "confidence": round(float(confidence), 3),
                    "bbox": [round(float(v), 1) for v in box],
                }
            )

        tracked = tracker.update_with_detections(detections[[n in tracked_classes for n in names]])
        for box, class_id, confidence, track_id in zip(
            tracked.xyxy, tracked.class_id, tracked.confidence, tracked.tracker_id
        ):
            rows.append(
                {
                    "frame": frame_idx,
                    "time_sec": round(time_sec, 3),
                    "track_id": int(track_id),
                    "class_name": model.names[int(class_id)],
                    "confidence": round(float(confidence), 3),
                    "bbox": [round(float(v), 1) for v in box],
                }
            )

    columns = ["frame", "time_sec", "track_id", "class_name", "confidence", "bbox"]
    detections_df = pd.DataFrame(rows, columns=columns)
    ctx.save("detections", detections_df)
    ctx.save("tracks", detections_df[detections_df["track_id"].notna()])
