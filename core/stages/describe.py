"""For each candidate shot window, cut that slice of the game video and ask a
vision-language model one question: did the shot go in? Confirms + labels
what stages/events.py only flagged heuristically.

Ported from the POC's `6_describe_events.py`. Subclips are kept under
`media/clips/` so a made/missed call can always be eyeballed against the
actual footage, not just trusted blind.
"""

from __future__ import annotations

import subprocess

from core.util import ensure_dir

REQUIRES = ("candidate_events",)
PRODUCES = ("events",)


def run(ctx) -> None:
    from mlx_vlm import generate, load
    from mlx_vlm.prompt_utils import apply_chat_template

    describe_cfg = ctx.cfg.describe
    model_name = describe_cfg.get("model", "mlx-community/Qwen2.5-VL-7B-Instruct-4bit")
    prompt = describe_cfg["prompt"]
    fps = describe_cfg.get("fps", 2.0)

    candidates = ctx.load("candidate_events")
    clips_dir = ensure_dir(ctx.media_dir / "clips")

    ctx.log.info(f"loading {model_name} — first run downloads several GB, then it's cached locally")
    model, processor = load(model_name)

    events = []
    for i, event in enumerate(candidates):
        subclip_path = clips_dir / f"event_{i}.mp4"
        subprocess.run(
            [
                "ffmpeg", "-y",
                "-i", ctx.cfg.video_path,
                "-ss", str(event["start_sec"]),
                "-to", str(event["end_sec"]),
                "-c:v", "libx264", "-c:a", "aac",
                str(subclip_path),
            ],
            check=True,
            capture_output=True,
        )

        formatted_prompt = apply_chat_template(processor, model.config, prompt, video=[str(subclip_path)], fps=fps)
        response = generate(
            model,
            processor,
            prompt=formatted_prompt,
            video=[str(subclip_path)],
            fps=fps,
            temperature=0.0,
            max_tokens=10,
        )

        text = response.text.strip().upper()
        if "MADE" in text:
            result = "made"
        elif "MISS" in text:
            result = "missed"
        else:
            result = "unclear"

        events.append({**event, "result": result})
        ctx.log.info(f"event {i}: {event['start_sec']:.1f}s-{event['end_sec']:.1f}s -> {result} (raw: {text!r})")

    ctx.save("events", events)
