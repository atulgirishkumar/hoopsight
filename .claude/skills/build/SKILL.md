---
name: build
description: Use when an approved spec exists in docs/superpowers/specs/ and the user asks to implement, code, or build it.
---

# Build

Turn an approved spec into working hoopsight code. Two hard gates: the user
approves the plan before code, and judges the real output at the end.

**REQUIRED SUB-SKILLS:** superpowers:writing-plans for Phase 1,
superpowers:executing-plans for Phase 2,
superpowers:verification-before-completion for Phase 3.

Takes a spec path. Given none, pick the newest file in
`docs/superpowers/specs/` and name it before starting.

**No spec, or the spec is unapproved?** Stop and use the `spec` skill first.

## Phase 1 — Plan

Write `docs/superpowers/plans/<topic>.md`. Same style budget as the spec: tables
and bullets first, no section over ~120 words, no motivation essays.

One task = one file + one thing to run + one thing the user should see. Each task
states:

- Files created or edited
- The exact command to run
- What the output should look like if it worked

Include a glossary of any ML/CV term the plan uses that the spec didn't already
define.

**Then stop.** The user reads the task breakdown and approves it. No code first.

## Phase 2 — Execute

Task by task, in order.

**No automated tests.** No pytest, no unittest, no assertions, no test files, no
`if __name__ == "__main__"` self-checks. This was explicitly requested.

Verification for every task is: run it, load the artifact, and **report what you
actually saw**. Real numbers:

- row count and a sample row for Parquet
- the actual keys and one value for JSON
- the frame you rendered, and what is visibly in it

Never "done, works". Never "should produce". If you did not look at the output,
the task is not finished.

Register new nodes properly before claiming a task is done: `NODES` in
`core/runner.py`, `schemas.ARTIFACT_FORMATS`, dataclass in `core/schemas.py`.
`hoopsight list` must show the node.

## Phase 3 — Handoff

One table:

| Node | Command run | Artifact | Rows / size | What it looked like | Suspicious? |
|---|---|---|---|---|---|

Then the exact command the user runs to see it themselves, and a plain sentence
on anything you are not confident about.

Stop. The user validates.

## Failure modes

| Situation | Behavior |
|---|---|
| Spec turns out wrong or impossible mid-build | **Stop.** Report the conflict, propose the smallest amendment, wait. Never silently redesign — the user owns the spec. |
| A `Low`-confidence choice fails in practice | Use the fallback the spec named. Report it. Don't invent a third option. |
| Required weights not in `models.yaml` | Build blocks. That is the external dependency the spec flagged — no silent substitution, no downloading a lookalike. |
| A task needs a decision the spec didn't make | Ask. One line. Don't pick and move on. |
| Bake-off needed | `bakeoffs/YYYY-MM-DD-<topic>/`, never imported by `core/`. See `spec/bakeoff.md`. |

## Red flags — stop

- Writing a test file, an assertion, or a "quick sanity check"
- Reporting a task complete without having looked at its output
- Changing the approach the spec chose, without asking
- Starting code before the user approved the plan
- Adding a config knob, class, or abstraction the plan didn't call for

## Rationalizations

| Excuse | Reality |
|---|---|
| "One small test would prove this works" | No tests was explicit. Run the node and look at the artifact. |
| "The spec's choice is clearly worse, I'll use the better one" | The user approved that choice. Report the conflict and wait. |
| "It ran without an error, so it worked" | No error ≠ right output. Load the artifact and read it. |
| "I'll show the plan and start coding in parallel" | The plan is a gate. Gates block. |
| "The spec didn't cover this, I'll use my judgment" | Ask. One line costs less than a wrong build. |
| "I'll register the node at the end" | Then `hoopsight list` is wrong for every task in between. |
