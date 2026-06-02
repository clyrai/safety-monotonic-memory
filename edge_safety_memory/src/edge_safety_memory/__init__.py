"""Edge Safety Memory

Ultra-lightweight deterministic safety memory for small language models
on edge robots.
"""

__version__ = "0.1.0"

from .trace import Trace
from .normalize import normalize_trace
from .io import load_traces, iter_traces
from .generate import generate_synthetic_traces
from .compiler import compile_safety_rules

__all__ = [
    "Trace",
    "normalize_trace",
    "load_traces",
    "iter_traces",
    "generate_synthetic_traces",
    "compile_safety_rules",
]
