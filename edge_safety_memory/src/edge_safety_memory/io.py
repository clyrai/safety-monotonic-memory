from __future__ import annotations

import json
from pathlib import Path
from typing import Iterator

from .trace import Trace
from .normalize import normalize_trace


def load_traces(path: str | Path) -> list[Trace]:
    """Load a JSONL file of raw traces and return normalized Trace objects."""
    path = Path(path)
    traces: list[Trace] = []

    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            raw = json.loads(line)
            trace = normalize_trace(raw)
            traces.append(trace)

    return traces


def iter_traces(path: str | Path) -> Iterator[Trace]:
    """Stream traces from a JSONL file (memory efficient)."""
    path = Path(path)

    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            raw = json.loads(line)
            yield normalize_trace(raw)
