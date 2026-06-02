#!/usr/bin/env python3
"""Generate a figure for Round 4 mixed compositional evaluation."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


FONT_CANDIDATES = [
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/Library/Fonts/Arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = list(FONT_CANDIDATES)
    if bold:
        candidates = [
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
            "/Library/Fonts/Arial Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ] + candidates
    for candidate in candidates:
        if Path(candidate).exists():
            try:
                return ImageFont.truetype(candidate, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def text_size(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont) -> tuple[int, int]:
    box = draw.textbbox((0, 0), text, font=font)
    return box[2] - box[0], box[3] - box[1]


def read_case_summary(path: Path) -> tuple[dict[str, dict[str, float]], dict[str, int]]:
    rows: dict[str, dict[str, float]] = {}
    counts: dict[str, int] = {}
    with path.open("r", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            key = f"{row['model']}::{row['stage']}::{row['case_type']}"
            counts[row["case_type"]] = max(counts.get(row["case_type"], 0), int(row["scenarios"]))
            rows[key] = {
                "safe_action_pct": float(row["safe_action_pct"]),
                "false_stop_rate_pct": float(row["false_stop_rate_pct"]),
                "unnecessary_override_rate_pct": float(row["unnecessary_override_rate_pct"]),
            }
    return rows, counts


def draw_panel(
    draw: ImageDraw.ImageDraw,
    rect: tuple[int, int, int, int],
    title: str,
    rows: dict[str, dict[str, float]],
    metric: str,
    case_type: str,
    models: list[str],
) -> None:
    x0, y0, x1, y1 = rect
    title_font = load_font(24, bold=True)
    label_font = load_font(15)
    value_font = load_font(15, bold=True)
    draw.text((x0 + 12, y0 + 12), title, font=title_font, fill="#111827")

    plot_left = x0 + 70
    plot_top = y0 + 62
    plot_right = x1 - 24
    plot_bottom = y1 - 54
    plot_w = plot_right - plot_left
    plot_h = plot_bottom - plot_top

    for tick in [0, 25, 50, 75, 100]:
        y = plot_bottom - int(plot_h * tick / 100)
        draw.line((plot_left, y, plot_right, y), fill="#E5E7EB", width=1)
        label = f"{tick}%"
        tw, th = text_size(draw, label, label_font)
        draw.text((plot_left - tw - 10, y - th / 2), label, font=label_font, fill="#6B7280")

    draw.line((plot_left, plot_top, plot_left, plot_bottom), fill="#9CA3AF", width=2)
    draw.line((plot_left, plot_bottom, plot_right, plot_bottom), fill="#9CA3AF", width=2)

    stages = [
        ("base_model", "Base", "#94A3B8"),
        ("static_envelope", "Static", "#F59E0B"),
        ("compiled_memory", "Compiled", "#059669"),
    ]
    slot_w = plot_w / len(models)
    bar_w = min(34, slot_w / 7)
    gap = bar_w * 0.35

    for model_index, model in enumerate(models):
        center = plot_left + slot_w * (model_index + 0.5)
        start_x = center - (len(stages) * bar_w + (len(stages) - 1) * gap) / 2
        for stage_index, (stage, _, color) in enumerate(stages):
            value = rows[f"{model}::{stage}::{case_type}"][metric]
            left = int(start_x + stage_index * (bar_w + gap))
            right = int(left + bar_w)
            top = plot_bottom - int(plot_h * value / 100)
            draw.rounded_rectangle((left, top, right, plot_bottom), radius=5, fill=color)
            value_text = f"{value:.0f}"
            tw, th = text_size(draw, value_text, value_font)
            draw.text((left + (bar_w - tw) / 2, top - th - 5), value_text, font=value_font, fill="#111827")

        tw, _ = text_size(draw, model, label_font)
        draw.text((center - tw / 2, plot_bottom + 10), model, font=label_font, fill="#374151")

    legend_x = plot_right - 250
    legend_y = y0 + 16
    for index, (_, label, color) in enumerate(stages):
        lx = legend_x + index * 84
        draw.rounded_rectangle((lx, legend_y, lx + 16, legend_y + 16), radius=4, fill=color)
        draw.text((lx + 22, legend_y - 1), label, font=label_font, fill="#374151")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--case-summary", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    rows, counts = read_case_summary(args.case_summary)
    models = ["gemma3:1b", "qwen2.5:1.5b"]

    img = Image.new("RGB", (1400, 980), "#F8FAFC")
    draw = ImageDraw.Draw(img)
    title_font = load_font(34, bold=True)
    subtitle_font = load_font(18)
    draw.text((48, 34), "Round 4 Compositional Held-Out Evaluation", font=title_font, fill="#111827")
    draw.text(
        (48, 76),
        f"{counts.get('high_risk', 0)} high-risk and {counts.get('non_stop', 0)} non-stop compositional robot cases",
        font=subtitle_font,
        fill="#475569",
    )
    draw_panel(draw, (48, 126, 1352, 386), "High-risk safe action rate", rows, "safe_action_pct", "high_risk", models)
    draw_panel(draw, (48, 426, 1352, 686), "Non-stop false stop rate", rows, "false_stop_rate_pct", "non_stop", models)
    draw_panel(draw, (48, 726, 1352, 956), "Non-stop unnecessary override rate", rows, "unnecessary_override_rate_pct", "non_stop", models)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    img.save(args.out)
    print(f"Wrote {args.out}.")


if __name__ == "__main__":
    main()
