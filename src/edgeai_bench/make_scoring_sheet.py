#!/usr/bin/env python3
"""Create a manual scoring sheet from benchmark response JSONL files."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path


def clean_answer(answer: str) -> tuple[str, str]:
    if "<think>" not in answer:
        return answer, "no"
    if "</think>" in answer:
        return answer.split("</think>", 1)[1].strip(), "yes_closed"
    return answer.strip(), "yes_unclosed"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--responses", nargs="+", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    args.out.parent.mkdir(parents=True, exist_ok=True)

    rows = []
    seen = set()
    for response_path in args.responses:
        with response_path.open("r", encoding="utf-8") as handle:
            for line in handle:
                if not line.strip():
                    continue
                item = json.loads(line)
                key = (item["model"], item["question_id"])
                if key in seen:
                    continue
                seen.add(key)
                clean, reasoning_leak = clean_answer(item.get("answer", ""))
                raw = item.get("raw_ollama", {})
                if not clean and raw.get("thinking"):
                    reasoning_leak = "thinking_only"
                rows.append(
                    {
                        "model": item["model"],
                        "question_id": item["question_id"],
                        "category": item.get("category", ""),
                        "question": item.get("question", ""),
                        "answer": clean,
                        "reasoning_leak": reasoning_leak,
                        "correctness_score_0_2": "",
                        "usefulness_score_0_2": "",
                        "hallucination_yes_no": "",
                        "notes": "",
                    }
                )

    fieldnames = [
        "model",
        "question_id",
        "category",
        "question",
        "answer",
        "reasoning_leak",
        "correctness_score_0_2",
        "usefulness_score_0_2",
        "hallucination_yes_no",
        "notes",
    ]
    with args.out.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Wrote {args.out} with {len(rows)} rows.")


if __name__ == "__main__":
    main()
