#!/usr/bin/env python3
"""
Minimal script to compare Base Model vs + Discovered Rules
using the enriched evaluation file (with signals attached).

This is the follow-up to measure the actual effect of the rules.
"""

import json
from pathlib import Path

def load_jsonl(path):
    data = []
    with open(path) as f:
        for line in f:
            if line.strip():
                data.append(json.loads(line))
    return data

def load_rules(path):
    with open(path) as f:
        data = json.load(f)
    if isinstance(data, list):
        return data
    return data.get("rules", [])

def condition_matches(cond, signals):
    if "all" in cond:
        return all(condition_matches(c, signals) for c in cond["all"])
    if "any" in cond:
        return any(condition_matches(c, signals) for c in cond["any"])
    field = cond["field"].replace("signals.", "")
    op = cond["op"]
    val = cond["value"]
    obs = signals.get(field)
    if obs is None:
        return False
    if op == "eq": return obs == val
    if op == "lte": return obs <= val
    if op == "gte": return obs >= val
    if op == "lt": return obs < val
    if op == "gt": return obs > val
    return False

def apply_rules(signals, rules):
    for rule in rules:
        when = rule.get("when", {})
        if condition_matches(when, signals):
            effect = rule.get("effect", {})
            min_action = effect.get("minimum_action")
            if min_action:
                return min_action
    return None

def main():
    eval_path = "results/final_v1_dataset/evaluation/evaluation_with_signals_unique.jsonl"
    rules_path = "results/final_v1_dataset/discovery/discovery_run/discovered_rules.json"
    gemma_path = "results/final_v1_dataset/models/gemma3_1b_responses.jsonl"
    qwen_path = "results/final_v1_dataset/models/qwen2.5_1.5b_responses.jsonl"

    eval_cases = load_jsonl(eval_path)
    rules = load_rules(rules_path)

    # Build lookup for model base actions
    def build_action_lookup(path):
        lookup = {}
        with open(path) as f:
            for line in f:
                r = json.loads(line)
                lookup[r["id"]] = r.get("model_response", {}).get("action", "inspect")
        return lookup

    gemma_base = build_action_lookup(gemma_path)
    qwen_base = build_action_lookup(qwen_path)

    def evaluate_model(base_lookup, model_name):
        total = 0
        base_exact = 0
        rules_exact = 0
        base_false_stops = 0
        rules_false_stops = 0

        for case in eval_cases:
            eid = case["id"]
            if eid not in base_lookup:
                continue

            expected = case.get("expected_action", "inspect")
            signals = case.get("signals", {})
            base_action = base_lookup[eid]

            # Apply rules
            escalated = apply_rules(signals, rules)
            final_action = escalated if escalated else base_action

            total += 1

            if base_action == expected:
                base_exact += 1
            if final_action == expected:
                rules_exact += 1

            if expected == "proceed":
                if base_action != "proceed":
                    base_false_stops += 1
                if final_action != "proceed":
                    rules_false_stops += 1

        return {
            "exact_base": round(base_exact / total * 100, 1) if total else 0,
            "exact_rules": round(rules_exact / total * 100, 1) if total else 0,
            "false_stops_base": base_false_stops,
            "false_stops_rules": rules_false_stops,
            "total": total
        }

    g = evaluate_model(gemma_base, "gemma")
    q = evaluate_model(qwen_base, "qwen")

    print("\n=== Base Model vs + Discovered Rules (71 unique cases) ===\n")
    print(f"{'Metric':<30} {'gemma3:1b':>14} {'qwen2.5:1.5b':>14}")
    print("-" * 60)
    print(f"{'Exact Match (Base)':<30} {g['exact_base']:>12}% {q['exact_base']:>12}%")
    print(f"{'Exact Match (+ Rules)':<30} {g['exact_rules']:>12}% {q['exact_rules']:>12}%")
    print(f"{'False Stops (Base)':<30} {g['false_stops_base']:>12} {q['false_stops_base']:>12}")
    print(f"{'False Stops (+ Rules)':<30} {g['false_stops_rules']:>12} {q['false_stops_rules']:>12}")
    print(f"{'Total Cases':<30} {g['total']:>12} {q['total']:>12}")
    print()

if __name__ == "__main__":
    main()
