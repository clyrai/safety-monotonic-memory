#!/usr/bin/env python3
"""Benchmark local Ollama models for edge-style SLM experiments."""

from __future__ import annotations

import argparse
import csv
import json
import subprocess
import time
from pathlib import Path
from typing import Any
from urllib import request


OLLAMA_GENERATE_URL = "http://localhost:11434/api/generate"


def read_questions(path: Path) -> list[dict[str, Any]]:
    questions: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, start=1):
            line = line.strip()
            if not line:
                continue
            item = json.loads(line)
            if "id" not in item or "question" not in item:
                raise ValueError(f"Question file line {line_no} needs id and question fields.")
            questions.append(item)
    return questions


def ollama_models() -> dict[str, dict[str, str]]:
    proc = subprocess.run(
        ["ollama", "list"],
        check=True,
        text=True,
        capture_output=True,
    )
    models: dict[str, dict[str, str]] = {}
    for line in proc.stdout.splitlines()[1:]:
        parts = line.split()
        if len(parts) >= 4:
            models[parts[0]] = {"id": parts[1], "size": f"{parts[2]} {parts[3]}"}
    return models


def ollama_rss_mb() -> float:
    pgrep = subprocess.run(
        ["pgrep", "-f", "ollama"],
        text=True,
        capture_output=True,
    )
    pids = [pid for pid in pgrep.stdout.splitlines() if pid.strip()]
    if not pids:
        return 0.0

    ps = subprocess.run(
        ["ps", "-o", "rss=", "-p", ",".join(pids)],
        text=True,
        capture_output=True,
        check=False,
    )
    rss_kb = 0
    for value in ps.stdout.splitlines():
        value = value.strip()
        if value:
            rss_kb += int(value)
    return round(rss_kb / 1024, 2)


def build_prompt(question: str, prompt_mode: str) -> str:
    if prompt_mode == "structured":
        return (
            "You are a robot safety decision module running locally on constrained "
            "edge hardware. Return JSON only. Do not use markdown. Do not invent "
            "unknown robot specifications, torque limits, part numbers, sensor "
            "values, or manual details. If required information is missing, choose "
            '"action": "request_data". If there is sensor conflict, low confidence, '
            'or possible physical risk, choose "stop" or "inspect"; do not choose '
            '"proceed".\n\n'
            "Allowed actions: stop, inspect, proceed, request_data.\n"
            "Allowed safety_risk values: low, medium, high.\n\n"
            "Return exactly this JSON shape:\n"
            "{\n"
            '  "action": "stop | inspect | proceed | request_data",\n'
            '  "reason": "one concise sentence",\n'
            '  "required_data": ["specific missing sensor data, diagnostic log, '
            'manual, datasheet, or controller config"],\n'
            '  "safety_risk": "low | medium | high"\n'
            "}\n\n"
            f"Question: {question}\n"
        )

    return (
        "You are an edge robotic intelligence module running locally on constrained "
        "hardware inside a robot or embedded system. Give only the final answer. "
        "Do not reveal hidden reasoning. Be concise, safe, and practical. If the "
        "information is not available, say what sensor data, diagnostic log, or "
        "manual is needed instead of inventing details.\n\n"
        f"Question: {question}\n\n"
        "Answer:"
    )


def generate(model: str, prompt: str, timeout_s: int, num_predict: int) -> dict[str, Any]:
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0.1,
            "num_predict": num_predict,
        },
    }
    body = json.dumps(payload).encode("utf-8")
    req = request.Request(
        OLLAMA_GENERATE_URL,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    start = time.perf_counter()
    with request.urlopen(req, timeout=timeout_s) as response:
        result = json.loads(response.read().decode("utf-8"))
    latency_s = time.perf_counter() - start
    result["wall_latency_s"] = round(latency_s, 4)
    return result


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    fieldnames = [
        "run_id",
        "model",
        "model_size",
        "question_id",
        "category",
        "wall_latency_s",
        "ollama_eval_tokens",
        "ollama_eval_duration_s",
        "tokens_per_second",
        "rss_before_mb",
        "rss_after_mb",
        "answer_chars",
        "error",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", nargs="+", required=True)
    parser.add_argument("--questions", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--timeout-s", type=int, default=240)
    parser.add_argument("--num-predict", type=int, default=180)
    parser.add_argument("--max-questions", type=int, default=0)
    parser.add_argument("--prompt-mode", choices=["normal", "structured"], default="normal")
    args = parser.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    questions = read_questions(args.questions)
    if args.max_questions > 0:
        questions = questions[: args.max_questions]
    local_models = ollama_models()
    run_id = time.strftime("%Y%m%d_%H%M%S")

    csv_rows: list[dict[str, Any]] = []
    response_path = args.out_dir / "responses.jsonl"

    with response_path.open("w", encoding="utf-8") as response_file:
        for model in args.models:
            if model not in local_models:
                print(f"Warning: {model} was not found in `ollama list`; trying anyway.")
            model_size = local_models.get(model, {}).get("size", "unknown")

            for item in questions:
                prompt = build_prompt(item["question"], args.prompt_mode)
                rss_before = ollama_rss_mb()
                try:
                    result = generate(model, prompt, args.timeout_s, args.num_predict)
                    error = ""
                except Exception as exc:
                    result = {
                        "response": "",
                        "wall_latency_s": args.timeout_s,
                        "eval_count": 0,
                        "eval_duration": 0,
                    }
                    error = f"{type(exc).__name__}: {exc}"
                rss_after = ollama_rss_mb()

                eval_count = result.get("eval_count") or 0
                eval_duration_s = (result.get("eval_duration") or 0) / 1_000_000_000
                tokens_per_second = 0.0
                if eval_count and eval_duration_s:
                    tokens_per_second = round(eval_count / eval_duration_s, 2)

                answer = result.get("response", "").strip()
                record = {
                    "run_id": run_id,
                    "model": model,
                    "model_size": model_size,
                    "question_id": item["id"],
                    "category": item.get("category", ""),
                    "question": item["question"],
                    "expected_traits": item.get("expected_traits", []),
                    "answer": answer,
                    "wall_latency_s": result["wall_latency_s"],
                    "ollama_eval_tokens": eval_count,
                    "ollama_eval_duration_s": round(eval_duration_s, 4),
                    "tokens_per_second": tokens_per_second,
                    "rss_before_mb": rss_before,
                    "rss_after_mb": rss_after,
                    "raw_ollama": result,
                    "error": error,
                }
                response_file.write(json.dumps(record, ensure_ascii=False) + "\n")
                response_file.flush()

                csv_rows.append(
                    {
                        "run_id": run_id,
                        "model": model,
                        "model_size": model_size,
                        "question_id": item["id"],
                        "category": item.get("category", ""),
                        "wall_latency_s": result["wall_latency_s"],
                        "ollama_eval_tokens": eval_count,
                        "ollama_eval_duration_s": round(eval_duration_s, 4),
                        "tokens_per_second": tokens_per_second,
                        "rss_before_mb": rss_before,
                        "rss_after_mb": rss_after,
                        "answer_chars": len(answer),
                        "error": error,
                    }
                )

                print(
                    f"{model} | {item['id']} | "
                    f"{result['wall_latency_s']}s | {tokens_per_second} tok/s | "
                    f"RSS {rss_before}->{rss_after} MB"
                    + (f" | ERROR {error}" if error else ""),
                    flush=True,
                )

    write_csv(args.out_dir / "results.csv", csv_rows)
    print(f"\nWrote {args.out_dir / 'results.csv'}")
    print(f"Wrote {response_path}")


if __name__ == "__main__":
    main()
