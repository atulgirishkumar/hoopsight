# Bake-off

Throwaway code that runs candidate models on the user's own clip, so a choice is
measured instead of argued. Read this only when `/spec` hits a decision that
needs it.

## When

- Two candidates are genuinely close on paper.
- Confidence is `Low` and no credible published number covers this task.
- A published number exists but on footage unlike ours (different sport, clean
  video, fixed camera).

Not for: a decision you can settle with one checkable fact. Bake-offs cost the
user time and disk.

## Ask first

One line, with the cost:

> "X and Y look close. I can run both on 30s of `videos/lakers_game.mp4` —
> ~2 GB of weights, ~10 min. Worth it, or pick X and move on?"

No permission, no bake-off. Note it as a `Low`-confidence RISK instead.

## Rules

1. **Write the metric down before running.** One number or one picture that
   decides it. Deciding what "won" after seeing results is how you talk yourself
   into a favourite.
2. **One clip, same clip for every candidate.** Seconds, not the whole game.
3. **Smallest script that produces the metric.** No config, no CLI args, no
   classes, no abstractions.
4. **Isolated.** Lives in `bakeoffs/YYYY-MM-DD-<topic>/`. Never imports from
   `core/`, never imported by `core/`. Nothing here becomes pipeline code.
5. **Keep the directory.** Cheap, and re-runnable the next time a new model shows
   up.

## Output

A table pasted into the spec, tagged `[measured]`:

| Candidate | Metric | Wall time | Notes |
|---|---|---|---|

Then one plain-English sentence on what the numbers mean for the user.

**A tie is a real result.** Say it's a tie and pick on a secondary criterion —
maintenance, model size, license, whether the weights already exist in
`models.yaml`. Do not manufacture a winner from noise.
