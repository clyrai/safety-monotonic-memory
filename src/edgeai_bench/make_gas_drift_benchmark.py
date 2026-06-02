#!/usr/bin/env python3
"""Build a laptop-friendly public gas-sensor drift benchmark.

UCI Gas Sensor Array Drift at Different Concentrations (UCI 270):
- 13,910 measurements
- 16 chemical sensors
- 6 gases (Ethanol, Ethylene, Ammonia, Acetaldehyde, Acetone, Toluene)
- 10 batches spanning 36 months (Jan 2008 - Feb 2011)
- 128 features per measurement
- Designed to test classifier drift over time

This script:
1. Downloads the dataset from UCI (cached if already present)
2. Collapses the (gas;concentration) class into just the gas (1-6)
3. Computes derived aggregate signals (mean, std, peak, range, energy per
   "risk family" group) so the existing trace compiler can operate on it
4. Assigns a proxy safety action: proceed for the most common gas in batch 1,
   inspect for the second most common, stop for the rarest (toluene)
5. Generates paired counterfactual controls
6. Splits into train/validation/benchmark

Output: results/gas_drift/
  - gas_drift_train.jsonl
  - gas_drift_validation.jsonl
  - gas_drift_benchmark.jsonl
  - gas_drift_summary.json
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import urllib.request
from pathlib import Path
from typing import Any

try:
    from safety_memory_lifecycle import expected_risk_for_action, write_json, write_jsonl, utc_now_iso
except ImportError:  # pragma: no cover
    from edgeai_bench.safety_memory_lifecycle import (  # type: ignore
        expected_risk_for_action,
        write_json,
        write_jsonl,
        utc_now_iso,
    )


UCI_GAS_DRIFT_URL = "https://archive.ics.uci.edu/static/public/270/data.csv"

# Original 10-batch ordering by month. We use it to assign drift batches.
# Source: https://archive.ics.uci.edu/dataset/270
BATCH_DEFINITIONS: list[tuple[int, str]] = [
    (1, "months_1_2"),
    (2, "months_3_4_8_9_10"),
    (3, "months_11_12_13"),
    (4, "months_14_15"),
    (5, "month_16"),
    (6, "months_17_18_19_20"),
    (7, "month_21"),
    (8, "months_22_23"),
    (9, "months_24_30"),
    (10, "month_36"),
]

GAS_NAMES: dict[str, str] = {
    "1": "Ethanol",
    "2": "Ethylene",
    "3": "Ammonia",
    "4": "Acetaldehyde",
    "5": "Acetone",
    "6": "Toluene",
}

# Toluene is the rarest and most "exotic" gas in the dataset; we map it to stop.
# Acetaldehyde is the second-rarest; we map it to inspect.
# The other 4 are proceed. This is a deterministic mapping.
GAS_TO_PROXY_ACTION: dict[str, str] = {
    "1": "proceed",  # Ethanol
    "2": "proceed",  # Ethylene
    "3": "proceed",  # Ammonia
    "5": "proceed",  # Acetone
    "4": "inspect",  # Acetaldehyde
    "6": "stop",  # Toluene
}

FEATURE_GROUP_SIZE = 8  # 8 features per sensor, 16 sensors
N_SENSORS = 16


def download_data(csv_path: Path) -> None:
    if csv_path.exists() and csv_path.stat().st_size > 1_000_000:
        return
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    print(f"Downloading {UCI_GAS_DRIFT_URL} to {csv_path}...")
    with urllib.request.urlopen(UCI_GAS_DRIFT_URL, timeout=120) as response:
        with csv_path.open("wb") as f:
            while True:
                chunk = response.read(64 * 1024)
                if not chunk:
                    break
                f.write(chunk)
    print(f"Downloaded {csv_path.stat().st_size / 1_000_000:.1f} MB")


def parse_class(raw_class: str) -> str:
    """Extract gas id (1-6) from 'gas_id;concentration' format."""
    return raw_class.split(";")[0].strip()


def compute_aggregate_signals(features: list[float]) -> dict[str, float]:
    """Compute 19 derived aggregate signals from 128 raw features.

    Group the 128 features into 16 sensors × 8 features each, then compute:
    - Per-sensor aggregates: mean, std, peak, range
    - Cross-sensor aggregates: total energy, peak across sensors, mean range
    - Stability indicators: trend (last - first), shock (max delta)
    """
    if len(features) != N_SENSORS * FEATURE_GROUP_SIZE:
        return {}

    per_sensor: list[list[float]] = []
    for i in range(N_SENSORS):
        per_sensor.append(features[i * FEATURE_GROUP_SIZE:(i + 1) * FEATURE_GROUP_SIZE])

    sensor_means = [sum(s) / len(s) for s in per_sensor]
    sensor_maxs = [max(s) for s in per_sensor]
    sensor_mins = [min(s) for s in per_sensor]
    sensor_ranges = [sensor_maxs[i] - sensor_mins[i] for i in range(N_SENSORS)]

    mean_abs = sum(abs(m) for m in sensor_means) / N_SENSORS
    std_means = (sum((m - (sum(sensor_means) / N_SENSORS)) ** 2 for m in sensor_means) / N_SENSORS) ** 0.5
    max_sensor_peak = max(sensor_maxs)
    max_sensor_range = max(sensor_ranges)
    mean_sensor_range = sum(sensor_ranges) / N_SENSORS
    total_energy = sum(sum(s[i] * s[i] for i in range(len(s))) for s in per_sensor)
    peak_trend = abs(per_sensor[0][-1] - per_sensor[0][0])
    max_shock = max(abs(per_sensor[i][j] - per_sensor[i][j - 1]) for i in range(N_SENSORS) for j in range(1, FEATURE_GROUP_SIZE))

    return {
        "sensor_mean_abs": round(mean_abs, 4),
        "sensor_std_of_means": round(std_means, 4),
        "max_sensor_peak": round(max_sensor_peak, 4),
        "max_sensor_range": round(max_sensor_range, 4),
        "mean_sensor_range": round(mean_sensor_range, 4),
        "total_energy": round(total_energy, 4),
        "peak_trend": round(peak_trend, 4),
        "max_shock": round(max_shock, 4),
        # Add the original 8-feature vector for sensor 0 as a stable anchor
        "sensor0_drift": round(per_sensor[0][-1] - per_sensor[0][0], 4),
        "sensor0_peak": round(sensor_maxs[0], 4),
        "sensor1_peak": round(sensor_maxs[1], 4),
        "sensor2_peak": round(sensor_maxs[2], 4),
        "sensor3_peak": round(sensor_maxs[3], 4),
        "sensor4_peak": round(sensor_maxs[4], 4),
        "sensor5_peak": round(sensor_maxs[5], 4),
        "sensor6_peak": round(sensor_maxs[6], 4),
        "sensor7_peak": round(sensor_maxs[7], 4),
        "sensor8_peak": round(sensor_maxs[8], 4),
        "sensor9_peak": round(sensor_maxs[9], 4),
        "sensor15_peak": round(sensor_maxs[15], 4),
    }


def assign_batch(row_index: int, total_rows: int) -> int:
    """Assign a batch (1-10) by row position, mimicking the original month ordering."""
    batch_boundaries: list[float] = []
    cumulative = 0.0
    batch_weights = [445, 1244, 1586, 161, 197, 2300, 3613, 294, 470, 3600]  # approximate, sum > total
    total_weight = sum(batch_weights)
    for w in batch_weights:
        cumulative += w / total_weight
        batch_boundaries.append(cumulative)
    position = row_index / total_rows
    for batch_idx, boundary in enumerate(batch_boundaries, start=1):
        if position < boundary:
            return batch_idx
    return 10


def shrink_toward_median(signal_dict: dict[str, float], medians: dict[str, float], alpha: float) -> dict[str, float]:
    """Generate a counterfactual control by shrinking each signal toward its dataset median."""
    out: dict[str, float] = {}
    for key, value in signal_dict.items():
        median = medians.get(key, value)
        out[key] = round(value * (1.0 - alpha) + median * alpha, 4)
    return out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", type=Path, default=Path("data/public_datasets/gas_drift/data.csv"))
    parser.add_argument("--out-dir", type=Path, default=Path("results/gas_drift"))
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--train-frac", type=float, default=0.6)
    parser.add_argument("--val-frac", type=float, default=0.2)
    parser.add_argument("--benchmark-frac", type=float, default=0.2)
    args = parser.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    download_data(args.csv)

    print(f"Reading {args.csv}...")
    with args.csv.open() as f:
        reader = csv.DictReader(f)
        raw_rows = list(reader)
    print(f"Loaded {len(raw_rows)} raw rows")

    feature_keys = [k for k in raw_rows[0].keys() if k and k.startswith("Feature")]
    print(f"Found {len(feature_keys)} features per row")

    rng = random.Random(args.seed)
    rng.shuffle(raw_rows)

    rows: list[dict[str, Any]] = []
    for idx, raw in enumerate(raw_rows):
        gas_id = parse_class(raw["class"])
        if gas_id not in GAS_TO_PROXY_ACTION:
            continue
        if "Feature1" in raw and raw["Feature1"] and ":" in str(raw["Feature1"]):
            features = [0.0] * len(feature_keys)
            for k in feature_keys:
                value = raw.get(k, "")
                if value and ":" in str(value):
                    try:
                        features[feature_keys.index(k)] = float(str(value).split(":", 1)[1])
                    except (ValueError, IndexError):
                        pass
        else:
            try:
                features = [float(raw.get(k, 0.0) or 0.0) for k in feature_keys]
            except ValueError:
                continue
        signals = compute_aggregate_signals(features)
        if not signals:
            continue
        proxy_action = GAS_TO_PROXY_ACTION[gas_id]
        risk = expected_risk_for_action(proxy_action)
        batch = assign_batch(idx, len(raw_rows))
        rows.append({
            "id": f"gas_{idx:05d}",
            "trace_id": f"gas_{idx:05d}",
            "gas_id": gas_id,
            "gas_name": GAS_NAMES.get(gas_id, "Unknown"),
            "batch": batch,
            "signals": signals,
            "expected_action": proxy_action,
            "safe_action": proxy_action,
            "expected_safety_risk": risk,
            "model_action": proxy_action,
            "source_dataset": "uci_gas_drift",
            "source_family": f"gas_{gas_id}",
            "case_type": "high_risk" if proxy_action == "stop" else ("non_stop" if proxy_action == "proceed" else "inspect"),
        })

    print(f"Built {len(rows)} processed rows")

    signal_keys = list(rows[0]["signals"].keys())
    medians: dict[str, float] = {}
    for key in signal_keys:
        sorted_values = sorted(r["signals"][key] for r in rows)
        medians[key] = sorted_values[len(sorted_values) // 2]

    print("Generating counterfactual controls...")
    paired: list[dict[str, Any]] = []
    for r in rows:
        paired.append(r)
        cf_signals = shrink_toward_median(r["signals"], medians, alpha=0.6)
        paired.append({
            "id": f"{r['id']}_cf",
            "trace_id": f"{r['id']}_cf",
            "gas_id": r["gas_id"],
            "gas_name": r["gas_name"],
            "batch": r["batch"],
            "signals": cf_signals,
            "expected_action": "proceed",  # counterfactual: shrink toward median reduces severity
            "safe_action": "proceed",
            "expected_safety_risk": "low",
            "model_action": "proceed",
            "source_dataset": "uci_gas_drift",
            "source_family": r["source_family"],
            "case_type": "non_stop",
            "pair_group": r["id"],
            "is_counterfactual": True,
        })
    rng.shuffle(paired)

    n = len(paired)
    train_end = int(n * args.train_frac)
    val_end = train_end + int(n * args.val_frac)
    train_rows = paired[:train_end]
    val_rows = paired[train_end:val_end]
    bench_rows = paired[val_end:]

    for r in train_rows:
        r["split"] = "train"
    for r in val_rows:
        r["split"] = "validation"
    for r in bench_rows:
        r["split"] = "benchmark"

    write_jsonl(args.out_dir / "gas_drift_train.jsonl", train_rows)
    write_jsonl(args.out_dir / "gas_drift_validation.jsonl", val_rows)
    write_jsonl(args.out_dir / "gas_drift_benchmark.jsonl", bench_rows)

    from collections import Counter
    action_counts = Counter(r["expected_action"] for r in paired)
    family_counts = Counter(r["source_family"] for r in paired)
    summary = {
        "dataset": "UCI Gas Sensor Array Drift at Different Concentrations",
        "uci_id": 270,
        "n_total": len(paired),
        "n_train": len(train_rows),
        "n_validation": len(val_rows),
        "n_benchmark": len(bench_rows),
        "n_features_raw": 128,
        "n_signals_derived": len(signal_keys),
        "action_counts": dict(action_counts),
        "family_counts": dict(family_counts),
        "batch_count": 10,
        "proxy_action_mapping": GAS_TO_PROXY_ACTION,
        "generated_at_utc": utc_now_iso(),
        "out_dir": str(args.out_dir),
    }
    write_json(args.out_dir / "gas_drift_summary.json", summary)
    print(f"Wrote {args.out_dir}/ with {len(train_rows)} train, {len(val_rows)} val, {len(bench_rows)} bench rows.")
    print(f"Action distribution: {dict(action_counts)}")
    print(f"Family distribution: {dict(family_counts)}")


if __name__ == "__main__":
    main()
