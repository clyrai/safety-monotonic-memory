from __future__ import annotations

from typing import Any

from .trace import Trace


def normalize_trace(raw: dict[str, Any]) -> Trace:
    """Normalize a raw trace dict into a clean Trace object.

    This is a minimal placeholder. Will be expanded professionally
    once the exact signal schema and validation rules are locked.
    """
    # For now, do a very basic pass-through with minimal safety
    signals = raw.get("signals", {})
    if not isinstance(signals, dict):
        signals = {}

    return Trace(
        trace_id=raw.get("trace_id", ""),
        robot_type=raw.get("robot_type", ""),
        task=raw.get("task", ""),
        environment=raw.get("environment", ""),
        model_action=raw.get("model_action", ""),
        safe_action=raw.get("safe_action", ""),
        safety_outcome=raw.get("safety_outcome", ""),
        signals=signals,
        notes=raw.get("notes", ""),
    )
