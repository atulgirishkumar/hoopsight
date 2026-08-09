# Basketball Stats + Play-by-Play Pipeline — Design

## Goal

Take a raw broadcast-style basketball video (starting point: `videos/lakers_game.mp4`, 848x480, 7m10s) and produce two coach-facing artifacts:

- `stats.json` — team-level box score (shots, makes, rebounds, turnovers, etc.)
- `play_by_play.json` — ordered list of events with timestamps and descriptions

This is new work. Nothing in this repository turns a video into stats — E-BARD is a benchmark of isolated computer-vision sub-tasks (detection, jersey OCR, team-colour classification, per-clip action captioning) measured against pre-cut, pre-labeled clips. The pipeline built here is new code living in a new `pipeline/` directory; it does not modify or depend on the existing benchmark code, and is free to use better/newer tools than whatever happens to already be vendored in this repo.

## Why per-player identity is out of scope

E-BARD's own published numbers (`action_recognition/metrics/run_output.txt`) show that even the best-performing model gets the correct player only ~12-36% of the time (jersey number is small, blurry, and often occluded in broadcast footage), while team colour and shot outcome (made/miss) are both reliable (~78-91%). Given this, the pipeline reports **team-level stats**, not "player #7 scored." Player *tracking* (a consistent anonymous ID per person on court) is still in scope and useful — it's the mechanism that makes team assignment and event detection possible — it just never resolves to a jersey number or name.

## Why segmentation is the hard, invented part

BARD/E-BARD's clips are named by NBA play-by-play event index (`256.mp4`, `366.mp4`) — they were cut using the league's official game log as ground truth, so every clip already contains exactly one play. Nothing in the published work finds play boundaries in continuous footage. This pipeline invents that step (Stage 4 below) instead of assuming it away.

## Target architecture (v1 — where we're heading)

Six stages, each stage reads one file and writes one file, so any intermediate result can be inspected directly — no black boxes.

```
video.mp4
      │
[1] DETECT   YOLO26n — ball / hoop / player / referee, every frame
             → detections.jsonl
      │
[2] TRACK    OccluBoost (BoxMOT) — persistent ID per player across occlusion & camera pans
             → tracks.jsonl
      │
[3] TEAM     DINOv3 embedding of each player crop → UMAP → k-means(2) → team A / team B
             (referees excluded at the detector-class level, never a 3rd cluster)
             → tracks.jsonl, team-tagged
      │
[4] FLAG     rule-based logic over ball+player+hoop positions across time:
             ball arcs toward hoop        → candidate shot
             possession flips             → candidate turnover/steal
             cluster forms under hoop     → candidate rebound
             → candidate_events.json
      │
[5] DESCRIBE Qwen3-VL (8B dev / 30B-A3B prod), fed only the flagged windows
             confirms + describes: event type, made/miss, which team
             → described_events.json
      │
[6] SCORE    automatic, confidence-gated court calibration (no manual clicking) → 2PT/3PT split
             + running score, possession count, shot chart
             → stats.json + play_by_play.json
```

### Stage decisions and rationale

| Stage | Choice | Rationale |
|---|---|---|
| Detect | YOLO26n, weights selected empirically | Latest Ultralytics release; nano size runs comfortably on Apple Silicon via CoreML export (avoids known PyTorch-MPS detection-inference bugs). Weight source (pretrained basketball checkpoint vs. fine-tuned) chosen by testing candidates against real footage, not assumed from this repo's dataset. |
| Track | OccluBoost (BoxMOT) | Currently tops SportsMOT (83.2 HOTA vs. BoT-SORT's 76.9) — the most relevant available benchmark for this problem (occlusion-heavy team sports). Requires the separate BoxMOT package rather than `supervision`'s built-in (and now-deprecated) ByteTrack. |
| Team | DINOv3 embedding → UMAP → k-means(2) | Matches the architecture Roboflow's own sports-analytics tooling ships (SigLIP → UMAP → k-means), upgraded to Meta's newer self-supervised encoder for stronger fine-grained discrimination. Fully automatic, no manual colour-name prompts. Referees excluded via detector class, never clustered. |
| Flag | Custom rule-based logic | No existing tool solves "find play boundaries in continuous footage" — this is genuinely new code, built on top of stage 1-3 output. |
| Describe | Qwen3-VL, 8B (dev) / 30B-A3B (prod) | Latest Qwen VL generation; run via MLX-VLM. Native `--video` support in MLX-VLM doesn't yet cover Qwen3-VL, so frames are extracted (`ffmpeg`) and passed as a timestamped multi-image sequence instead — confirmed-working per research, but custom glue code we validate ourselves. |
| Score | Automatic hybrid calibration, confidence-gated (no manual clicking) | No single trustworthy automatic basketball court model exists (checked broadly across GitHub/HuggingFace/Roboflow — the field is immature, unlike soccer, which has a mature research benchmark for this exact problem). Instead: classical Hough-line + ellipse-fit detection (for the curved 3PT arc) against the known NBA/FIBA court template, cross-checked against an existing basketball court-keypoint model (YOLO11-pose based) when lines are occluded. A reprojection-error confidence score gates acceptance — both methods must agree before a calibration is trusted. Recalibrate once per detected camera-angle/shot cluster (reusing the scene-cut detection already needed for pan handling), not every frame. **Honest limitation:** this is not as reliable as a human clicking known points once — expect real per-frame failures. Frames/events where confidence is too low are reported as "shot attempt, zone unknown" rather than a guessed 2PT/3PT call. This trades some completeness for avoiding a wrong call. |

### Explicitly deferred (not "missing," a decision)

- **Pose estimation** — every research source agreed it doesn't answer "who," "what object," or "made/missed"; it only refines motion-style distinctions (shot vs. pass). Adding it means a second heavy model before the first is proven. Revisit once the core loop works, using latest pose tech at that time (e.g. YOLO-pose), not OpenPose.
- **Full automatic court-line detection** — immature field-wide, not just absent here. Manual calibration is the pragmatic substitute.
- **Per-player jersey number / name resolution** — see "Why per-player identity is out of scope" above.

## Minimal MVP (v0 — build this first)

The target architecture above is the destination, not the starting point. The MVP proves the six-stage *shape* works end-to-end on real footage, using the cheapest viable option per stage, before investing in any stage's fanciest version. Whatever breaks first tells us which upgrade from the table above to spend effort on next — evidence-driven, not guessed.

| Stage | MVP choice | Deliberate simplification |
|---|---|---|
| Detect | Off-the-shelf pretrained basketball YOLO checkpoint (HuggingFace) | Zero training/fine-tuning. |
| Track | ByteTrack (`sv.ByteTrack()`) | One line; already proven to run in this exact repo (`jnr/src/utils/stub_all.py`). Known weakness (ID loss across camera pans) accepted for now. |
| Team | Raw jersey-colour k-means(2) on crop pixels | No model download, runs in milliseconds. |
| Flag | Shot attempts only (ball trajectory enters a hoop region marked by one manual click on a representative frame) | Rebounds/turnovers/steals need tracking robustness not yet proven; prove the best-grounded event type first. |
| Describe | Qwen2.5-VL-7B via MLX-VLM's built-in `--video` support | No custom frame-extraction glue needed — this model/runtime pair handles video natively today. |
| Score | Shot attempts + makes, per team | No court calibration, no 2PT/3PT split, no full play-by-play yet. |

**Test input:** a ~60-90 second clip cut from `videos/lakers_game.mp4` containing at least one clear shot attempt (not the full 7 minutes) — fast iteration loop over a long one.

**Output:** a minimal `shots_and_makes.json` (shot attempts + makes per team). Full `stats.json` / `play_by_play.json` schemas come once stages 4-5 are proven trustworthy.

**Success criteria for this MVP:** the pipeline runs start-to-finish without manual intervention (beyond the one-time clip selection), and produces at least one correctly-identified shot attempt with correct team and correct make/miss call on the test clip. Failure is informative here, not just success — whichever stage's output looks wrong on inspection becomes the next thing fixed.

## Upgrade path (v0 → v1)

Each MVP shortcut maps to a specific upgrade, triggered by evidence from running it:

- Team clustering misassigns players → swap in DINOv3 embeddings (Stage 3 target)
- Tracker loses/swaps IDs across camera pans → swap in OccluBoost (Stage 2 target)
- VLM descriptions are unreliable or miss detail → move to Qwen3-VL (Stage 5 target)
- Shot-detection heuristic misses or over-fires → refine the ball-trajectory rule (Stage 4)
- Once the above are solid → add rebounds/turnovers/steals/fouls/violations (full 9-action vocabulary), add 2PT/3PT split (Stage 6 court calibration), expand to full `play_by_play.json`

## Known risks (target architecture only — not blocking the MVP)

- **BoxMOT (OccluBoost) macOS install** — unverified; tracking logic itself is lightweight, but MOT repos sometimes hide CUDA-only dependencies. Smoke-test before committing. Fallback: BoT-SORT via the `trackers` package (confirmed clean, `supervision`-native).
- **Qwen3-VL video input glue** — MLX-VLM supports Qwen3-VL for multi-image input today, not a one-line `--video` flag; the frame-extraction-and-timestamp approach is custom code to validate, not an off-the-shelf path.
- **YOLO26 maturity** — released Jan 2026; fewer community-reported issues fixed yet than YOLO11. Fallback: YOLO11n.
- **Automatic court calibration reliability** — unlike the other risks above, this isn't a "verify before use" item, it's a standing limitation: no basketball court model/method checked is reliable enough to trust blindly, even in the hybrid confidence-gated form. Expect real per-frame failures; the design compensates by excluding low-confidence frames from 2PT/3PT scoring rather than guessing, but this means some shot attempts will report without a zone. This is a genuine completeness/reliability trade-off accepted in exchange for removing manual calibration, not a solved problem.

**Resolved:** DINOv3's license was checked directly (Meta's custom research license, not Apache/MIT) — it permits commercial use, requires attribution, and excludes a few inapplicable edge cases (military/nuclear/export-controlled use). No blocker for this project.

## Out of scope (both v0 and v1)

- Per-player name/jersey-number attribution
- Automatic (non-manual) court-line detection
- Pose estimation
- Audio (e.g., whistle detection for fouls)
- Any modification to the existing E-BARD benchmark code/data

## File layout

New work lives entirely under a new `pipeline/` directory at the repo root, independent of the existing E-BARD module folders (`detection/`, `jnr/`, `team_attribution/`, etc.), which remain untouched reference material.
