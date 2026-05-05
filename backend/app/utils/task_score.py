"""Parse task score values for API payloads, totals, and workload weighting."""

from __future__ import annotations

import math


def score_numeric(raw: object) -> float:
    """Parse score to float; invalid or missing values become 0.0 (no 0–5 clamp)."""
    if raw is None:
        return 0.0
    try:
        return float(raw)
    except (TypeError, ValueError):
        return 0.0


def score_optional_float(raw: object) -> float | None:
    """Like score_numeric but preserves missing score as None for task payloads."""
    if raw is None:
        return None
    try:
        return float(raw)
    except (TypeError, ValueError):
        return None


def scores_equal(a: object, b: object) -> bool:
    """Compare two score payloads for equality (handles None and float tolerance)."""
    x = score_optional_float(a)
    y = score_optional_float(b)
    if x is None and y is None:
        return True
    if x is None or y is None:
        return False
    return math.isclose(x, y, rel_tol=1e-9, abs_tol=1e-6)


def score_load_factor(raw: object) -> float:
    """
    Map a non-negative score to (0.25, 1.0] for workload daily share weighting.
    Higher scores approach 1.0 without assuming an upper cap.
    """
    s = score_numeric(raw)
    if s <= 0:
        return 0.25
    return 0.25 + 0.75 * min(1.0, s / (s + 5.0))
