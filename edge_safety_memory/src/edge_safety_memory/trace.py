from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Trace:
    """Minimal structured representation of a robot near-miss / safety event.

    This is the core data unit for the safety memory system.
    Kept deliberately small and focused.
    """

    trace_id: str
    robot_type: str
    task: str
    environment: str

    model_action: str
    safe_action: str
    safety_outcome: str

    signals: dict[str, Any] = field(default_factory=dict)
    notes: str = ""

    def __post_init__(self):
        # Basic validation only — keep it minimal for now
        if not self.trace_id:
            raise ValueError("trace_id cannot be empty")
        if not self.signals:
            # Allow empty for now during early development
            pass
