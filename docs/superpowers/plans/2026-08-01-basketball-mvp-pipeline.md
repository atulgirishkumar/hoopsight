# Basketball Stats MVP — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Prove the six-stage pipeline (detect → track → team-assign → flag shots → describe → tally) works end-to-end on a short real clip from `videos/lakers_game.mp4`, producing a small `shots_and_makes.json`.

**Architecture:** Seven small standalone scripts under `pipeline/`, numbered in run order, each reading one file and writing one file. No orchestrator script — run them one at a time and look at what each one produced before moving to the next. That's the point of the MVP: see where the pipeline actually breaks, not assume it works.

**Tech Stack:** Python 3.12, `ultralytics` (YOLO11n, auto-downloaded), `supervision` 0.26.1 (ByteTrack), `opencv-python`, `numpy`, `scikit-learn` (KMeans), `mlx-vlm` (Qwen2.5-VL-7B-Instruct, 4-bit), `ffmpeg` (already installed via Homebrew).

## Global Constraints

- **No automated tests.** Every task's verification step is "run it, then look at the output file / window and confirm it looks right." Do not add pytest, unittest, or assertions — this was explicitly requested.
- **Minimize code.** Smallest number of lines that gets a real signal. No config files, no CLI argument parsing, no classes, no helper abstractions — edit constants at the top of a script directly when you need to change something.
- **Python 3.12**, not the system Python (3.14 is too new for some of these packages).
- `supervision` must be pinned to `0.26.1` — its `ByteTrack` class was removed in `0.30.0`.
- Target hardware is Apple Silicon (M4 Pro, 48GB, no CUDA) — this is why `mlx-vlm` is used for the VLM stage rather than raw PyTorch.
- **No git.** Do not run `git init`, `git add`, or `git commit` anywhere in this plan — no version control at all, local or remote. The video and every intermediate file stay on this machine regardless; the only network traffic in this whole pipeline is one-time model *weight* downloads (YOLO, Qwen2.5-VL) — inbound, not footage going anywhere.
- **One deviation from the written spec, decided during planning:** the spec's MVP table says "off-the-shelf pretrained basketball YOLO checkpoint." This plan uses plain COCO-pretrained YOLO11n instead (ships built into `ultralytics`, zero extra download, well-documented) detecting only `person` and `sports ball`. Reasoning: the only reason to need a basketball-specific detector is to find the hoop automatically — but Task 4 already has a human click the hoop's location once, so an explicit "hoop" detector class isn't needed for v0. This avoids depending on an unverified, low-star community checkpoint of unknown accuracy. Referee/player are not distinguished in the MVP (both are just "person") — known rough edge, not a blocker.

---

## Explain-it-simply glossary (for reference while working through this plan)

- **YOLO** — a model that draws a box around things it recognizes in an image (here: people, and the ball) and says what each box is.
- **Tracking** — giving each detected person a consistent number (ID) across frames, so we know "this is the same guy" from one frame to the next, not a new person each time.
- **k-means clustering** — a way to sort things into groups by similarity with no labels given in advance. Here: sort players into 2 groups by jersey color, without ever telling the computer what "team A" looks like.
- **VLM (vision-language model)** — a model that can watch a short video clip and answer a question about it in plain English (here: Qwen2.5-VL, asked "was this shot made or missed?").
- **JSON / JSONL** — plain text file formats for structured data. JSONL = one JSON object per line (good for a growing list, like one line per detection). You can open either in any text editor.

---

### Task 0: Environment setup

**Files:**
- Create: `pipeline/` directory, `pipeline/data/` directory, `pipeline/requirements.txt`
- Create: `docs/superpowers/plans/` (already exists — this file lives there)

**Interfaces:**
- Produces: an activated Python 3.12 virtual environment at `.venv/`, all required packages installed, `pipeline/data/` ready to receive output files.

- [ ] **Step 1: Create the project structure**

```bash
cd /Users/atul.girishkumar/workspace/learning/ml/EBARD
mkdir -p pipeline/data
```

- [ ] **Step 2: Create `pipeline/requirements.txt`**

```
ultralytics
supervision==0.26.1
opencv-python
numpy
scikit-learn
mlx-vlm
```

- [ ] **Step 3: Create the virtual environment and install**

```bash
uv venv --python 3.12 .venv
source .venv/bin/activate
uv pip install -r pipeline/requirements.txt
```

- [ ] **Step 4: Verify the install**

Run: `python -c "import ultralytics, supervision, cv2, sklearn, mlx_vlm; print('ok')"`
Expected: prints `ok` with no errors.

---

### Task 1: Cut a short test clip

**What this does, in plain terms:** the full game is 7 minutes; testing against the whole thing is slow. This cuts a ~75 second piece containing one clear shot attempt, so every later stage runs in seconds, not minutes, while we're debugging.

**Files:**
- Create: `pipeline/1_cut_clip.py`

**Interfaces:**
- Consumes: `videos/lakers_game.mp4`
- Produces: `pipeline/data/test_clip.mp4`

**This script has two modes, controlled by one constant (`USE_FULL_VIDEO`):** a short test clip (fast, for debugging one shot at a time) or the entire game (slow, for a real end-to-end run). Every later task just reads whatever ends up at `pipeline/data/test_clip.mp4` — nothing downstream changes based on which mode you pick.

- [ ] **Step 1: Watch the source video and pick a moment**

Open `videos/lakers_game.mp4` in QuickTime Player, scrub through it, and note the timestamp (in seconds) of a clear shot attempt — ball goes up toward the hoop, either goes in or doesn't. (Skip this if you're going straight for the full-video mode.)

- [ ] **Step 2: Write `pipeline/1_cut_clip.py`**

```python
import os
import subprocess

SOURCE_VIDEO = "videos/lakers_game.mp4"
OUTPUT_CLIP = "pipeline/data/test_clip.mp4"

USE_FULL_VIDEO = False  # False = short test clip below; True = the entire game (slow, real run)
START_SEC = 60          # only used when USE_FULL_VIDEO is False — the timestamp you found in Step 1
DURATION_SEC = 75       # only used when USE_FULL_VIDEO is False

if os.path.exists(OUTPUT_CLIP) or os.path.islink(OUTPUT_CLIP):
    os.remove(OUTPUT_CLIP)

if USE_FULL_VIDEO:
    os.symlink(os.path.abspath(SOURCE_VIDEO), OUTPUT_CLIP)
    print(f"Linked {OUTPUT_CLIP} -> full video ({SOURCE_VIDEO})")
else:
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", SOURCE_VIDEO,
            "-ss", str(START_SEC),
            "-t", str(DURATION_SEC),
            "-c:v", "libx264", "-c:a", "aac",
            OUTPUT_CLIP,
        ],
        check=True,
    )
    print(f"Wrote {OUTPUT_CLIP} ({DURATION_SEC}s clip starting at {START_SEC}s)")
```

- [ ] **Step 3: Run it**

Run: `python pipeline/1_cut_clip.py`
Expected (short-clip mode): prints `Wrote pipeline/data/test_clip.mp4 (75s clip starting at 60s)`.
Expected (full-video mode): prints `Linked pipeline/data/test_clip.mp4 -> full video (...)` — instant, since it's a link, not a copy.

- [ ] **Step 4: Verify**

Short-clip mode: open `pipeline/data/test_clip.mp4` in QuickTime, confirm it contains the shot attempt you picked. If not, adjust `START_SEC` and re-run.
Full-video mode: confirm `pipeline/data/test_clip.mp4` plays the whole game (it's a link to the original file, so this should just work).

**Heads up if you flip to full-video mode:** Task 2 (detect + track) goes from under a minute to roughly 5-10 minutes, since it now processes ~12,900 frames instead of a couple thousand. Task 6 (the AI shot-outcome check) will also run once per shot attempt found across the whole game — could be 30-80 calls instead of 1, so plan for tens of minutes there too, not seconds.

---

### Task 2: Detect people and the ball, track them across frames

**What this does, in plain terms:** for every frame of the clip, find every person and the ball, draw a box around each, and give each person a consistent ID number so we know it's the same person from one frame to the next.

**Files:**
- Create: `pipeline/2_detect_and_track.py`

**Interfaces:**
- Consumes: `pipeline/data/test_clip.mp4`
- Produces: `pipeline/data/tracks.jsonl` — one JSON object per line:
  `{"frame": int, "time_sec": float, "track_id": int, "class_name": "person"|"sports ball", "bbox": [x1, y1, x2, y2]}`

- [ ] **Step 1: Write `pipeline/2_detect_and_track.py`**

```python
import json

import supervision as sv
from ultralytics import YOLO

CLIP = "pipeline/data/test_clip.mp4"
OUT = "pipeline/data/tracks.jsonl"

model = YOLO("yolo11n.pt")  # auto-downloads (~6MB) on first run
name_to_id = {name: idx for idx, name in model.names.items()}
KEEP_CLASSES = {name_to_id["person"], name_to_id["sports ball"]}

tracker = sv.ByteTrack()
video_info = sv.VideoInfo.from_video_path(CLIP)
fps = video_info.fps

with open(OUT, "w") as f:
    for frame_idx, frame in enumerate(sv.get_video_frames_generator(CLIP)):
        results = model(frame, verbose=False)[0]
        detections = sv.Detections.from_ultralytics(results)
        keep_mask = [c in KEEP_CLASSES for c in detections.class_id]
        detections = detections[keep_mask]
        detections = tracker.update_with_detections(detections)

        for box, class_id, track_id in zip(
            detections.xyxy, detections.class_id, detections.tracker_id
        ):
            f.write(
                json.dumps(
                    {
                        "frame": frame_idx,
                        "time_sec": round(frame_idx / fps, 3),
                        "track_id": int(track_id),
                        "class_name": model.names[int(class_id)],
                        "bbox": [round(float(v), 1) for v in box],
                    }
                )
                + "\n"
            )

print(f"Wrote {OUT}")
```

- [ ] **Step 2: Run it**

Run: `python pipeline/2_detect_and_track.py`
Expected: takes a minute or two for a 75-second clip; prints `Wrote pipeline/data/tracks.jsonl`.

- [ ] **Step 3: Verify by reading the output**

Run: `head -20 pipeline/data/tracks.jsonl` and `wc -l pipeline/data/tracks.jsonl`

Confirm: you see lines with `class_name` values of `"person"` and `"sports ball"`, `track_id` numbers that look like small integers (not thousands of unique IDs — if every single detection has a different `track_id`, tracking isn't working), and `time_sec` increasing across the file.

---

### Task 3: Sort players into two teams by jersey color

**What this does, in plain terms:** looks at each tracked person's shirt color across several frames, averages it, then splits all the players into two groups based on which colors are similar to each other — no labels needed, the computer just finds two natural clusters.

**Files:**
- Create: `pipeline/3_assign_teams.py`

**Interfaces:**
- Consumes: `pipeline/data/tracks.jsonl`, `pipeline/data/test_clip.mp4`
- Produces: `pipeline/data/teams.json` — `{"<track_id>": "team_A"|"team_B", ...}`

- [ ] **Step 1: Write `pipeline/3_assign_teams.py`**

```python
import json
from collections import defaultdict

import cv2
import numpy as np
from sklearn.cluster import KMeans

CLIP = "pipeline/data/test_clip.mp4"
TRACKS = "pipeline/data/tracks.jsonl"
OUT = "pipeline/data/teams.json"
SAMPLES_PER_TRACK = 8

by_track = defaultdict(list)
with open(TRACKS) as f:
    for line in f:
        d = json.loads(line)
        if d["class_name"] == "person":
            by_track[d["track_id"]].append(d)

cap = cv2.VideoCapture(CLIP)


def average_jersey_color(detections):
    step = max(1, len(detections) // SAMPLES_PER_TRACK)
    colors = []
    for d in detections[::step]:
        cap.set(cv2.CAP_PROP_POS_FRAMES, d["frame"])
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


track_ids, features = [], []
for track_id, detections in by_track.items():
    color = average_jersey_color(detections)
    if color is not None:
        track_ids.append(track_id)
        features.append(color)

cap.release()

kmeans = KMeans(n_clusters=2, n_init=10, random_state=0).fit(features)
teams = {
    str(track_id): f"team_{'A' if label == 0 else 'B'}"
    for track_id, label in zip(track_ids, kmeans.labels_)
}

with open(OUT, "w") as f:
    json.dump(teams, f, indent=2)

print(f"Wrote {OUT}")
```

- [ ] **Step 2: Run it**

Run: `python pipeline/3_assign_teams.py`
Expected: prints `Wrote pipeline/data/teams.json`.

- [ ] **Step 3: Verify by reading the output**

Run: `cat pipeline/data/teams.json`

Confirm: roughly half the track IDs are `team_A` and half `team_B` (not e.g. 19 vs 1 — that would mean the clustering collapsed onto one group). This won't be perfect (referees aren't excluded in the MVP) — the check here is "does this look like two roughly-even groups," not "is it perfectly correct."

---

### Task 4: Mark the hoop's location

**What this does, in plain terms:** shows you one frame from the clip and lets you click on the hoop once. We use that position later to tell "ball near the hoop" (candidate shot) from "ball just being passed around."

**Files:**
- Create: `pipeline/4_mark_hoop.py`

**Interfaces:**
- Consumes: `pipeline/data/test_clip.mp4`
- Produces: `pipeline/data/hoop.json` — `{"x": int, "y": int, "radius": int}`

- [ ] **Step 1: Write `pipeline/4_mark_hoop.py`**

```python
import json

import cv2

CLIP = "pipeline/data/test_clip.mp4"
OUT = "pipeline/data/hoop.json"
FRAME_TO_SHOW = 30  # pick a frame where the hoop is clearly visible; adjust if needed
RADIUS = 40  # pixels the ball must come within to count as "near the hoop"

clicked = {}


def on_click(event, x, y, flags, param):
    if event == cv2.EVENT_LBUTTONDOWN:
        clicked["x"], clicked["y"] = x, y
        print(f"Marked hoop at ({x}, {y}) — press any key in the image window to confirm")


cap = cv2.VideoCapture(CLIP)
cap.set(cv2.CAP_PROP_POS_FRAMES, FRAME_TO_SHOW)
ok, frame = cap.read()
cap.release()
if not ok:
    raise RuntimeError(f"Could not read frame {FRAME_TO_SHOW} from {CLIP}")

window = "Click the hoop, then press any key"
cv2.namedWindow(window)
cv2.setMouseCallback(window, on_click)
cv2.imshow(window, frame)
cv2.waitKey(0)
cv2.destroyAllWindows()

if "x" not in clicked:
    raise RuntimeError("No click registered — run again and click on the hoop before pressing a key")

with open(OUT, "w") as f:
    json.dump({"x": clicked["x"], "y": clicked["y"], "radius": RADIUS}, f, indent=2)

print(f"Wrote {OUT}: {clicked}")
```

- [ ] **Step 2: Run it and click**

Run: `python pipeline/4_mark_hoop.py`
A window pops up showing one frame. Click directly on the hoop/rim, then press any key.
Expected: prints `Wrote pipeline/data/hoop.json: {...}`.

If the hoop isn't visible in frame 30 (e.g. camera was panned away), change `FRAME_TO_SHOW` to a different frame number and re-run.

- [ ] **Step 3: Verify**

Run: `cat pipeline/data/hoop.json` — confirm `x`/`y` are plausible pixel coordinates within an 848×480 frame (not 0 or negative).

---

### Task 5: Flag candidate shot attempts

**What this does, in plain terms:** plain arithmetic, no AI — look at where the ball is in every frame, find moments where it comes close to the hoop, and treat each such moment as "maybe a shot happened here." Also guess which player took the shot: whoever was standing closest to the ball right before it got near the hoop.

**Files:**
- Create: `pipeline/5_find_shots.py`

**Interfaces:**
- Consumes: `pipeline/data/tracks.jsonl`, `pipeline/data/hoop.json`
- Produces: `pipeline/data/candidate_events.json` — list of `{"start_sec": float, "end_sec": float, "shooter_track_id": int|null}`

- [ ] **Step 1: Write `pipeline/5_find_shots.py`**

```python
import json
import math
from collections import defaultdict

TRACKS = "pipeline/data/tracks.jsonl"
HOOP = "pipeline/data/hoop.json"
OUT = "pipeline/data/candidate_events.json"

GAP_TOLERANCE_SEC = 2.0  # merge "near hoop" moments closer together than this
PAD_SEC = 1.5  # extra context before/after each window, for the VLM to see the whole shot

with open(HOOP) as f:
    hoop = json.load(f)

balls_by_frame = {}
people_by_frame = defaultdict(list)
with open(TRACKS) as f:
    for line in f:
        d = json.loads(line)
        cx = (d["bbox"][0] + d["bbox"][2]) / 2
        cy = (d["bbox"][1] + d["bbox"][3]) / 2
        if d["class_name"] == "sports ball":
            balls_by_frame[d["frame"]] = {"time_sec": d["time_sec"], "x": cx, "y": cy}
        elif d["class_name"] == "person":
            people_by_frame[d["frame"]].append({"track_id": d["track_id"], "x": cx, "y": cy})


def distance(x1, y1, x2, y2):
    return math.hypot(x1 - x2, y1 - y2)


near_frames = sorted(
    frame
    for frame, ball in balls_by_frame.items()
    if distance(ball["x"], ball["y"], hoop["x"], hoop["y"]) <= hoop["radius"]
)

windows = []
for frame in near_frames:
    time_sec = balls_by_frame[frame]["time_sec"]
    if windows and time_sec - windows[-1]["end_sec"] <= GAP_TOLERANCE_SEC:
        windows[-1]["end_sec"] = time_sec
        windows[-1]["first_frame"] = min(windows[-1]["first_frame"], frame)
    else:
        windows.append({"start_sec": time_sec, "end_sec": time_sec, "first_frame": frame})


def nearest_player_track(frame):
    ball = balls_by_frame[frame]
    candidates = people_by_frame.get(frame, [])
    if not candidates:
        return None
    return min(candidates, key=lambda p: distance(p["x"], p["y"], ball["x"], ball["y"]))["track_id"]


events = [
    {
        "start_sec": max(0, w["start_sec"] - PAD_SEC),
        "end_sec": w["end_sec"] + PAD_SEC,
        "shooter_track_id": nearest_player_track(w["first_frame"]),
    }
    for w in windows
]

with open(OUT, "w") as f:
    json.dump(events, f, indent=2)

print(f"Found {len(events)} candidate shot attempt(s), wrote {OUT}")
```

- [ ] **Step 2: Run it**

Run: `python pipeline/5_find_shots.py`
Expected: prints `Found N candidate shot attempt(s)...` where N is at least 1 (you picked a clip with a shot attempt in Task 1).

- [ ] **Step 3: Verify**

Run: `cat pipeline/data/candidate_events.json`

Confirm at least one window's `start_sec`/`end_sec` roughly matches when you saw the shot happen in Task 1's Step 1. If N is 0, the hoop click (Task 4) or `RADIUS` may be off — try re-running Task 4 with a larger `RADIUS`.

---

### Task 6: Ask the AI whether each shot went in

**What this does, in plain terms:** for each flagged moment, cut just that few seconds out of the clip and show it to Qwen2.5-VL — an AI that can watch a short video and answer a question about it in plain English. We ask it one simple question: did the shot go in?

**Files:**
- Create: `pipeline/6_describe_events.py`

**Interfaces:**
- Consumes: `pipeline/data/test_clip.mp4`, `pipeline/data/candidate_events.json`
- Produces: `pipeline/data/events.json` — same list as `candidate_events.json`, each with an added `"result": "made"|"missed"|"unclear"`
- Side effect: writes `pipeline/data/event_<i>.mp4` subclips

- [ ] **Step 1: Write `pipeline/6_describe_events.py`**

```python
import json
import subprocess

from mlx_vlm import generate, load
from mlx_vlm.prompt_utils import apply_chat_template

CLIP = "pipeline/data/test_clip.mp4"
CANDIDATES = "pipeline/data/candidate_events.json"
OUT = "pipeline/data/events.json"
MODEL_NAME = "mlx-community/Qwen2.5-VL-7B-Instruct-4bit"

PROMPT = (
    "Watch this basketball clip. A player attempts a shot. "
    "Did the shot go in? Answer with exactly one word: MADE, MISSED, or UNCLEAR."
)

with open(CANDIDATES) as f:
    candidates = json.load(f)

print("Loading Qwen2.5-VL — first run downloads ~5GB, then it's cached locally...")
model, processor = load(MODEL_NAME)

events = []
for i, event in enumerate(candidates):
    subclip_path = f"pipeline/data/event_{i}.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", CLIP,
            "-ss", str(event["start_sec"]),
            "-to", str(event["end_sec"]),
            "-c:v", "libx264", "-c:a", "aac",
            subclip_path,
        ],
        check=True,
        capture_output=True,
    )

    formatted_prompt = apply_chat_template(
        processor, model.config, PROMPT, video=[subclip_path], fps=2.0
    )
    response = generate(
        model,
        processor,
        prompt=formatted_prompt,
        video=[subclip_path],
        fps=2.0,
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
    print(f"Event {i}: {event['start_sec']:.1f}s-{event['end_sec']:.1f}s -> {result} (raw: {text!r})")

with open(OUT, "w") as f:
    json.dump(events, f, indent=2)

print(f"Wrote {OUT}")
```

- [ ] **Step 2: Run it**

Run: `python pipeline/6_describe_events.py`
Expected: first run downloads the model (~5GB, several minutes depending on connection); after that, each event takes roughly 5-15 seconds. Prints one line per event with its result.

- [ ] **Step 3: Verify**

For each event printed, watch the corresponding `pipeline/data/event_<i>.mp4` and confirm the `result` matches what you actually see.

---

### Task 7: Tally the final stats

**What this does, in plain terms:** combines "which team was near the ball" (Task 3) with "was the shot made" (Task 6) into the final answer: how many shots each team attempted, and how many went in.

**Files:**
- Create: `pipeline/7_make_stats.py`

**Interfaces:**
- Consumes: `pipeline/data/events.json`, `pipeline/data/teams.json`
- Produces: `pipeline/data/shots_and_makes.json` — `{"team_A": {"attempts": int, "makes": int}, "team_B": {...}, "unassigned": {...}}`

- [ ] **Step 1: Write `pipeline/7_make_stats.py`**

```python
import json

EVENTS = "pipeline/data/events.json"
TEAMS = "pipeline/data/teams.json"
OUT = "pipeline/data/shots_and_makes.json"

with open(EVENTS) as f:
    events = json.load(f)
with open(TEAMS) as f:
    teams = json.load(f)

stats = {
    "team_A": {"attempts": 0, "makes": 0},
    "team_B": {"attempts": 0, "makes": 0},
    "unassigned": {"attempts": 0, "makes": 0},
}

for event in events:
    track_id = event["shooter_track_id"]
    team = teams.get(str(track_id), "unassigned") if track_id is not None else "unassigned"
    stats[team]["attempts"] += 1
    if event["result"] == "made":
        stats[team]["makes"] += 1

with open(OUT, "w") as f:
    json.dump(stats, f, indent=2)

print(json.dumps(stats, indent=2))
```

- [ ] **Step 2: Run it**

Run: `python pipeline/7_make_stats.py`
Expected: prints the final stats as JSON, e.g. `{"team_A": {"attempts": 1, "makes": 1}, "team_B": {"attempts": 0, "makes": 0}, "unassigned": {...}}`.

- [ ] **Step 3: Verify — this is the real test of the whole MVP**

Compare `pipeline/data/shots_and_makes.json` against what you actually saw when you watched the clip in Task 1. Does the attempt count match? Does the make/miss match? Is it attributed to the right team?

If yes: the six-stage pipeline shape works end-to-end. If no: you now know exactly which stage's intermediate file (`tracks.jsonl`, `teams.json`, `hoop.json`, `candidate_events.json`, `events.json`) disagrees with reality, which tells you exactly what to fix next — per the design spec's upgrade path.
