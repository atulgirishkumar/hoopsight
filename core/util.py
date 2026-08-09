"""Geometry, io, timing, and video helpers shared across stages and features."""

from __future__ import annotations

import json
import math
import os
import subprocess
import time
from contextlib import contextmanager
from pathlib import Path


def distance(x1: float, y1: float, x2: float, y2: float) -> float:
    return math.hypot(x1 - x2, y1 - y2)


def bbox_center(bbox: list[float]) -> tuple[float, float]:
    x1, y1, x2, y2 = bbox
    return (x1 + x2) / 2, (y1 + y2) / 2


def bbox_width(bbox: list[float]) -> float:
    return bbox[2] - bbox[0]


def ensure_dir(path: str | Path) -> Path:
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    return path


def read_jsonl(path: str | Path) -> list[dict]:
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def write_jsonl(path: str | Path, rows: list[dict]) -> None:
    with open(path, "w") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")


def read_json(path: str | Path):
    with open(path) as f:
        return json.load(f)


def write_json(path: str | Path, data) -> None:
    with open(path, "w") as f:
        json.dump(data, f, indent=2)


@contextmanager
def timed():
    """Yields a dict that gets `duration_s` filled in on exit — for manifest.json."""
    result: dict = {}
    start = time.monotonic()
    try:
        yield result
    finally:
        result["duration_s"] = round(time.monotonic() - start, 3)


def frames_with_true_timestamps(path: str | Path):
    """Yield (frame_idx, frame, time_sec) using each frame's actual container
    timestamp (CAP_PROP_POS_MSEC), not frame_idx / assumed_fps.

    Declared frame rates on broadcast footage (supervision/cv2's reported fps,
    ffprobe's r_frame_rate) don't always match nb_frames/duration closely enough
    to trust — computing time from a fixed fps can drift several seconds over a
    long clip, corrupting every downstream timestamp (candidate shot windows,
    VLM subclip cuts). Reading the timestamp back removes the assumption
    entirely and stays correct even if the source is genuinely variable frame rate.
    """
    import cv2  # heavy import kept local so `hoopsight list`/config loading never needs it

    cap = cv2.VideoCapture(str(path))
    frame_idx = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        time_sec = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000
        yield frame_idx, frame, time_sec
        frame_idx += 1
    cap.release()


def cut_clip(
    source: str | Path,
    dest: str | Path,
    start_sec: float | None = None,
    duration_sec: float | None = None,
) -> None:
    """Dev helper for building fixtures: trim (or symlink, if no start/duration
    given) a source game video down to a short clip for fast iteration.

    Not a pipeline stage — the runner works on a full game video directly, one
    run per game. This exists for cutting the small test clips used while
    developing/debugging a stage.
    """
    dest = Path(dest)
    ensure_dir(dest.parent)
    if dest.exists() or dest.is_symlink():
        dest.unlink()

    if start_sec is None or duration_sec is None:
        os.symlink(os.path.abspath(source), dest)
        return

    subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", str(source),
            "-ss", str(start_sec),
            "-t", str(duration_sec),
            "-c:v", "libx264", "-c:a", "aac",
            str(dest),
        ],
        check=True,
    )
