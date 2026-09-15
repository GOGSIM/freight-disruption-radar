"""Tiny deterministic helpers for Week 0 smoke tests."""

from __future__ import annotations


def clamp_probability(value: float) -> float:
    """Clamp a risk probability to the router contract range [0, 1]."""
    return max(0.0, min(1.0, value))

