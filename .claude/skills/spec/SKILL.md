---
name: spec
description: Use when the user gives a one-line requirement, feature idea, or roadmap capability for hoopsight and no approved spec exists for it yet.
---

# Spec

Turn a one-liner into a spec the user can approve **without knowing ML or
computer vision**. Every technical choice carries a checkable fact.

**REQUIRED SUB-SKILL:** Use superpowers:brainstorming for the interview
mechanics. This skill overrides it on three points: questions cover requirements
only, technique choices need evidence, and the spec obeys the style budget.

Ends at a hard gate — the user approves the spec before any code exists.

## Phase 1 — Interview the requirement

One question at a time. Ask about **what**, never **which model**:

- What should the output look like, and who reads it?
- Which footage, which `configs/` profile?
- How good is good enough?
- What is explicitly out of scope?
- Which existing node or artifact does this touch?

**Never ask the user to pick a technique.** "YOLO or DINOv3?" is your homework.
They do not know ML — asking hands them a decision they cannot make.

Two questions stay allowed, because they source evidence rather than delegate the
decision:

- "I could not verify X — can you find it?"
- "Want me to search, or run a bake-off?"

## Phase 2 — Decide each technique

At least two real alternatives per decision. Tag every claim:

| Tag | Source | Example |
|---|---|---|
| `[memory]` | Recalled fact | "YOLO11n ships inside `ultralytics`, COCO-pretrained, ~2.6M params" |
| `[link]` | Web-sourced | claim + URL + date |
| `[measured]` | Bake-off | result on the user's own clip |

Answering from memory is fine. The bar is **specific and checkable** — a name,
version, number, or date someone could go verify. *"DINOv3 is better for this"*
fails. *"DINOv3 is Meta's self-supervised image encoder, successor to DINOv2"*
passes.

**Banned unless a checkable fact follows:** state of the art, industry standard,
widely used, better, more accurate, the go-to. Either a fact, or rewrite it as an
admitted guess.

**Search is opt-in.** Propose it in one line and wait:

> "I'd pick X from memory. Y may have overtaken it since ~May 2026 — search to
> confirm, or go with X?"

Propose a search when the decision hinges on what is newest, when your recall of
a number is fuzzy, or when two candidates are close.

Rate each decision, and let the rating drive what happens next:

| Confidence | Means | Required action |
|---|---|---|
| High | Dated, checkable numbers on a comparable task (occlusion-heavy team sport, broadcast video), or the only maintained option | Write it in, proceed |
| Medium | Indirect — different sport or dataset, or adoption and maintenance signals, no head-to-head numbers | Write it in **plus** one line: "what would change this" |
| Low | Analogy, no numbers, or the field is immature | Pick one: propose a bake-off (read `bakeoff.md`) / ask the user to source it / write it in as a RISK with a named fallback |

Cannot verify at all → say *"I could not verify this; here is what I'd need"* and
tag the item `UNVERIFIED`. Never a confident-sounding guess.

## Phase 3 — Write the spec

Path: `docs/superpowers/specs/YYYY-MM-DD-<topic>-design.md`

Sections: Goal · Non-goals · **Decisions table** · Where it lands in the DAG ·
New artifacts and schemas · Model dependencies · Config knobs · Explicitly
deferred · Open risks and `UNVERIFIED` items · Glossary · How you'll validate it.

Decisions table:

`# | Decision | Choice | Rejected | Why (plain English) | Evidence | Confidence`

Footer: *recalled facts are as of ~May 2026.*

### Translation rules

- Glossary is mandatory. No jargon defining jargon. Every ML/CV term used.
- Every number lands with its meaning attached:
  `83.2 vs 76.9 HOTA — holds a player's ID through occlusion ~8% more often`.
- Each "why" must pass: would this make sense to someone who has never heard of
  the rejected alternative?

### Style budget

- Tables and bullets first. Prose only when a table cannot carry it.
- Any "why" ≤ 2 sentences. No section over ~120 words.
- Whole spec ≈ one page plus tables. Doesn't fit → scope is too big, split it.
- Glossary: one line each, ≤ 15 words.
- Banned: background sections, motivation essays, restating the request back,
  "it's worth noting", hedging.

### hoopsight conventions — every spec states these

- The capability is **a node named after the artifact it produces**. Classify it:
  `stage` (touches pixels or models) or `feature` (arithmetic over artifacts).
- `REQUIRES` / `PRODUCES`, the artifact format (Parquet per-frame, JSON if a
  human reads it), and all three registration points: `NODES` in
  `core/runner.py`, `schemas.ARTIFACT_FORMATS`, dataclass in `core/schemas.py`.
- **This repo never trains models.** A model choice is a request to
  `hoopsight-models` plus a pinned `models.yaml` entry
  (`{task}-{domain}-v{n}`, SHA-256). Missing weights are an external dependency
  named in the spec, not something to discover mid-build.
- Tuning knobs go in `configs/`, per profile. Name the profile and the footage
  the work will be validated against.
- Which `docs/roadmap.md` capability this delivers (A1, B4, C7…), or "new".

## Gate

Stop. Tell the user the path and ask them to review. Do not write a plan or any
code until they approve.

## Red flags — stop

- About to write "state of the art" / "widely used" / "better" with no fact after it
- About to ask the user which model or library to use
- A `Low`-confidence row with no fallback, no bake-off, no `UNVERIFIED` tag
- A term in the spec with no glossary entry
- A section running past ~120 words
- Moving to a plan before the user approved the spec

## Rationalizations

| Excuse | Reality |
|---|---|
| "Everyone uses YOLO, no citation needed" | Name the version and one number, or mark it a guess. |
| "The user won't understand the alternatives anyway" | Then the plain-English column isn't finished. |
| "I'll explain the tradeoff properly in prose" | Over 2 sentences means the table row is wrong. |
| "Searching would be more rigorous" | Ask first. Search is opt-in here. |
| "This decision is too small for the table" | If it constrains the code, it's a row. |
| "I'll pick the model during the build" | Undocumented choices skip the only gate the user has. |
