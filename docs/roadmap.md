# Roadmap

What is extractable from basketball video, ordered by what each capability
*depends on* rather than by how impressive it is.

Already working in the POC: shot-attempt detection, make/miss via VLM, team
split by jersey colour, player identity via jersey-number voting, per-event
trajectory plots.

## Capability catalogue

### A. Box score

| # | Capability | Needs | Cost |
|---|---|---|---|
| A1 | Per-player attempts / makes / points | shooter attribution + persistent ID | low — mostly there |
| A2 | 2PT vs 3PT split, FG%, 3P%, eFG% | court homography | low *after* court |
| A3 | Shot chart (x,y + made/missed) | court homography | low |
| A4 | Rebounds (off/def) | ball possession model | medium |
| A5 | Assists | pass detection + possession chain | medium |
| A6 | Turnovers, steals, blocks | possession model | medium |
| A7 | Minutes played / on-court time | persistent ID | low |
| A8 | Free throws | scoreboard clock or FT-alignment detection | medium |

### B. Possession & pace

| # | Capability | Needs | Cost |
|---|---|---|---|
| B1 | Possession segmentation (who has ball, when it flips) | ball track + player proximity | medium — **unlocks most of A** |
| B2 | Pace, sec/possession, time of possession | B1 | low |
| B3 | Off/def rating (pts per 100) | B1 + A1 | low |
| B4 | Transition vs half-court split | B1 + ball velocity | low |
| B5 | Touches / usage rate per player | B1 | low |

### C. Spatial / tactical — the differentiator

| # | Capability | Needs | Cost |
|---|---|---|---|
| C1 | Zone shot charts, shot quality / expected points | A3 + defender distance | medium |
| C2 | Player heatmaps, occupancy, court coverage | homography | low |
| C3 | Spacing (offensive convex hull area) | homography | low |
| C4 | Defensive matchups (who guards whom) | homography + possession | medium |
| C5 | Screen detection | C4 + trajectory geometry | high |
| C6 | Pick-and-roll detection | C5 | high |
| C7 | Drives, cuts, off-ball movement classification | homography + velocity | medium |
| C8 | Box-out / rebound positioning | homography + A4 | high |

### D. Player skill / physical

| # | Capability | Needs | Cost |
|---|---|---|---|
| D1 | Distance covered, sprints, accel/decel, load | homography + tracking | low — **cheap, coaches love it** |
| D2 | Speed decay across quarters (fatigue proxy) | D1 | low |
| D3 | Shooting form (release angle, elbow, follow-through) | pose estimation | high |
| D4 | Release time / quickness | pose + ball | high |
| D5 | Shot arc / rim entry angle | ball trajectory fit | medium |
| D6 | Jump height, dribble count, handedness | pose | high |

### E. Video products

| # | Capability | Needs | Cost |
|---|---|---|---|
| E1 | Per-event cutups + index JSON | event timeline | **very low — already 90% there** |
| E2 | Per-player cutups ("every #24 possession") | B1 + persistent ID | low |
| E3 | Per-play-type cutups (all corner 3s, all PnR) | C1 / C6 | low after deps |
| E4 | Auto highlight reel (importance-scored) | events + heuristic scoring | low |
| E5 | Telestration overlays burned onto video | homography + tracks | medium |

### F. Narrative (LLM over the JSON)

| # | Capability | Needs | Cost |
|---|---|---|---|
| F1 | Text play-by-play log | events + possession | low |
| F2 | Game recap / coach's notes | all JSON | low |
| F3 | Scouting report (opponent tendencies) | multi-game | low after G1 |
| F4 | Natural-language Q&A over a game | stable JSON schema | low |

### G. Multi-game

| # | Capability | Needs | Cost |
|---|---|---|---|
| G1 | Season aggregation, trend lines | stable JSON + game IDs | low |
| G2 | Lineup / 5-man plus-minus | A7 + B1 | medium |
| G3 | Player percentiles, development tracking | G1 | low |

### H. Cheap inputs that unlock a lot

| # | Capability | Needs | Cost |
|---|---|---|---|
| H1 | Scoreboard OCR — clock, score, quarter, shot clock | OCR on a fixed screen region | **low cost, very high leverage** |
| H2 | Audio: whistle → stoppages, crowd → highlight scoring | audio track | low |
| H3 | Annotation/correction UI → labelled data flywheel | — | medium |

## Three observations that shape the roadmap

**H1 (scoreboard OCR) is the highest-ROI item on this list, and it is not a
stat.** It gives free ground truth (does the computed score match the board?),
automatic quarter and possession boundaries, and stoppage detection — for the
price of OCR on a static rectangle. Promoted from "maybe" to Phase 1.

**B1 (possession) is the keystone.** A4, A5, A6, B2–B5, C4, E2 and F1 all hang
off it. One medium-cost stage converts a shot counter into an analytics
product.

**Court homography is the second keystone**, gating all of C plus D1 and D2.
Fixed-camera-first is the right call — one homography per game instead of the
POC's per-event manual clicking.

## Phasing

| Phase | Ships | Rationale |
|---|---|---|
| **0. Foundation** | runner, schemas, config, CLI, artifact store, CI, fixtures; POC stages ported behind the new contract | nothing else is safe to build on |
| **1. Box score v1** | A1, A7, H1, E1, eval harness | first real deliverable; scoreboard OCR gives ground truth *before* tuning starts |
| **2. Court** | fixed-cam auto homography, A2, A3, C2, C3, D1, D2 | unlocks the whole spatial column |
| **3. Possession** | B1, then A4–A6, B2–B5, E2, F1 | converts stats into analytics |
| **4. Products** | E4, F2, coach report, G1 | packaging, no new CV |
| **5. Tactical** | C1, C4, C5, C6, C7 | the moat; only affordable once 2 and 3 are solid |
| **6. Biomechanics** | D3–D6 (pose backend), G2, G3 | separate model stack, separate value proposition |

## Feature module backlog

| Category | Feature | Depends on stages |
|---|---|---|
| Stats/PBP | `box_score` | detect_track, resolve_players, teams, events, describe |
| Stats/PBP | `shot_stats` | same |
| Stats/PBP | `play_by_play` | events, describe, possession |
| Stats/PBP | `momentum` | play_by_play |
| Spatial | `trajectories` | positions |
| Spatial | `shot_chart` | positions, court |
| Spatial | `spacing` / `heatmaps` | positions |
| Spatial | `matchups` | positions |
| Content | `cutups` | events, describe |
| Content | `highlight_reel` | events, describe |
| Content | `recap` | play_by_play |
| Movement | `player_movement` | positions |
| Scouting | `scouting_report` | possession, positions (multi-run, aggregates across videos — different input shape, flagged as open design question when picked up) |
| Scouting | `team_style` | possession |
