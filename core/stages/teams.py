"""Sort tracked players into two teams by jersey colour: sample the torso
pixel colour for each track across a few frames, average it, then k-means(2)
the results. No labels, no model download — referees are already excluded by
`detect_track`'s tracked-class split, so their striped shirts never pull the
two jersey clusters toward each other.

Ported from the POC's `3_assign_teams.py`. Known weakness (documented in
docs/superpowers/specs/2026-08-01-basketball-stats-pipeline-design.md): raw
pixel colour is not robust to lighting changes across the court — DINOv3
embeddings are the planned upgrade once this measurably misassigns players.
"""

from __future__ import annotations

from collections import defaultdict

REQUIRES = ("tracks",)
PRODUCES = ("teams",)


def _average_jersey_color(cap, detections, samples_per_track):
    import numpy as np

    step = max(1, len(detections) // samples_per_track)
    colors = []
    for d in detections[::step]:
        cap.set(1, d["frame"])  # cv2.CAP_PROP_POS_FRAMES == 1
        ok, frame = cap.read()
        if not ok:
            continue
        x1, y1, x2, y2 = [int(v) for v in d["bbox"]]
        w, h = x2 - x1, y2 - y1
        # crop to the torso: avoids head, shoes, and background bleeding into the color
        tx1, tx2 = x1 + int(0.25 * w), x1 + int(0.75 * w)
        ty1, ty2 = y1 + int(0.15 * h), y1 + int(0.55 * h)
        crop = frame[ty1:ty2, tx1:tx2]
        if crop.size == 0:
            continue
        colors.append(crop.reshape(-1, 3).mean(axis=0))
    return np.mean(colors, axis=0) if colors else None


def run(ctx) -> None:
    import cv2
    import numpy as np
    from sklearn.cluster import KMeans

    teams_cfg = ctx.cfg.teams
    samples_per_track = teams_cfg.get("samples_per_track", 8)
    min_detections = teams_cfg.get("min_detections", 5)

    tracks = ctx.load("tracks")
    by_track = defaultdict(list)
    for row in tracks[tracks["class_name"] == "player"].to_dict("records"):
        by_track[row["track_id"]].append(row)
    by_track = {t: ds for t, ds in by_track.items() if len(ds) >= min_detections}

    cap = cv2.VideoCapture(ctx.cfg.video_path)
    track_ids, features = [], []
    for track_id, detections in by_track.items():
        color = _average_jersey_color(cap, detections, samples_per_track)
        if color is not None:
            track_ids.append(track_id)
            features.append(color)
    cap.release()

    if len(features) < 2:
        ctx.save("teams", {})
        return

    kmeans = KMeans(n_clusters=2, n_init=10, random_state=0).fit(features)
    teams = {
        str(track_id): f"team_{'A' if label == 0 else 'B'}"
        for track_id, label in zip(track_ids, kmeans.labels_)
    }
    ctx.save("teams", teams)
