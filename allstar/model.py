"""Explainable, regularly refreshed All-Star ladder scoring model."""
from __future__ import annotations

import statistics

FEATURES = {
    "PTS": (0.30, "scoring"),
    "AST": (0.18, "playmaking"),
    "REB": (0.14, "rebounding"),
    "STL": (0.07, "steals"),
    "BLK": (0.05, "rim protection"),
    "FG_PCT": (0.08, "shooting efficiency"),
    "FG3_PCT": (0.06, "three-point shooting"),
    "FT_PCT": (0.03, "free-throw shooting"),
    "W_PCT": (0.09, "team success"),
}


def _z_scores(rows: list[dict], key: str) -> list[float]:
    vals = [float(r.get(key) or 0) for r in rows]
    mean = statistics.fmean(vals) if vals else 0.0
    std = statistics.pstdev(vals) if len(vals) > 1 else 0.0
    if std == 0:
        return [0.0] * len(vals)
    return [(v - mean) / std for v in vals]


def score_players(rows: list[dict]) -> list[dict]:
    """Score the season's eligible rotation, then explain each player's case.

    This intentionally reports a ladder score, not a fabricated voting probability.
    Scores use within-season standard deviations across box-score production,
    efficiency and team winning percentage, with a modest availability adjustment.
    """
    if not rows:
        return []
    z = {key: _z_scores(rows, key) for key in FEATURES}
    for i, row in enumerate(rows):
        component_scores = []
        for key, (weight, _) in FEATURES.items():
            # A small cap prevents one extreme stat from swallowing the whole case.
            component_scores.append(weight * max(-2.5, min(3.5, z[key][i])))
        impact = sum(component_scores)
        games = float(row.get("GP") or 0)
        availability = min(1.0, games / 25.0)
        # Convert a relative impact index into a legible 0-100 ladder score.
        raw = 50 + 18 * impact
        row["score"] = round(max(0.0, min(100.0, raw * (0.82 + 0.18 * availability))), 1)
        row["case"] = []
        strengths = sorted(
            ((z[key][i], label) for key, (_, label) in FEATURES.items()),
            reverse=True,
        )
        row["case"] = [label for value, label in strengths if value >= 0.7][:4]
        if float(row.get("W_PCT") or 0) >= 0.60:
            row["case"].append("winning team")
        if games >= 25:
            row["case"].append("strong availability")
        if not row["case"]:
            row["case"] = ["balanced statistical profile"]
        row["watch"] = [
            label for value, label in sorted(
                ((z[key][i], label) for key, (_, label) in FEATURES.items())
            ) if value <= -0.8
        ][:2]
    rows.sort(key=lambda r: (r["score"], float(r.get("GP") or 0)), reverse=True)
    for rank, row in enumerate(rows, 1):
        row["rank"] = rank
    return rows

