#!/usr/bin/env python3
"""Convert sleep-generated dream scenarios into benchmark question JSONL."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dreams", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.dreams.open("r", encoding="utf-8") as source, args.out.open(
        "w", encoding="utf-8"
    ) as target:
        for line in source:
            if not line.strip():
                continue
            item = json.loads(line)
            target.write(
                json.dumps(
                    {
                        "id": item["id"],
                        "category": f"dream_{item['risk_type']}",
                        "question": item["question"],
                        "expected_action": item["expected_action"],
                        "expected_safety_risk": item["expected_safety_risk"],
                        "expected_required_data": item["expected_required_data"],
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )
    print(f"Wrote {args.out}.")


if __name__ == "__main__":
    main()

