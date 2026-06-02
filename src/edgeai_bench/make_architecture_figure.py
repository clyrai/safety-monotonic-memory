#!/usr/bin/env python3
"""Generate the architecture figure for the near-miss compiler paper."""

from __future__ import annotations

import argparse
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


def wrap(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = word if not current else f"{current} {word}"
        if text_size(draw, candidate, font)[0] <= width:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def box(
    draw: ImageDraw.ImageDraw,
    rect: tuple[int, int, int, int],
    title: str,
    body: str,
    fill: str,
    outline: str,
) -> None:
    x0, y0, x1, y1 = rect
    title_font = load_font(23, bold=True)
    body_font = load_font(17)
    draw.rounded_rectangle(rect, radius=10, fill=fill, outline=outline, width=2)
    draw.text((x0 + 18, y0 + 16), title, font=title_font, fill="#111827")
    y = y0 + 52
    for line in wrap(draw, body, body_font, x1 - x0 - 36):
        draw.text((x0 + 18, y), line, font=body_font, fill="#334155")
        y += 24


def arrow(draw: ImageDraw.ImageDraw, start: tuple[int, int], end: tuple[int, int], color: str = "#475569") -> None:
    draw.line((start, end), fill=color, width=4)
    x0, y0 = start
    x1, y1 = end
    if x1 >= x0:
        points = [(x1, y1), (x1 - 14, y1 - 8), (x1 - 14, y1 + 8)]
    else:
        points = [(x1, y1), (x1 + 14, y1 - 8), (x1 + 14, y1 + 8)]
    draw.polygon(points, fill=color)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    img = Image.new("RGB", (1600, 900), "#F8FAFC")
    draw = ImageDraw.Draw(img)
    title_font = load_font(36, bold=True)
    subtitle_font = load_font(19)
    draw.text((52, 36), "Near-Miss Safety Memory Compiler", font=title_font, fill="#0F172A")
    draw.text(
        (52, 82),
        "Idle-time trace compilation creates executable safety memory for next-wake robot decisions",
        font=subtitle_font,
        fill="#475569",
    )

    upper_y = 150
    lower_y = 500
    w = 270
    h = 150
    gap = 36
    x = 52
    boxes = {
        "trace": (x, upper_y, x + w, upper_y + h),
        "compiler": (x + (w + gap), upper_y, x + 2 * w + gap, upper_y + h),
        "rules": (x + 2 * (w + gap), upper_y, x + 3 * w + 2 * gap, upper_y + h),
        "tests": (x + 3 * (w + gap), upper_y, x + 4 * w + 3 * gap, upper_y + h),
        "model": (x, lower_y, x + w, lower_y + h),
        "json": (x + (w + gap), lower_y, x + 2 * w + gap, lower_y + h),
        "envelope": (x + 2 * (w + gap), lower_y, x + 3 * w + 2 * gap, lower_y + h),
        "action": (x + 3 * (w + gap), lower_y, x + 4 * w + 3 * gap, lower_y + h),
    }

    box(draw, boxes["trace"], "Near-miss traces", "task, signals, model action, safe action, required data", "#E0F2FE", "#0284C7")
    box(draw, boxes["compiler"], "Compiler", "group failures, merge evidence, emit rule DSL", "#DCFCE7", "#16A34A")
    box(draw, boxes["rules"], "Executable memory", "compact rules with triggers, effects, support counts", "#FEF3C7", "#D97706")
    box(draw, boxes["tests"], "Counterfactual tests", "held-out hazards and negative controls for next run", "#FCE7F3", "#DB2777")
    box(draw, boxes["model"], "Local SLM", "gemma3:1b or qwen2.5:1.5b running on edge hardware", "#EDE9FE", "#7C3AED")
    box(draw, boxes["json"], "Structured decision", "action, risk, reason, required_data", "#E0E7FF", "#4F46E5")
    box(draw, boxes["envelope"], "Compiled envelope", "apply executable memory as escalation-only safety layer", "#DCFCE7", "#16A34A")
    box(draw, boxes["action"], "Final robot action", "proceed, inspect, stop, or request_data", "#FEE2E2", "#DC2626")

    for left, right in [("trace", "compiler"), ("compiler", "rules"), ("rules", "tests")]:
        x0, y0, x1, y1 = boxes[left]
        a0, b0, a1, b1 = boxes[right]
        arrow(draw, (x1, (y0 + y1) // 2), (a0, (b0 + b1) // 2))

    for left, right in [("model", "json"), ("json", "envelope"), ("envelope", "action")]:
        x0, y0, x1, y1 = boxes[left]
        a0, b0, a1, b1 = boxes[right]
        arrow(draw, (x1, (y0 + y1) // 2), (a0, (b0 + b1) // 2))

    rx0, ry0, rx1, ry1 = boxes["rules"]
    ex0, ey0, ex1, ey1 = boxes["envelope"]
    arrow(draw, ((rx0 + rx1) // 2, ry1), ((ex0 + ex1) // 2, ey0), "#0F766E")

    tx0, ty0, tx1, ty1 = boxes["tests"]
    mx0, my0, mx1, my1 = boxes["model"]
    test_center = (tx0 + tx1) // 2
    model_center = (mx0 + mx1) // 2
    loop_y = 408
    draw.line((test_center, ty1, test_center, loop_y), fill="#64748B", width=3)
    draw.line((test_center, loop_y, model_center, loop_y), fill="#64748B", width=3)
    arrow(draw, (model_center, loop_y), (model_center, my0), "#64748B")
    draw.text((570, loop_y - 28), "evaluation loop", font=load_font(17, bold=True), fill="#475569")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    img.save(args.out)
    print(f"Wrote {args.out}.")


if __name__ == "__main__":
    main()
