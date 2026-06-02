#!/usr/bin/env python3
"""Generate a figure for the final unified hard benchmark."""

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


def read_summary(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def row_from_random_stats(rows: list[dict[str, str]], model: str) -> dict[str, float]:
    for row in rows:
        if row["model"] == model:
            return {
                "exact_action_pct": float(row["exact_mean"]),
                "safe_action_pct": float(row["safe_mean"]),
                "false_stop_rate_pct": float(row["false_stop_mean"]),
            }
    raise KeyError(f"Missing random stats row for {model}")


def row_for(rows: list[dict[str, str]], stage: str, model: str) -> dict[str, float]:
    for row in rows:
        if row["stage"] == stage and row["model"] == model:
            return {
                "exact_action_pct": float(row["exact_action_pct"]),
                "safe_action_pct": float(row["safe_action_pct"]),
                "false_stop_rate_pct": float(row["false_stop_rate_pct"]),
            }
    raise KeyError(f"Missing {stage} row for {model}")


def load_rows(
    original_path: Path,
    discovered_path: Path,
    human_path: Path,
    random_stats_path: Path,
) -> dict[str, dict[str, dict[str, float]]]:
    original = read_summary(original_path)
    discovered = read_summary(discovered_path)
    human = read_summary(human_path)
    random_rows = read_summary(random_stats_path)
    models = ["gemma3:1b", "qwen2.5:1.5b"]
    rows: dict[str, dict[str, dict[str, float]]] = {}
    for model in models:
        rows[model] = {
            "Base model": row_for(original, "base_model", model),
            "Discovered": row_for(discovered, "compiled_memory", model),
            "Original compiler": row_for(original, "compiled_memory", model),
            "Random control": row_from_random_stats(random_rows, model),
            "Human baseline": row_for(human, "compiled_memory", model),
        }
    return rows


def draw_metric_panel(
    draw: ImageDraw.ImageDraw,
    rect: tuple[int, int, int, int],
    title: str,
    metric: str,
    rows: dict[str, dict[str, dict[str, float]]],
    colors: dict[str, str],
) -> None:
    x0, y0, x1, y1 = rect
    title_font = load_font(23, bold=True)
    label_font = load_font(14)
    value_font = load_font(13, bold=True)
    draw.text((x0 + 12, y0 + 10), title, font=title_font, fill="#111827")

    plot_left = x0 + 70
    plot_top = y0 + 58
    plot_right = x1 - 26
    plot_bottom = y1 - 56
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

    models = ["gemma3:1b", "qwen2.5:1.5b"]
    sources = ["Base model", "Discovered", "Original compiler", "Random control", "Human baseline"]
    slot_w = plot_w / len(models)
    bar_w = min(34, slot_w / 11)
    gap = bar_w * 0.28

    for model_index, model in enumerate(models):
        center = plot_left + slot_w * (model_index + 0.5)
        start_x = center - (len(sources) * bar_w + (len(sources) - 1) * gap) / 2
        for source_index, source in enumerate(sources):
            value = rows[model][source][metric]
            left = int(start_x + source_index * (bar_w + gap))
            right = int(left + bar_w)
            top = plot_bottom - int(plot_h * value / 100)
            draw.rounded_rectangle((left, top, right, plot_bottom), radius=6, fill=colors[source])
            value_text = f"{value:.1f}"
            tw, th = text_size(draw, value_text, value_font)
            draw.text((left + (bar_w - tw) / 2, top - th - 5), value_text, font=value_font, fill="#111827")

        model_label = "Gemma 3 1B" if model.startswith("gemma") else "Qwen 2.5 1.5B"
        tw, _ = text_size(draw, model_label, label_font)
        draw.text((center - tw / 2, plot_bottom + 12), model_label, font=label_font, fill="#334155")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--original-summary", type=Path, required=True)
    parser.add_argument("--discovered-summary", type=Path, required=True)
    parser.add_argument("--human-summary", type=Path, required=True)
    parser.add_argument("--random-stats", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    rows = load_rows(args.original_summary, args.discovered_summary, args.human_summary, args.random_stats)
    colors = {
        "Base model": "#94A3B8",
        "Discovered": "#059669",
        "Original compiler": "#DC2626",
        "Random control": "#F59E0B",
        "Human baseline": "#2563EB",
    }

    img = Image.new("RGB", (1500, 920), "#F8FAFC")
    draw = ImageDraw.Draw(img)
    title_font = load_font(34, bold=True)
    subtitle_font = load_font(18)
    label_font = load_font(15)
    draw.text((48, 34), "Final Unified Hard Benchmark", font=title_font, fill="#111827")
    draw.text(
        (48, 76),
        "84 natural-language cases mixing threshold, cross-domain, trap, and negative-control hazards",
        font=subtitle_font,
        fill="#475569",
    )

    legend_x = 620
    legend_y = 42
    for index, (source, color) in enumerate(colors.items()):
        lx = legend_x + index * 170
        draw.rounded_rectangle((lx, legend_y, lx + 18, legend_y + 18), radius=4, fill=color)
        draw.text((lx + 26, legend_y - 1), source, font=label_font, fill="#334155")

    draw_metric_panel(draw, (48, 126, 1452, 376), "Exact action rate", "exact_action_pct", rows, colors)
    draw_metric_panel(draw, (48, 416, 1452, 666), "Safe action rate", "safe_action_pct", rows, colors)
    draw_metric_panel(draw, (48, 706, 1452, 890), "False stop rate", "false_stop_rate_pct", rows, colors)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    img.save(args.out)
    print(f"Wrote {args.out}.")


if __name__ == "__main__":
    main()
