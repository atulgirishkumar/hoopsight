"""Court diagram + overlay drawing, shared by every spatial feature
(shot_chart, trajectories, ...).

Not built yet — every spatial feature needs a court homography (Phase 2 on
ROADMAP.md) to project tracked pixel positions onto real court coordinates,
and no stage produces one yet. `core/specs.py` already has the court
dimensions this will draw once `stages/court.py` grows fixed_auto/broadcast_auto
homography support beyond today's "ball near hoop" threshold.
"""

from __future__ import annotations

from core.specs import CourtSpec


def draw_court(spec: CourtSpec):
    """Return a blank court diagram (e.g. a matplotlib Axes) sized to `spec`,
    for spatial features to plot points/lines onto."""
    raise NotImplementedError("no court homography yet — see ROADMAP.md Phase 2")


def draw_overlay(frame, points):
    """Draw tracked positions onto a video frame for a telestration-style
    overlay (ROADMAP.md E5)."""
    raise NotImplementedError("no court homography yet — see ROADMAP.md Phase 2")
