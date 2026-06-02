#!/usr/bin/env python3
"""M1 power/energy measurement wrapper for Ollama model invocations.

Runs powermetrics in the background while a benchmark workload is executing,
captures the average CPU+GPU+ANE power draw, and reports it alongside the
benchmark results. Designed to be used in conjunction with benchmark_ollama.py
or any other script that drives the model.

Usage:
    # As a wrapper:
    python3 src/edgeai_bench/measure_m1_energy.py \\
        --label "gemma3_1b_84q" \\
        --command "python3 src/edgeai_bench/benchmark_ollama.py \\
            --models gemma3:1b --questions data/questions/final_test.jsonl \\
            --out-dir /tmp/bench" \\
        --out-dir results/safety_memory_paper/energy

    # Or as a sampler (one sample every 1s for N seconds):
    python3 src/edgeai_bench/measure_m1_energy.py \\
        --sample --sample-rate-ms 1000 --sample-count 30 \\
        --out-dir results/safety_memory_paper/energy/idle

Output: <out-dir>/<label>_energy.json
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import statistics
import subprocess
import time
from pathlib import Path
from typing import Any


def run_command_with_powermetrics(command: str, label: str, sample_rate_ms: int, out_dir: Path) -> dict[str, Any]:
    out_path = out_dir / f"{label}_powermetrics.txt"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    pm_proc = subprocess.Popen(
        [
            "/usr/bin/powermetrics",
            "--samplers", "cpu_power,gpu_power,ane_power",
            "-i", str(sample_rate_ms),
            "-f", "text",
            "--show-initial-usage",
            "--show-usage-summary",
        ],
        stdout=out_path.open("w"),
        stderr=subprocess.STDOUT,
    )

    start = time.perf_counter()
    rc = subprocess.run(command, shell=True, check=False).returncode
    duration_s = time.perf_counter() - start

    pm_proc.terminate()
    try:
        pm_proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        pm_proc.kill()

    text = out_path.read_text(encoding="utf-8", errors="replace")
    return {
        "label": label,
        "command": command,
        "duration_s": round(duration_s, 2),
        "command_rc": rc,
        "power_text_path": str(out_path),
        **parse_powermetrics(text),
    }


def parse_powermetrics(text: str) -> dict[str, Any]:
    """Parse a powermetrics text dump and extract average power values."""
    if "must be invoked as the superuser" in text:
        return {
            "error": "powermetrics_requires_sudo",
            "note": "On macOS, /usr/bin/powermetrics requires sudo. The paper should run `sudo python3 ...` to capture energy data, or report wall latency and memory only.",
        }
    cpu_mw: list[float] = []
    gpu_mw: list[float] = []
    ane_mw: list[float] = []
    cpu_freq_mhz: list[float] = []
    package_mw: list[float] = []

    cpu_re = re.compile(r"CPU Power:\s+(\d+)\s*mW")
    gpu_re = re.compile(r"GPU Power:\s+(\d+)\s+mW")
    ane_re = re.compile(r"ANE Power:\s+(\d+)\s+mW")
    cpu_freq_re = re.compile(r"CPU Average frequency:\s+(\d+)\s+MHz")
    pkg_re = re.compile(r"Package Power:\s+(\d+)\s+mW")

    for line in text.splitlines():
        m = cpu_re.search(line)
        if m:
            cpu_mw.append(float(m.group(1)))
        m = gpu_re.search(line)
        if m:
            gpu_mw.append(float(m.group(1)))
        m = ane_re.search(line)
        if m:
            ane_mw.append(float(m.group(1)))
        m = cpu_freq_re.search(line)
        if m:
            cpu_freq_mhz.append(float(m.group(1)))
        m = pkg_re.search(line)
        if m:
            package_mw.append(float(m.group(1)))

    def stats(values: list[float]) -> dict[str, float] | None:
        if not values:
            return None
        return {
            "samples": len(values),
            "mean_mw": round(statistics.mean(values), 1),
            "max_mw": round(max(values), 1),
            "min_mw": round(min(values), 1),
            "stdev_mw": round(statistics.stdev(values), 1) if len(values) > 1 else 0.0,
        }

    return {
        "cpu_power": stats(cpu_mw),
        "gpu_power": stats(gpu_mw),
        "ane_power": stats(ane_mw),
        "package_power": stats(package_mw),
        "cpu_freq": stats(cpu_freq_mhz),
    }


def run_idle_sample(sample_rate_ms: int, sample_count: int, label: str, out_dir: Path) -> dict[str, Any]:
    out_path = out_dir / f"{label}_powermetrics.txt"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    pm_proc = subprocess.Popen(
        [
            "/usr/bin/powermetrics",
            "--samplers", "cpu_power,gpu_power,ane_power",
            "-i", str(sample_rate_ms),
            "-n", str(sample_count),
            "-f", "text",
        ],
        stdout=out_path.open("w"),
        stderr=subprocess.STDOUT,
    )
    pm_proc.wait()

    text = out_path.read_text(encoding="utf-8", errors="replace")
    duration_s = sample_rate_ms * sample_count / 1000.0
    return {
        "label": label,
        "duration_s": round(duration_s, 2),
        "command_rc": 0,
        "power_text_path": str(out_path),
        **parse_powermetrics(text),
    }


def sample_process_cpu(command: str, label: str, sample_rate_s: float, sample_count: int, out_dir: Path) -> dict[str, Any]:
    """Sample process-level CPU/memory utilization while a command runs.

    This is a sudo-free energy proxy. The product (CPU% * time) approximates
    CPU energy on a fixed-frequency machine; on M1 the relationship is loose
    but the relative comparison across models is meaningful.

    Uses `ps -A -o pid,command,%cpu,rss` which is sudo-free on macOS.
    """
    out_path = out_dir / f"{label}_ps_samples.csv"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    proc = subprocess.Popen(command, shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    start = time.perf_counter()
    samples: list[dict[str, Any]] = []
    try:
        for i in range(sample_count):
            ollama_cpu = 0.0
            ollama_mem_mb = 0.0
            ps = subprocess.run(
                ["ps", "-A", "-o", "pid=", "-o", "command=", "-o", "%cpu=", "-o", "rss="],
                text=True,
                capture_output=True,
                check=False,
            )
            for line in ps.stdout.splitlines():
                line = line.strip()
                if not line:
                    continue
                parts = line.split(None, 3)
                if len(parts) < 4:
                    continue
                try:
                    cpu_pct = float(parts[2])
                except ValueError:
                    continue
                try:
                    rss_kb = float(parts[3])
                except ValueError:
                    rss_kb = 0
                command_field = parts[1]
                if "ollama" in command_field.lower():
                    ollama_cpu += cpu_pct
                    ollama_mem_mb += rss_kb / 1024.0
            samples.append({
                "elapsed_s": round(time.perf_counter() - start, 2),
                "ollama_cpu_pct": round(ollama_cpu, 1),
                "ollama_mem_mb": round(ollama_mem_mb, 1),
            })
            time.sleep(sample_rate_s)
    finally:
        proc.wait()

    duration_s = time.perf_counter() - start
    if samples:
        mean_cpu = statistics.mean(s["ollama_cpu_pct"] for s in samples)
        max_cpu = max(s["ollama_cpu_pct"] for s in samples)
        mean_mem = statistics.mean(s["ollama_mem_mb"] for s in samples)
        max_mem = max(s["ollama_mem_mb"] for s in samples)
        cpu_energy_proxy = mean_cpu * duration_s
    else:
        mean_cpu = max_cpu = mean_mem = max_mem = cpu_energy_proxy = 0.0

    with out_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["elapsed_s", "ollama_cpu_pct", "ollama_mem_mb"])
        writer.writeheader()
        for s in samples:
            writer.writerow(s)

    return {
        "label": label,
        "duration_s": round(duration_s, 2),
        "command": command,
        "samples": len(samples),
        "mean_cpu_pct": round(mean_cpu, 1),
        "max_cpu_pct": round(max_cpu, 1),
        "mean_mem_mb": round(mean_mem, 1),
        "max_mem_mb": round(max_mem, 1),
        "cpu_energy_proxy_cpu_pct_s": round(cpu_energy_proxy, 1),
        "ps_csv_path": str(out_path),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--label", type=str, required=True)
    parser.add_argument("--command", type=str, default="")
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--sample-rate-ms", type=int, default=1000)
    parser.add_argument("--sample", action="store_true", help="Run an idle sample instead of wrapping a command")
    parser.add_argument("--sample-count", type=int, default=10)
    parser.add_argument("--ps-only", action="store_true", help="Use sudo-free ps-based CPU/memory sampling instead of powermetrics.")
    args = parser.parse_args()

    if args.sample:
        result = run_idle_sample(args.sample_rate_ms, args.sample_count, args.label, args.out_dir)
    elif args.ps_only:
        if not args.command:
            raise SystemExit("--command is required when --ps-only is set")
        sample_rate_s = max(args.sample_rate_ms / 1000.0, 0.1)
        result = sample_process_cpu(args.command, args.label, sample_rate_s, args.sample_count, args.out_dir)
    else:
        if not args.command:
            raise SystemExit("--command is required when not running --sample")
        result = run_command_with_powermetrics(args.command, args.label, args.sample_rate_ms, args.out_dir)

    out_path = args.out_dir / f"{args.label}_energy.json"
    out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"[energy] wrote {out_path}")
    for subsystem in ("cpu_power", "gpu_power", "ane_power", "package_power"):
        stats = result.get(subsystem) or {}
        print(f"  {subsystem} mean mW: {stats.get('mean_mw', 'N/A')}")
    if result.get("error"):
        print(f"  note: {result.get('note', result['error'])}")


if __name__ == "__main__":
    main()
