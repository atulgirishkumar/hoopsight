"""Court strategy: manual | fixed_auto | broadcast_auto.

Only `broadcast_auto` is implemented so far — the detector (BODD) finds the
hoop itself every frame, so there's nothing to click, but a panning broadcast
camera means the hoop has no fixed pixel position either. What this stage
produces isn't a homography yet (Phase 2 on ROADMAP.md) — it's the "ball is
near the hoop" threshold `stages/events.py` needs, expressed relative to the
hoop's detected width so it survives the camera zooming in and out.

Ported from the POC's `4_mark_hoop.py`.
"""

from __future__ import annotations

from collections import defaultdict

from core.util import bbox_width, ensure_dir

REQUIRES = ("detections",)
PRODUCES = ("court",)


def run(ctx) -> None:
    court_cfg = ctx.cfg.court
    min_hoop_conf = court_cfg.get("min_hoop_conf", 0.5)

    if ctx.cfg.court_strategy != "broadcast_auto":
        raise NotImplementedError(f"court_strategy={ctx.cfg.court_strategy!r} not implemented yet")

    detections = ctx.load("detections")
    hoops = detections[(detections["class_name"] == "hoop") & (detections["confidence"] >= min_hoop_conf)]

    if hoops.empty:
        raise RuntimeError("no hoop detected anywhere in `detections` — check the detector/conf threshold")

    hoops_by_frame = defaultdict(list)
    for row in hoops.to_dict("records"):
        hoops_by_frame[row["frame"]].append(row)

    widths = sorted(bbox_width(d["bbox"]) for d in hoops.to_dict("records"))
    median_width = widths[len(widths) // 2]

    court = {
        "strategy": ctx.cfg.court_strategy,
        "near_factor": court_cfg.get("near_factor", 1.5),
        "min_near_px": court_cfg.get("min_near_px", 40),
        "min_hoop_conf": min_hoop_conf,
        "frames_with_hoop": len(hoops_by_frame),
        "median_hoop_width_px": round(median_width, 1),
    }
    ctx.save("court", court)

    # One frame with its hoop boxes drawn, so the detection can be eyeballed.
    busiest = max(hoops_by_frame, key=lambda fr: len(hoops_by_frame[fr]))
    _save_hoop_check_image(ctx, busiest, hoops_by_frame[busiest])

    ctx.log.info(
        f"hoop detected in {len(hoops_by_frame)} frames, median width {round(median_width, 1)}px"
    )


def _save_hoop_check_image(ctx, frame_idx: int, hoop_boxes: list[dict]) -> None:
    import cv2

    cap = cv2.VideoCapture(ctx.cfg.video_path)
    cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
    ok, frame = cap.read()
    cap.release()
    if not ok:
        return

    for d in hoop_boxes:
        x1, y1, x2, y2 = [int(v) for v in d["bbox"]]
        cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
        cv2.putText(frame, f"hoop {d['confidence']}", (x1, y1 - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)
    plots_dir = ensure_dir(ctx.media_dir / "plots")
    cv2.imwrite(str(plots_dir / "hoop_check.jpg"), frame)
