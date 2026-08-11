# Agent Workflow Skills — Design

## Goal

Turn a one-line requirement into working hoopsight code with the human only
validating, never coding. Two repo-local skills carry it:

`1-liner → /spec → [you approve spec] → /build → [you approve plan] → code → [you approve output]`

The human is not expected to know ML or computer vision. The agent picks the
technique and must show a checkable fact for every choice.

## Non-goals

- Not reusable outside hoopsight. Repo-local on purpose — the skills hardcode
  this repo's stage contract, `models.yaml` seam, and `configs/` layout.
- Not a replacement for superpowers. `/spec` and `/build` delegate the generic
  interview and plan-execution mechanics to it.
- No automated tests generated, ever. Validation is running the node and
  looking at the artifact.

## Layout

```
.claude/skills/
├── spec/
│   ├── SKILL.md       # 1-liner → validated spec
│   └── bakeoff.md     # loaded only when a comparison is actually needed
└── build/
    └── SKILL.md       # spec → plan → code → handoff
```

Delegation: `/spec` → `superpowers:brainstorming`. `/build` →
`superpowers:writing-plans`, then `superpowers:executing-plans`, then
`superpowers:verification-before-completion`.

## Flow and gates

| Phase | Skill | Output | Gate |
|---|---|---|---|
| 1 | `/spec` | Requirement interview — one question at a time | — |
| 2 | `/spec` | Option scouting per technical decision | soft: approve a search or a bake-off |
| 3 | `/spec` | `docs/superpowers/specs/YYYY-MM-DD-<topic>-design.md` | **★ you approve the spec** |
| 4 | `/build` | `docs/superpowers/plans/<topic>.md` | **★ you approve the plan** |
| 5 | `/build` | Code, task by task | — |
| 6 | `/build` | Self-validation report | **★ you approve the real output** |

---

# `/spec`

## Question discipline

Questions probe **what**, never **which model**:

- What should the output look like, and who reads it?
- On what footage, and which `configs/` profile?
- How good is good enough?
- What is explicitly out of scope?
- Which existing node or artifact does this touch?

Two allowed exceptions, because they source evidence rather than delegate the
decision: asking you to find evidence the agent cannot reach, and asking you to
approve a bake-off.

## Evidence protocol

Three accepted evidence types. Each is tagged in the spec.

| Tag | Type | Example |
|---|---|---|
| `[memory]` | Recalled fact | "YOLO11n ships inside `ultralytics`, COCO-pretrained, ~2.6M params" |
| `[link]` | Web-sourced | claim + URL + date |
| `[measured]` | Bake-off | result on a clip of your footage |

A recalled fact must be **specific and checkable** — a name, version, number, or
date someone could go verify. *"DINOv3 is better for this"* fails.
*"DINOv3 is Meta's self-supervised image encoder, successor to DINOv2"* passes.

**Banned unless a checkable fact follows:** state of the art, industry standard,
widely used, better, more accurate, the go-to. Either a fact, or rewrite it as an
admitted guess.

**Search is opt-in.** The agent proposes it in one line and waits:

> "I'd pick X from memory. Y may have overtaken it since ~May 2026 — search to
> confirm, or go with X?"

It proposes a search when the decision hinges on what is newest, when its recall
of a number is fuzzy, or when two candidates are close.

## Confidence drives the next action

| Confidence | Means | Required action |
|---|---|---|
| High | Dated, checkable numbers on a comparable task (occlusion-heavy team sport, broadcast video), or the only maintained option | Write it in, proceed |
| Medium | Indirect — different sport or dataset, or adoption and maintenance signals with no head-to-head numbers | Write it in **plus** one line: "what would change this" |
| Low | Analogy, no numbers, or the field is immature | Pick one: propose a bake-off / ask you to source it / write it in as a RISK with a named fallback |

Cannot verify at all → say *"I could not verify this; here is what I'd need"* and
tag the item `UNVERIFIED`. Never a confident-sounding guess.

## Translation rules

- Glossary is mandatory. No jargon defining jargon.
- Every number lands with its meaning attached:
  `83.2 vs 76.9 HOTA — holds a player's ID through occlusion ~8% more often`.
- Each "why" must pass: would this make sense to someone who has never heard of
  the rejected alternative?

## hoopsight conventions the skill injects

- A capability is **a node named after the artifact it produces**. Classify it:
  `stage` (touches pixels or models) or `feature` (arithmetic over artifacts).
- Spec states `REQUIRES` / `PRODUCES`, artifact format (Parquet per-frame, JSON if
  a human reads it), and all three registration points: `NODES` in
  `core/runner.py`, `schemas.ARTIFACT_FORMATS`, and the dataclass in
  `core/schemas.py`.
- **This repo never trains models.** A model choice is a request to
  `hoopsight-models` plus a pinned `models.yaml` entry
  (`{task}-{domain}-v{n}`, SHA-256). Missing weights are an external dependency
  named in the spec, not something to discover mid-build.
- Tuning knobs go in `configs/`, per profile. The spec names the profile and the
  footage it was validated against.
- The spec names which `docs/roadmap.md` capability it delivers (A1, B4, C7…), or
  declares itself new.

## Spec document shape

Goal · Non-goals · **Decisions table** · Where it lands in the DAG · New artifacts
and schemas · Model dependencies · Config knobs · Explicitly deferred · Open risks
and `UNVERIFIED` items · Glossary · How you'll validate it.

Decisions table columns:

`# | Decision | Choice | Rejected | Why (plain English) | Evidence | Confidence`

Footer line: *recalled facts are as of ~May 2026.*

## Style budget (spec and plan both)

- Tables and bullets first. Prose only when a table cannot carry it.
- Any "why" ≤ 2 sentences. No section over ~120 words.
- Whole spec ≈ one page plus tables. Doesn't fit → scope is too big, split it.
- Glossary: one line each, ≤ 15 words.
- Banned: background sections, motivation essays, restating the request back,
  "it's worth noting", hedging.

---

# `/build`

Takes a spec path. Given none, it picks the newest file in
`docs/superpowers/specs/` and names it before starting.

| Phase | What happens |
|---|---|
| 1. Plan | `docs/superpowers/plans/<topic>.md`, same style budget. One task = one file + one thing to run + one thing you should see. Then **stop** for approval. |
| 2. Execute | Task by task. No pytest, no unittest, no assertions, no test files. Per-task verification is: run the node, load the artifact, **report what it actually saw** — row counts, a sample row, a rendered frame. Never "done, works". |
| 3. Handoff | Table: node · command run · artifact · rows/size · what it looked like · anything suspicious. Plus the exact command for you to see it yourself. |

## Failure modes

| Situation | Behavior |
|---|---|
| Spec turns out wrong mid-build | **Stop.** Report the conflict, propose the smallest amendment, wait. Never silently redesign — you own the spec. |
| A `Low`-confidence choice fails in practice | Use the fallback the spec named. Report it. Don't invent a third option. |
| Required weights not in `models.yaml` | Build blocks. That is the external dependency `/spec` flagged — no silent substitution. |
| Bake-off code | Lives in `bakeoffs/<date>-<topic>/`, never imported by `core/`. Results table pasted into the spec. Directory kept — re-runnable when a new model appears. |

---

## Open items

- **No git in this repo.** Specs and plans are written to disk but not committed,
  so there is no revision history and no undo if a build goes sideways. Accepted
  for now; `git init` is a separate decision.

## Glossary

- **Skill** — a `SKILL.md` file the agent loads to follow a fixed procedure; also
  callable as `/name`.
- **superpowers** — the installed plugin providing generic brainstorming,
  planning, and plan-execution skills.
- **Gate** — a hard stop where the agent waits for your approval.
- **Bake-off** — throwaway code that runs two candidate models on your own clip so
  the choice is measured, not argued.
- **Node** — one step in hoopsight's pipeline graph, named after what it produces.
- **HOTA** — a tracking score; higher means fewer identity mix-ups.

## How you'll validate this design

Run `/spec` on one real one-liner from `docs/roadmap.md` — for example
*"add distance covered per player" (D1)*. It works if:

1. Every question it asks is about the requirement, none about which model.
2. The decisions table has no unsourced comparative claims.
3. You can read the spec end to end and understand each choice without looking
   anything up.
4. It fits on roughly one page.
