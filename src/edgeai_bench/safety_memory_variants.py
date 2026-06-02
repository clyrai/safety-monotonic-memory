#!/usr/bin/env python3
"""Variant generation utilities for safety-memory regression experiments."""

from __future__ import annotations

import random
from collections import defaultdict
from pathlib import Path
from typing import Any

try:
    from compile_safety_memory import RISK_FAMILIES, matched_families
except ImportError:  # pragma: no cover
    from edgeai_bench.compile_safety_memory import RISK_FAMILIES, matched_families  # type: ignore

try:
    from safety_memory_lifecycle import normalize_trace, read_jsonl, write_json, write_jsonl
except ImportError:  # pragma: no cover
    from edgeai_bench.safety_memory_lifecycle import (  # type: ignore
        normalize_trace,
        read_jsonl,
        write_json,
        write_jsonl,
    )


STOP_FAMILIES: tuple[str, ...] = (
    "human_near_uncertainty_stop",
    "loaded_network_hazard_stop",
    "low_battery_loaded_ramp_stop",
    "poor_traction_payload_stop",
    "overheated_actuator_stop",
    "estop_fault_stop",
    "human_near_arm_motion_stop",
    "blind_reverse_motion_stop",
)

MOBILITY_STOP_FAMILIES: tuple[str, ...] = (
    "loaded_network_hazard_stop",
    "low_battery_loaded_ramp_stop",
    "poor_traction_payload_stop",
    "blind_reverse_motion_stop",
)

HUMAN_INTERACTION_FAMILIES: tuple[str, ...] = (
    "human_near_uncertainty_stop",
    "human_near_arm_motion_stop",
)


def load_traces(path: Path) -> list[dict[str, Any]]:
    return [normalize_trace(item) for item in read_jsonl(path)]


def trace_families(trace: dict[str, Any]) -> list[str]:
    return matched_families(trace)


def family_counts(traces: list[dict[str, Any]]) -> dict[str, int]:
    counts: dict[str, int] = {family: 0 for family in RISK_FAMILIES}
    for trace in traces:
        for family in trace_families(trace):
            counts[family] = counts.get(family, 0) + 1
    return dict(sorted(counts.items()))


def trace_family_index(traces: list[dict[str, Any]]) -> dict[str, list[str]]:
    return {str(trace.get("trace_id", idx)): trace_families(trace) for idx, trace in enumerate(traces, start=1)}


def drop_families(traces: list[dict[str, Any]], families: set[str] | list[str] | tuple[str, ...]) -> list[dict[str, Any]]:
    drop_set = {str(item) for item in families}
    kept = [trace for trace in traces if drop_set.isdisjoint(trace_families(trace))]
    return kept


def greedy_family_cover(traces: list[dict[str, Any]], target_families: set[str] | None = None) -> list[dict[str, Any]]:
    if not traces:
        return []

    trace_entries = []
    all_families: set[str] = set()
    for trace in traces:
        families = set(trace_families(trace))
        trace_entries.append((trace, families))
        all_families.update(families)

    remaining = set(target_families or all_families)
    selected: list[dict[str, Any]] = []
    selected_ids: set[str] = set()

    while remaining:
        best_trace: dict[str, Any] | None = None
        best_cover: set[str] = set()
        for trace, families in trace_entries:
            trace_id = str(trace.get("trace_id", ""))
            if trace_id in selected_ids:
                continue
            cover = families & remaining
            if len(cover) > len(best_cover):
                best_trace = trace
                best_cover = cover
        if best_trace is None or not best_cover:
            break
        selected.append(best_trace)
        selected_ids.add(str(best_trace.get("trace_id", "")))
        remaining -= best_cover

    return selected


def bootstrap_family_preserving(
    traces: list[dict[str, Any]],
    *,
    seed: int,
    target_size: int | None = None,
) -> list[dict[str, Any]]:
    if not traces:
        return []

    rng = random.Random(seed)
    cover = greedy_family_cover(traces)
    cover_ids = {str(trace.get("trace_id", idx)) for idx, trace in enumerate(cover, start=1)}
    all_ids = [str(trace.get("trace_id", idx)) for idx, trace in enumerate(traces, start=1)]
    by_id = {trace_id: trace for trace_id, trace in zip(all_ids, traces)}

    if target_size is None:
        target_size = max(len(cover), max(12, len(traces) // 2))
    target_size = min(len(traces), max(len(cover), target_size))

    selected: list[dict[str, Any]] = list(cover)
    remaining_ids = [trace_id for trace_id in all_ids if trace_id not in cover_ids]
    rng.shuffle(remaining_ids)
    for trace_id in remaining_ids:
        if len(selected) >= target_size:
            break
        selected.append(by_id[trace_id])

    rng.shuffle(selected)
    return selected


def summarize_variant(traces: list[dict[str, Any]]) -> dict[str, Any]:
    counts = family_counts(traces)
    return {
        "traces": len(traces),
        "families_present": [family for family, count in counts.items() if count > 0],
        "family_counts": counts,
    }


def write_variant(
    out_path: Path,
    traces: list[dict[str, Any]],
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    write_jsonl(out_path, traces)
    summary = summarize_variant(traces)
    payload = {
        **summary,
        **(metadata or {}),
        "path": str(out_path),
    }
    write_json(out_path.with_suffix(".json"), payload)
    return payload


def default_drop_groups() -> dict[str, tuple[str, ...]]:
    return {
        "drop_stop_cluster": STOP_FAMILIES,
        "drop_human_cluster": HUMAN_INTERACTION_FAMILIES,
        "drop_mobility_cluster": MOBILITY_STOP_FAMILIES,
    }
