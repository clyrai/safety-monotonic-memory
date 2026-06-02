from __future__ import annotations

from typing import Any

from .trace import Trace


def compile_safety_rules(traces: list[Trace]) -> list[dict[str, Any]]:
    """
    Placeholder for the safety memory compiler.

    Will turn a list of traces into executable safety rules.

    Currently does nothing. Implementation will come after
    we lock the target scenarios and improve the generator.
    """
    # TODO: Implement rule discovery + compilation
    return []
