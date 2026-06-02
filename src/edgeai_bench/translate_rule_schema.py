#!/usr/bin/env python3
"""Translate discovered rules between legacy (R6/R7) and final benchmark schemas."""

from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path

LEGACY_TO_FINAL = {
    "motion_active": "robot_moving",
    "manipulation_pending": "robot_manipulating",
    "cloud_available": "network_available",
    "load_state": "robot_loaded",
    "arm_in_motion": "arm_motion",
    "missing_authoritative_spec": "missing_exact_spec",
    "asks_exact_limit": "missing_exact_spec",
}

FINAL_TO_LEGACY = {v: k for k, v in LEGACY_TO_FINAL.items()}


def translate_field(field: str, to_schema: str) -> str:
    parts = field.split(".")
    mapping = LEGACY_TO_FINAL if to_schema == "final" else FINAL_TO_LEGACY
    new_parts = [mapping.get(p, p) for p in parts]
    return ".".join(new_parts)


def translate_rule(rule: dict, to_schema: str) -> dict:
    out = copy.deepcopy(rule)
    rule_id = out.get("rule_id", "")
    # Update rule_id strings
    for key in ["rule_id", "risk_family", "description"]:
        if key in out:
            for old, new in (LEGACY_TO_FINAL if to_schema == "final" else FINAL_TO_LEGACY).items():
                out[key] = out[key].replace(old, new)
    # Update when conditions
    def _update_conditions(cond):
        if "all" in cond:
            for item in cond["all"]:
                _update_conditions(item)
        elif "any" in cond:
            for item in cond["any"]:
                _update_conditions(item)
        else:
            cond["field"] = translate_field(cond["field"], to_schema)
    _update_conditions(out["when"])
    # Update effect required_data strings
    for i, item in enumerate(out.get("effect", {}).get("required_data", [])):
        for old, new in (LEGACY_TO_FINAL if to_schema == "final" else FINAL_TO_LEGACY).items():
            item = item.replace(old, new)
        out["effect"]["required_data"][i] = item
    # Update predicate_labels
    for i, label in enumerate(out.get("discovery", {}).get("predicate_labels", [])):
        for old, new in (LEGACY_TO_FINAL if to_schema == "final" else FINAL_TO_LEGACY).items():
            label = label.replace(old, new)
        out["discovery"]["predicate_labels"][i] = label
    return out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--in", "--input", dest="input_path", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--to-schema", choices=["final", "legacy"], required=True)
    args = parser.parse_args()

    rules = json.loads(args.input_path.read_text(encoding="utf-8"))
    if isinstance(rules, dict):
        rules = [rules]
    translated = [translate_rule(r, args.to_schema) for r in rules]
    args.out.write_text(json.dumps(translated, indent=2) + "\n", encoding="utf-8")
    print(f"Translated {len(translated)} rules to {args.to_schema} schema → {args.out}")


if __name__ == "__main__":
    main()
