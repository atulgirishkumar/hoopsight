"""Human-readable label per team ("white", "purple and gold", whatever a
person would say looking at the jersey), from a single zero-shot VLM query
per team on one clean reference crop — not from pixel-color statistics.

`teams.py`'s own docstring already flags raw pixel color as unreliable for
*clustering*, and naming from it is worse: both a flat average and a
saturation-weighted "dominant pixel" average turned out to be dominated by
skin tone and stadium lighting bleed, not jersey fabric (confirmed against
ground truth — a verified white jersey and a verified blue jersey both named
as warm, skin-toned colors). A vision-language model looking at an actual
crop doesn't have that failure mode, and this repo already pays the cost of
loading one in `describe.py` — reusing it here costs two calls per run, not
one per frame.

Pure rendering aid: "team_A"/"team_B" in `teams.json` stay the pipeline's real
identifiers — box_score, cutups, and report all still key off them unchanged.
This artifact exists only so a human (or a UI) can look up which team_X is
which. Like any artifact, hand-edit `team_labels.json` to override the VLM's
guess — the runner only regenerates it when the file is missing or `--force`
is passed.
"""

from __future__ import annotations

from collections import defaultdict

from core.stages.teams import _low_occlusion_detections
from core.util import bbox_overlap_ratio, ensure_dir

REQUIRES = ("tracks", "teams")
PRODUCES = ("team_labels",)

PROMPT = (
    "What color is this basketball player's jersey? "
    "Answer with one or two words, e.g. 'white' or 'purple and gold'."
)


def _least_occluded_detection(track_id, detections, players_by_frame):
    """The single cleanest frame for this track — lowest max-overlap with any
    other player — for a VLM to name the jersey color from unambiguously."""
    candidates = _low_occlusion_detections(track_id, detections, players_by_frame)
    return min(
        candidates,
        key=lambda d: max(
            (
                bbox_overlap_ratio(d["bbox"], other["bbox"])
                for other in players_by_frame.get(d["frame"], [])
                if other["track_id"] != track_id
            ),
            default=0.0,
        ),
    )


def run(ctx) -> None:
    import cv2
    from mlx_vlm import generate, load
    from mlx_vlm.prompt_utils import apply_chat_template

    tracks = ctx.load("tracks")
    teams = ctx.load("teams")

    player_rows = tracks[tracks["class_name"] == "player"].to_dict("records")
    players_by_frame = defaultdict(list)
    by_track = defaultdict(list)
    for row in player_rows:
        players_by_frame[row["frame"]].append(row)
        by_track[row["track_id"]].append(row)

    tracks_by_team = defaultdict(list)
    for track_id_str, team in teams.items():
        tracks_by_team[team].append(float(track_id_str))

    refs_dir = ensure_dir(ctx.media_dir / "plots")
    cap = cv2.VideoCapture(ctx.cfg.video_path)

    reference_images = {}
    for team, track_ids in tracks_by_team.items():
        # most-detected track for this team — likely a starter, plenty of frames to pick a clean one from
        track_id = max(track_ids, key=lambda t: len(by_track.get(t, [])))
        detection = _least_occluded_detection(track_id, by_track[track_id], players_by_frame)
        cap.set(1, detection["frame"])
        ok, frame = cap.read()
        if not ok:
            continue
        x1, y1, x2, y2 = [int(v) for v in detection["bbox"]]
        crop = frame[y1:y2, x1:x2]
        if crop.size == 0:
            continue
        image_path = refs_dir / f"{team}_reference.jpg"
        cv2.imwrite(str(image_path), crop)
        reference_images[team] = image_path
    cap.release()

    if not reference_images:
        ctx.save("team_labels", {})
        return

    describe_cfg = ctx.cfg.describe
    model_name = describe_cfg.get("model", "mlx-community/Qwen2.5-VL-7B-Instruct-4bit")
    ctx.log.info(f"loading {model_name} for jersey-color naming")
    model, processor = load(model_name)

    team_labels = {}
    for team, image_path in reference_images.items():
        formatted_prompt = apply_chat_template(processor, model.config, PROMPT, num_images=1)
        response = generate(
            model,
            processor,
            prompt=formatted_prompt,
            image=[str(image_path)],
            temperature=0.0,
            max_tokens=12,
        )
        team_labels[team] = response.text.strip()
        ctx.log.info(f"{team} -> {team_labels[team]!r} (reference: {image_path})")

    ctx.save("team_labels", team_labels)
