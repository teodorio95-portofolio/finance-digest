"""Descriptive ETF statistics, anchored on each instrument's latest close."""

from datetime import date, timedelta
from itertools import pairwise
from math import sqrt
from statistics import fmean, stdev
from typing import Any


def rsi14(prices: list[float]) -> float:
    """Wilder smoothing, seeded with the first 14 differences."""
    changes = [b - a for a, b in pairwise(prices)]
    gain = fmean(max(d, 0) for d in changes[:14])
    loss = fmean(max(-d, 0) for d in changes[:14])
    for d in changes[14:]:
        gain = (13 * gain + max(d, 0)) / 14
        loss = (13 * loss + max(-d, 0)) / 14
    return 100 * gain / (gain + loss) if gain + loss else 50


def technical(points: list[tuple[str, float]]) -> dict[str, Any]:
    end = date.fromisoformat(points[-1][0])
    prices = [v for _, v in points]
    result: dict[str, Any] = {}
    for n in (50, 200):
        if len(prices) >= n:
            result[f"sma{n}"] = fmean(prices[-n:])
    if len(prices) >= 15:
        result["rsi14"] = rsi14(prices)
    if len(prices) >= 31:
        result["vol30"] = 100 * sqrt(252) * stdev(b / a - 1 for a, b in pairwise(prices[-31:]))
    for days in (30, 90, 364, 365):
        start = (end - timedelta(days=days)).isoformat()
        window = [v for day, v in points if day >= start]
        # Reject truncated or very sparse history, not normal market holidays.
        if points[0][0] > start or len(window) < days / 2:
            continue
        if days == 364:
            result["range52w"] = [min(window), max(window)]
        else:
            result.setdefault("drawdown", {})[str(days)] = 100 * (prices[-1] / max(window) - 1)
    return result
