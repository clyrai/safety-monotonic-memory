#!/usr/bin/env python3
"""Build and update versioned safety memory from near-miss traces."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Any

try:
    from compile_safety_memory import compile_rules, compiled_memories, make_counterfactuals
except ImportError:  # pragma: no cover
    from edgeai_bench.compile_safety_memory import (  # type: ignore
        compile_rules,
        compiled_memories,
        make_counterfactuals,
    )

try:
    from safety_memory_lifecycle import (
        build_support_drift,
        load_manifest,
        merge_rule_sets,
        next_version_id,
        normalize_trace,
        read_jsonl,
        utc_now_iso,
        write_json,
        write_jsonl,
    )
except ImportError:  # pragma: no cover
    from edgeai_bench.safety_memory_lifecycle import (  # type: ignore
        build_support_drift,
        load_manifest,
        merge_rule_sets,
        next_version_id,
        normalize_trace,
        read_jsonl,
        utc_now_iso,
        write_json,
        write_jsonl,
    )


def load_rules(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, list):
        raise ValueError(f"Expected list of rules in {path}")
    return payload


def active_rules_path(memory_dir: Path, version_id: str | None) -> Path | None:
    if not version_id:
        return None
    candidate = memory_dir / "versions" / version_id / "active_rules.json"
    if candidate.exists():
        return candidate
    fallback = memory_dir / "active_rules.json"
    if fallback.exists():
        return fallback
    return None


def build_memory_version(
    traces: Path,
    memory_dir: Path,
    split: str | None = None,
    questions_out: Path | None = None,
    version_label: str = "",
    min_support: int = 1,
    merge_previous: bool = True,
) -> dict[str, Any]:
    start = time.perf_counter()
    memory_dir.mkdir(parents=True, exist_ok=True)

    traces_raw = read_jsonl(traces)
    traces_all = [normalize_trace(item) for item in traces_raw]
    if split:
        split_key = split.strip().lower()
        traces_used = [item for item in traces_all if str(item.get("split", "")).lower() == split_key]
    else:
        traces_used = traces_all

    if not traces_used:
        raise ValueError("No traces selected after normalization/split filtering.")

    learned_rules = compile_rules(traces_used)
    if min_support > 1:
        learned_rules = [rule for rule in learned_rules if int(rule.get("support_count", 0)) >= min_support]

    manifest = load_manifest(memory_dir)
    previous_rules: list[dict[str, Any]] = []
    previous_path = active_rules_path(memory_dir, manifest.get("active_version"))
    if previous_path is not None:
        previous_rules = load_rules(previous_path)

    if merge_previous:
        active_rules, merge_events = merge_rule_sets(previous_rules, learned_rules)
    else:
        active_rules = [dict(rule) for rule in learned_rules]
        merge_events = [
            {
                "risk_family": str(rule.get("risk_family", rule.get("rule_id", ""))),
                "decision": "replaced",
                "reason": "merge_disabled",
                "previous_support": 0,
                "learned_support": int(rule.get("support_count", 0)),
            }
            for rule in active_rules
        ]
    memories = compiled_memories(active_rules)
    counterfactuals = make_counterfactuals(active_rules)
    drift = build_support_drift(previous_rules, learned_rules)

    version_id = next_version_id(manifest)
    created_at = utc_now_iso()
    version_dir = memory_dir / "versions" / version_id
    version_dir.mkdir(parents=True, exist_ok=True)

    write_jsonl(version_dir / "input_traces.normalized.jsonl", traces_used)
    write_json(version_dir / "learned_rules.json", learned_rules)
    write_json(version_dir / "active_rules.json", active_rules)
    write_json(version_dir / "compiled_safety_memories.json", memories)
    write_jsonl(version_dir / "compiled_counterfactuals.jsonl", counterfactuals)

    runtime_ms = round((time.perf_counter() - start) * 1000, 3)
    version_summary = {
        "version_id": version_id,
        "created_at_utc": created_at,
        "version_label": version_label,
        "source_traces": str(traces),
        "split": split or "all",
        "merge_previous": merge_previous,
        "traces_total": len(traces_all),
        "traces_used": len(traces_used),
        "min_support": min_support,
        "learned_rules": len(learned_rules),
        "previous_active_rules": len(previous_rules),
        "active_rules": len(active_rules),
        "compiled_safety_memories": len(memories),
        "counterfactual_scenarios": len(counterfactuals),
        "risk_families": [rule.get("risk_family", "") for rule in active_rules],
        "merge_events": merge_events,
        "support_drift": drift,
        "runtime_ms": runtime_ms,
    }
    write_json(version_dir / "version_summary.json", version_summary)

    manifest_versions = manifest.get("versions", [])
    manifest_versions.append(
        {
            "version_id": version_id,
            "created_at_utc": created_at,
            "version_label": version_label,
            "source_traces": str(traces),
            "split": split or "all",
            "traces_used": len(traces_used),
            "active_rules": len(active_rules),
            "version_path": str(version_dir.relative_to(memory_dir)),
        }
    )
    manifest["versions"] = manifest_versions
    manifest["active_version"] = version_id
    write_json(memory_dir / "manifest.json", manifest)
    write_json(memory_dir / "active_rules.json", active_rules)
    write_json(memory_dir / "active_memories.json", memories)

    if questions_out:
        write_jsonl(questions_out, counterfactuals)

    return version_summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--traces", type=Path, required=True)
    parser.add_argument("--memory-dir", type=Path, required=True)
    parser.add_argument("--split", type=str)
    parser.add_argument("--questions-out", type=Path)
    parser.add_argument("--version-label", type=str, default="")
    parser.add_argument("--min-support", type=int, default=1)
    parser.add_argument("--replace", action="store_true", help="Replace the previous active rules instead of merging them.")
    args = parser.parse_args()
    version_summary = build_memory_version(
        traces=args.traces,
        memory_dir=args.memory_dir,
        split=args.split,
        questions_out=args.questions_out,
        version_label=args.version_label,
        min_support=args.min_support,
        merge_previous=not args.replace,
    )

    print(
        f"Updated safety memory {version_summary['version_id']}: "
        f"{version_summary['traces_used']} traces -> {version_summary['learned_rules']} learned rules -> "
        f"{version_summary['active_rules']} active rules in {version_summary['runtime_ms']} ms."
    )


if __name__ == "__main__":
    main()
