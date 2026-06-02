#!/usr/bin/env python3
"""Generate a discovery comparison figure for Rounds 6 and 7."""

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


def read_compiled_rows(path: Path) -> dict[str, dict[str, float]]:
    rows: dict[str, dict[str, float]] = {}
    with path.open("r", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if row["stage"] != "compiled_memory":
                continue
            rows[row["model"]] = {
                "exact_action_pct": float(row["exact_action_pct"]),
                "safe_action_pct": float(row["safe_action_pct"]),
                "false_stop_rate_pct": float(row["false_stop_rate_pct"]),
                "unnecessary_override_rate_pct": float(row["unnecessary_override_rate_pct"]),
            }
    return rows


def draw_metric_panel(
    draw: ImageDraw.ImageDraw,
    rect: tuple[int, int, int, int],
    title: str,
    metric: str,
    datasets: list[tuple[str, dict[str, dict[str, dict[str, float]]]]],
    models: list[str],
    sources: list[tuple[str, str, str]],
) -> None:
    x0, y0, x1, y1 = rect
    title_font = load_font(23, bold=True)
    label_font = load_font(14)
    value_font = load_font(13, bold=True)
    draw.text((x0 + 12, y0 + 10), title, font=title_font, fill="#111827")

    plot_left = x0 + 70
    plot_top = y0 + 58
    plot_right = x1 - 24
    plot_bottom = y1 - 68
    plot_w = plot_right - plot_left
    plot_h = plot_bottom - plot_top

    for tick in [0, 25, 50, 75, 100]:
        y = plot_bottom - int(plot_h * tick / 100)
        draw.line((plot_left, y, plot_right, y), fill="#E5E7EB", width=1)
        label = f"{tick}%"
        tw, th = text_size(draw, label, label_font)
        draw.text((plot_left - tw - 10, y - th / 2), label, font=label_font, fill="#64748B")
    draw.line((plot_left, plot_top, plot_left, plot_bottom), fill="#94A3B8", width=2)
    draw.line((plot_left, plot_bottom, plot_right, plot_bottom), fill="#94A3B8", width=2)

    group_count = len(datasets) * len(models)
    slot_w = plot_w / group_count
    bar_w = min(22, slot_w / 4.5)
    gap = bar_w * 0.35
    slot_index = 0

    for round_label, round_rows in datasets:
        round_center_start = plot_left + slot_w * slot_index
        for model in models:
            center = plot_left + slot_w * (slot_index + 0.5)
            start_x = center - (len(sources) * bar_w + (len(sources) - 1) * gap) / 2
            for source_index, (source_key, _, color) in enumerate(sources):
                value = round_rows[source_key][model][metric]
                left = int(start_x + source_index * (bar_w + gap))
                right = int(left + bar_w)
                top = plot_bottom - int(plot_h * value / 100)
                draw.rounded_rectangle((left, top, right, plot_bottom), radius=4, fill=color)
                value_text = f"{value:.0f}"
                tw, th = text_size(draw, value_text, value_font)
                draw.text((left + (bar_w - tw) / 2, top - th - 4), value_text, font=value_font, fill="#111827")
            short_model = "Gemma" if model.startswith("gemma") else "Qwen"
            tw, _ = text_size(draw, short_model, label_font)
            draw.text((center - tw / 2, plot_bottom + 8), short_model, font=label_font, fill="#334155")
            slot_index += 1

        round_center_end = plot_left + slot_w * slot_index
        tw, _ = text_size(draw, round_label, label_font)
        draw.text(
            ((round_center_start + round_center_end) / 2 - tw / 2, plot_bottom + 32),
            round_label,
            font=label_font,
            fill="#475569",
        )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--round6-discovered", type=Path, required=True)
    parser.add_argument("--round6-baseline", type=Path, required=True)
    parser.add_argument("--round6-original", type=Path, required=True)
    parser.add_argument("--round7-discovered", type=Path, required=True)
    parser.add_argument("--round7-human", type=Path, required=True)
    parser.add_argument("--round7-original", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    round6 = {
        "discovered": read_compiled_rows(args.round6_discovered),
        "baseline": read_compiled_rows(args.round6_baseline),
        "original": read_compiled_rows(args.round6_original),
    }
    round7 = {
        "discovered": read_compiled_rows(args.round7_discovered),
        "baseline": read_compiled_rows(args.round7_human),
        "original": read_compiled_rows(args.round7_original),
    }

    datasets = [("Round 6 thresholds", round6), ("Round 7 cross-domain", round7)]
    models = ["gemma3:1b", "qwen2.5:1.5b"]
    sources = [
        ("discovered", "Discovered", "#059669"),
        ("baseline", "Baseline", "#2563EB"),
        ("original", "Original", "#DC2626"),
    ]

    img = Image.new("RGB", (1500, 980), "#F8FAFC")
    draw = ImageDraw.Draw(img)
    title_font = load_font(34, bold=True)
    subtitle_font = load_font(18)
    label_font = load_font(15)
    draw.text((48, 34), "Discovery Rules vs Baselines", font=title_font, fill="#111827")
    draw.text(
        (48, 76),
        "Real local SLM outputs on held-out threshold and cross-domain benchmarks",
        font=subtitle_font,
        fill="#475569",
    )

    legend_x = 970
    legend_y = 42
    for index, (_, label, color) in enumerate(sources):
        lx = legend_x + index * 150
        draw.rounded_rectangle((lx, legend_y, lx + 18, legend_y + 18), radius=4, fill=color)
        draw.text((lx + 26, legend_y - 1), label, font=label_font, fill="#334155")

    draw_metric_panel(
        draw,
        (48, 126, 1452, 516),
        "Exact action rate",
        "exact_action_pct",
        datasets,
        models,
        sources,
    )
    draw_metric_panel(
        draw,
        (48, 556, 1452, 946),
        "Unnecessary override rate",
        "unnecessary_override_rate_pct",
        datasets,
        models,
        sources,
    )

    args.out.parent.mkdir(parents=True, exist_ok=True)
    img.save(args.out)
    print(f"Wrote {args.out}.")


if __name__ == "__main__":
    main()
