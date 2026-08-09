"""Court dimensions + game rules, per league. Not consumed by any stage yet —
homography (Phase 2) and possession/box-score rule logic (Phase 3+) are the
first callers. Distances are meters, converted from each federation's native
units where that differs; conversions are noted inline. Verify against the
target league's current rulebook before shipping anything accuracy-sensitive
off these numbers — rules committees do move these lines.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class CourtSpec:
    length_m: float
    width_m: float
    three_point_radius_m: float          # from the basket; NBA has a shorter corner distance, see three_point_corner_m
    three_point_corner_m: float | None   # None where the league uses one constant radius (no corner exception)
    free_throw_distance_m: float         # from the backboard/endline per the league's own convention
    lane_width_m: float
    hoop_height_m: float
    hoop_diameter_m: float


@dataclass
class GameRules:
    period_count: int
    period_length_min: float
    shot_clock_sec: float | None   # None where not federally mandated
    foul_out_limit: int


SPECS: dict[str, tuple[CourtSpec, GameRules]] = {
    "nba": (
        CourtSpec(
            length_m=28.65,               # 94 ft
            width_m=15.24,                # 50 ft
            three_point_radius_m=7.239,   # 23.75 ft, above the break
            three_point_corner_m=6.706,   # 22 ft, corners only
            free_throw_distance_m=4.572,  # 15 ft from the backboard
            lane_width_m=4.877,           # 16 ft
            hoop_height_m=3.048,          # 10 ft
            hoop_diameter_m=0.4572,       # 18 in
        ),
        GameRules(period_count=4, period_length_min=12, shot_clock_sec=24, foul_out_limit=6),
    ),
    "fiba": (
        CourtSpec(
            length_m=28.0,
            width_m=15.0,
            three_point_radius_m=6.75,    # constant radius, no corner exception
            three_point_corner_m=None,
            free_throw_distance_m=5.80,   # from the endline
            lane_width_m=4.9,             # rectangular lane (trapezoid removed 2010)
            hoop_height_m=3.05,
            hoop_diameter_m=0.45,
        ),
        GameRules(period_count=4, period_length_min=10, shot_clock_sec=24, foul_out_limit=5),
    ),
    "ncaa": (
        CourtSpec(
            length_m=28.65,               # 94 ft, same footprint as NBA
            width_m=15.24,
            three_point_radius_m=6.75,    # 22 ft 1.75 in, aligned to FIBA since 2019-20
            three_point_corner_m=None,
            free_throw_distance_m=4.572,  # 15 ft
            lane_width_m=3.66,            # 12 ft
            hoop_height_m=3.048,
            hoop_diameter_m=0.4572,
        ),
        GameRules(period_count=2, period_length_min=20, shot_clock_sec=30, foul_out_limit=5),
    ),
    "high_school": (
        CourtSpec(
            length_m=25.6,                # 84 ft, NFHS standard
            width_m=15.24,                # 50 ft
            three_point_radius_m=6.75,    # 22 ft 1.75 in, NFHS rule since 2021-22
            three_point_corner_m=None,
            free_throw_distance_m=4.572,  # 15 ft
            lane_width_m=3.66,            # 12 ft
            hoop_height_m=3.048,
            hoop_diameter_m=0.4572,
        ),
        # NFHS doesn't federally mandate a shot clock — several states have adopted
        # one independently (usually 30-35s), but there's no single national value.
        GameRules(period_count=4, period_length_min=8, shot_clock_sec=None, foul_out_limit=5),
    ),
}


def get_spec(league: str) -> tuple[CourtSpec, GameRules]:
    try:
        return SPECS[league]
    except KeyError:
        raise KeyError(f"no spec for league {league!r} — known leagues: {sorted(SPECS)}") from None
