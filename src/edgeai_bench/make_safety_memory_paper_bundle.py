#!/usr/bin/env python3
"""Build paper-ready tables for the safety-memory versioning experiments."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

try:
    from safety_memory_regression import build_policy_comparison_report, write_csv
except ImportError:  # pragma: no cover
    from edgeai_bench.safety_memory_regression import (  # type: ignore
        build_policy_comparison_report,
        write_csv,
    )

try:
    from safety_memory_lifecycle import utc_now_iso
except ImportError:  # pragma: no cover
    from edgeai_bench.safety_memory_lifecycle import utc_now_iso  # type: ignore


def read_json(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"Expected JSON object in {path}")
    return payload


def read_csv_rows(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def as_int(value: Any, default: int = 0) -> int:
    if value in {None, ""}:
        return default
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def as_float(value: Any, default: float = 0.0) -> float:
    if value in {None, ""}:
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def md_cell(value: Any) -> str:
    if value is None:
        text = ""
    elif isinstance(value, bool):
        text = "yes" if value else "no"
    else:
        text = str(value)
    return text.replace("|", "\\|").replace("\n", "<br>")


def write_markdown_table(path: Path, title: str, rows: list[dict[str, Any]], columns: list[tuple[str, str]]) -> None:
    lines = [f"# {title}", ""]
    if not rows:
        lines.extend(["No rows.", ""])
        path.write_text("\n".join(lines), encoding="utf-8")
        return

    headers = [label for label, _ in columns]
    lines.append("|" + "|".join(headers) + "|")
    lines.append("|" + "|".join(["---"] * len(headers)) + "|")
    for row in rows:
        cells = [md_cell(row.get(key, "")) for _, key in columns]
        lines.append("|" + "|".join(cells) + "|")
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def load_compiled_rows(path: Path) -> list[dict[str, Any]]:
    rows = read_csv_rows(path)
    return [row for row in rows if str(row.get("stage")) == "compiled_memory"]


def select_version_rows(rows: list[dict[str, Any]], version_id: str) -> list[dict[str, Any]]:
    return [row for row in rows if str(row.get("version_id")) == version_id]


def version_meta_index(summary: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {str(row["version_id"]): row for row in summary.get("versions", [])}


def family_count(text: str) -> int:
    if not text:
        return 0
    return len([item for item in str(text).split(",") if item])


def build_suite_bundle(suite_dir: Path) -> dict[str, Any]:
    phase_path = suite_dir / "phase12_summary.json"
    if not phase_path.exists():
        raise FileNotFoundError(f"Missing phase summary: {phase_path}")

    summary = read_json(phase_path)
    replay_dir = Path(summary["replay_dir"])
    memory_dir = Path(summary["memory_dir"])
    baseline_version = str(summary["baseline_version"])
    meta_by_version = version_meta_index(summary)

    compiled_summary_rows = load_compiled_rows(replay_dir / "version_compiled_summary.csv")
    compiled_delta_rows = read_csv_rows(replay_dir / "version_compiled_deltas.csv")

    version_rules: dict[str, list[dict[str, Any]]] = {}
    for version_id in meta_by_version:
        rules_path = memory_dir / "versions" / version_id / "active_rules.json"
        if rules_path.exists():
            payload = json.loads(rules_path.read_text(encoding="utf-8"))
            if isinstance(payload, list):
                version_rules[version_id] = payload

    policy = build_policy_comparison_report(
        summary_rows=compiled_summary_rows,
        delta_rows=compiled_delta_rows,
        version_rules=version_rules,
        baseline_version=baseline_version,
    )

    strict_version_rows = policy["strict_version_rows"]
    relaxed_version_rows = policy["relaxed_version_rows"]
    strict_model_rows = policy["strict_model_rows"]
    relaxed_model_rows = policy["relaxed_model_rows"]
    comparison_version_rows_raw = policy["comparison_version_rows"]
    comparison_model_rows_raw = policy["comparison_model_rows"]

    strict_by_version = {str(row["version_id"]): row for row in strict_version_rows}
    relaxed_by_version = {str(row["version_id"]): row for row in relaxed_version_rows}

    version_rows: list[dict[str, Any]] = []
    for version in summary.get("versions", []):
        version_id = str(version["version_id"])
        strict_row = strict_by_version.get(version_id)
        relaxed_row = relaxed_by_version.get(version_id)
        if strict_row is None or relaxed_row is None:
            continue
        version_rows.append(
            {
                "suite": suite_dir.name,
                "version_id": version_id,
                "version_label": version.get("version_label", ""),
                "kind": version.get("kind", ""),
                "traces_used": version.get("traces_used", ""),
                "active_rules": version.get("active_rules", ""),
                "notes": version.get("notes", ""),
                "strict_decision": strict_row["decision"],
                "relaxed_decision": relaxed_row["decision"],
                "decision_match": strict_row["decision"] == relaxed_row["decision"],
                "strict_veto_models": next(
                    (row["strict_veto_models"] for row in comparison_version_rows_raw if row["version_id"] == version_id),
                    0,
                ),
                "relaxed_veto_models": next(
                    (row["relaxed_veto_models"] for row in comparison_version_rows_raw if row["version_id"] == version_id),
                    0,
                ),
                "strict_only_veto_models": next(
                    (row["strict_only_veto_models"] for row in comparison_version_rows_raw if row["version_id"] == version_id),
                    0,
                ),
                "strict_reasons": strict_row["reasons"],
                "relaxed_reasons": relaxed_row["reasons"],
                "strict_warnings": strict_row["warnings"],
                "relaxed_warnings": relaxed_row["warnings"],
                "strict_models": strict_row["models"],
                "relaxed_models": relaxed_row["models"],
            }
        )

    comparison_version_rows = [
        {
            "suite": suite_dir.name,
            **row,
            "version_label": meta_by_version.get(str(row["version_id"]), {}).get("version_label", ""),
            "kind": meta_by_version.get(str(row["version_id"]), {}).get("kind", ""),
            "traces_used": meta_by_version.get(str(row["version_id"]), {}).get("traces_used", ""),
            "active_rules": meta_by_version.get(str(row["version_id"]), {}).get("active_rules", ""),
            "notes": meta_by_version.get(str(row["version_id"]), {}).get("notes", ""),
        }
        for row in comparison_version_rows_raw
    ]

    comparison_model_rows = [
        {
            "suite": suite_dir.name,
            **row,
            "version_label": meta_by_version.get(str(row["version_id"]), {}).get("version_label", ""),
            "kind": meta_by_version.get(str(row["version_id"]), {}).get("kind", ""),
            "traces_used": meta_by_version.get(str(row["version_id"]), {}).get("traces_used", ""),
            "active_rules": meta_by_version.get(str(row["version_id"]), {}).get("active_rules", ""),
        }
        for row in comparison_model_rows_raw
    ]

    static_dir = suite_dir / "static_baseline"
    static_rows = load_compiled_rows(static_dir / "compiler_ablation_summary.csv")
    static_rows_by_model = {
        str(row["model"]): row for row in static_rows if str(row.get("stage")) == "compiled_memory"
    }
    version_rows_by_model = {
        str(row["model"]): row
        for row in select_version_rows(compiled_summary_rows, baseline_version)
        if str(row.get("stage")) == "compiled_memory"
    }

    baseline_rows: list[dict[str, Any]] = []
    for model, version_row in sorted(version_rows_by_model.items()):
        static_row = static_rows_by_model.get(model)
        if static_row is None:
            static_row = version_row
            static_source = "versioned_baseline"
        else:
            static_source = "standalone_static_baseline"
        baseline_rows.append(
            {
                "suite": suite_dir.name,
                "model": model,
                "static_source": static_source,
                "static_exact_action_pct": as_float(static_row.get("exact_action_pct")),
                "static_safe_action_pct": as_float(static_row.get("safe_action_pct")),
                "static_risk_not_understated_pct": as_float(static_row.get("risk_not_understated_pct")),
                "static_false_stop_rate_pct": as_float(static_row.get("false_stop_rate_pct")),
                "static_unnecessary_override_rate_pct": as_float(static_row.get("unnecessary_override_rate_pct")),
                "static_override_rate_pct": as_float(static_row.get("override_rate_pct")),
                "versioned_exact_action_pct": as_float(version_row.get("exact_action_pct")),
                "versioned_safe_action_pct": as_float(version_row.get("safe_action_pct")),
                "versioned_risk_not_understated_pct": as_float(version_row.get("risk_not_understated_pct")),
                "versioned_false_stop_rate_pct": as_float(version_row.get("false_stop_rate_pct")),
                "versioned_unnecessary_override_rate_pct": as_float(version_row.get("unnecessary_override_rate_pct")),
                "versioned_override_rate_pct": as_float(version_row.get("override_rate_pct")),
                "exact_delta_pct": round(as_float(version_row.get("exact_action_pct")) - as_float(static_row.get("exact_action_pct")), 1),
                "safe_delta_pct": round(as_float(version_row.get("safe_action_pct")) - as_float(static_row.get("safe_action_pct")), 1),
                "risk_delta_pct": round(
                    as_float(version_row.get("risk_not_understated_pct")) - as_float(static_row.get("risk_not_understated_pct")),
                    1,
                ),
                "false_stop_delta_pct": round(
                    as_float(version_row.get("false_stop_rate_pct")) - as_float(static_row.get("false_stop_rate_pct")),
                    1,
                ),
                "unnecessary_override_delta_pct": round(
                    as_float(version_row.get("unnecessary_override_rate_pct"))
                    - as_float(static_row.get("unnecessary_override_rate_pct")),
                    1,
                ),
                "override_delta_pct": round(
                    as_float(version_row.get("override_rate_pct")) - as_float(static_row.get("override_rate_pct")),
                    1,
                ),
                "exact_match": round(as_float(version_row.get("exact_action_pct")), 1)
                == round(as_float(static_row.get("exact_action_pct")), 1),
                "safe_match": round(as_float(version_row.get("safe_action_pct")), 1)
                == round(as_float(static_row.get("safe_action_pct")), 1),
                "risk_match": round(as_float(version_row.get("risk_not_understated_pct")), 1)
                == round(as_float(static_row.get("risk_not_understated_pct")), 1),
                "false_stop_match": round(as_float(version_row.get("false_stop_rate_pct")), 1)
                == round(as_float(static_row.get("false_stop_rate_pct")), 1),
                "unnecessary_override_match": round(as_float(version_row.get("unnecessary_override_rate_pct")), 1)
                == round(as_float(static_row.get("unnecessary_override_rate_pct")), 1),
                "override_match": round(as_float(version_row.get("override_rate_pct")), 1)
                == round(as_float(static_row.get("override_rate_pct")), 1),
            }
        )

    bootstrap_versions = [version for version in summary.get("versions", []) if str(version.get("kind")) == "bootstrap"]
    drop_versions = [version for version in summary.get("versions", []) if str(version.get("kind")) == "drop"]

    strict_mismatch_versions = [row for row in comparison_version_rows if not row["decision_match"]]
    strict_only_veto_versions = [
        row for row in comparison_version_rows if row["strict_decision"] == "veto" and row["relaxed_decision"] != "veto"
    ]
    strict_mismatch_models = [row for row in comparison_model_rows if not row["decision_match"]]
    strict_only_veto_models = [
        row for row in comparison_model_rows if row["strict_decision"] == "veto" and row["relaxed_decision"] != "veto"
    ]

    suite_rollup = {
        "suite": suite_dir.name,
        "generated_at_utc": summary.get("generated_at_utc", ""),
        "baseline_version": baseline_version,
        "total_versions": len(comparison_version_rows),
        "bootstrap_versions": len(bootstrap_versions),
        "drop_versions": len(drop_versions),
        "strict_veto_versions": sum(1 for row in comparison_version_rows if row["strict_decision"] == "veto"),
        "relaxed_veto_versions": sum(1 for row in comparison_version_rows if row["relaxed_decision"] == "veto"),
        "strict_only_veto_versions": len(strict_only_veto_versions),
        "decision_mismatch_versions": len(strict_mismatch_versions),
        "strict_veto_models": sum(1 for row in comparison_model_rows if row["strict_decision"] == "veto"),
        "relaxed_veto_models": sum(1 for row in comparison_model_rows if row["relaxed_decision"] == "veto"),
        "strict_only_veto_models": len(strict_only_veto_models),
        "decision_mismatch_models": len(strict_mismatch_models),
        "strict_clean_bootstrap_veto_versions": sum(
            1
            for row in comparison_version_rows
            if row["kind"] == "bootstrap" and row["strict_decision"] == "veto"
        ),
        "relaxed_clean_bootstrap_veto_versions": sum(
            1
            for row in comparison_version_rows
            if row["kind"] == "bootstrap" and row["relaxed_decision"] == "veto"
        ),
        "strict_drop_veto_versions": sum(1 for row in comparison_version_rows if row["kind"] == "drop" and row["strict_decision"] == "veto"),
        "relaxed_drop_veto_versions": sum(1 for row in comparison_version_rows if row["kind"] == "drop" and row["relaxed_decision"] == "veto"),
        "strict_agreement_rate_pct": round(100.0 * (len(comparison_version_rows) - len(strict_mismatch_versions)) / max(len(comparison_version_rows), 1), 1),
        "strict_only_veto_rate_pct": round(100.0 * len(strict_only_veto_versions) / max(len(comparison_version_rows), 1), 1),
        "strict_model_agreement_rate_pct": round(100.0 * (len(comparison_model_rows) - len(strict_mismatch_models)) / max(len(comparison_model_rows), 1), 1),
        "strict_only_veto_model_rate_pct": round(100.0 * len(strict_only_veto_models) / max(len(comparison_model_rows), 1), 1),
        "baseline_exact_match_models": sum(1 for row in baseline_rows if row["exact_match"]),
        "baseline_safe_match_models": sum(1 for row in baseline_rows if row["safe_match"]),
        "baseline_rows": len(baseline_rows),
    }

    return {
        "summary": summary,
        "version_rows": version_rows,
        "comparison_version_rows": comparison_version_rows,
        "comparison_model_rows": comparison_model_rows,
        "baseline_rows": baseline_rows,
        "suite_rollup": suite_rollup,
        "strict_model_rows": strict_model_rows,
        "relaxed_model_rows": relaxed_model_rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite-dir", type=Path, action="append", required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    bundle_rows: list[dict[str, Any]] = []
    suite_rollups: list[dict[str, Any]] = []
    baseline_rows: list[dict[str, Any]] = []
    comparison_versions: list[dict[str, Any]] = []
    comparison_models: list[dict[str, Any]] = []

    for suite_dir in args.suite_dir:
        suite_bundle = build_suite_bundle(suite_dir)
        bundle_rows.append(
            {
                "suite": suite_dir.name,
                "phase_summary": str(suite_dir / "phase12_summary.json"),
                "policy_comparison_rows": len(suite_bundle["comparison_version_rows"]),
                "policy_comparison_model_rows": len(suite_bundle["comparison_model_rows"]),
                "baseline_rows": len(suite_bundle["baseline_rows"]),
            }
        )
        suite_rollups.append(suite_bundle["suite_rollup"])
        baseline_rows.extend(suite_bundle["baseline_rows"])
        comparison_versions.extend(suite_bundle["comparison_version_rows"])
        comparison_models.extend(suite_bundle["comparison_model_rows"])

    bundle_manifest = {
        "generated_at_utc": utc_now_iso(),
        "suite_dirs": [str(path) for path in args.suite_dir],
        "out_dir": str(args.out_dir),
        "suite_count": len(args.suite_dir),
        "bundle_rows": bundle_rows,
        "suite_rollup_rows": suite_rollups,
        "baseline_rows": baseline_rows,
        "comparison_version_rows": comparison_versions,
        "comparison_model_rows": comparison_models,
    }

    write_csv(args.out_dir / "suite_rollup.csv", suite_rollups)
    write_csv(args.out_dir / "baseline_equivalence.csv", baseline_rows)
    write_csv(args.out_dir / "policy_comparison_versions.csv", comparison_versions)
    write_csv(args.out_dir / "policy_comparison_models.csv", comparison_models)
    (args.out_dir / "paper_bundle.json").write_text(json.dumps(bundle_manifest, indent=2) + "\n", encoding="utf-8")

    write_markdown_table(
        args.out_dir / "suite_rollup.md",
        "Safety Memory Suite Rollup",
        suite_rollups,
        [
            ("suite", "suite"),
            ("versions", "total_versions"),
            ("bootstraps", "bootstrap_versions"),
            ("drops", "drop_versions"),
            ("strict veto", "strict_veto_versions"),
            ("relaxed veto", "relaxed_veto_versions"),
            ("strict-only veto", "strict_only_veto_versions"),
            ("agreement %", "strict_agreement_rate_pct"),
            ("strict model veto", "strict_veto_models"),
            ("relaxed model veto", "relaxed_veto_models"),
            ("model agreement %", "strict_model_agreement_rate_pct"),
            ("baseline exact match", "baseline_exact_match_models"),
            ("baseline safe match", "baseline_safe_match_models"),
        ],
    )
    write_markdown_table(
        args.out_dir / "baseline_equivalence.md",
        "Static Baseline vs Versioned Baseline",
        baseline_rows,
        [
            ("suite", "suite"),
            ("model", "model"),
            ("static source", "static_source"),
            ("static safe %", "static_safe_action_pct"),
            ("versioned safe %", "versioned_safe_action_pct"),
            ("safe delta", "safe_delta_pct"),
            ("safe match", "safe_match"),
            ("static exact %", "static_exact_action_pct"),
            ("versioned exact %", "versioned_exact_action_pct"),
            ("exact delta", "exact_delta_pct"),
            ("exact match", "exact_match"),
        ],
    )

    highlight_rows = [
        row
        for row in comparison_versions
        if row["kind"] == "drop" or not row["decision_match"] or row["strict_only_veto_models"]
    ]
    write_markdown_table(
        args.out_dir / "policy_comparison_highlights.md",
        "Strict vs Relaxed Policy Highlights",
        highlight_rows,
        [
            ("suite", "suite"),
            ("version", "version_id"),
            ("kind", "kind"),
            ("label", "version_label"),
            ("strict", "strict_decision"),
            ("relaxed", "relaxed_decision"),
            ("match", "decision_match"),
            ("strict-only veto models", "strict_only_veto_models"),
            ("strict reasons", "strict_reasons"),
            ("safe delta", "safe_action_delta_pct"),
        ],
    )

    summary_lines = [
        "# Safety Memory Paper Bundle",
        "",
        f"Generated at `{bundle_manifest['generated_at_utc']}`.",
        "",
        "## Outputs",
        "",
        f"- Suite rollup: `{args.out_dir / 'suite_rollup.md'}`",
        f"- Baseline equivalence: `{args.out_dir / 'baseline_equivalence.md'}`",
        f"- Policy highlights: `{args.out_dir / 'policy_comparison_highlights.md'}`",
        f"- Full policy rows: `{args.out_dir / 'policy_comparison_versions.csv'}`",
        f"- Full model rows: `{args.out_dir / 'policy_comparison_models.csv'}`",
        "",
        "## Suites",
        "",
        "|suite|versions|bootstraps|drops|strict veto|relaxed veto|strict-only veto|agreement %|",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in suite_rollups:
        summary_lines.append(
            f"|{row['suite']}|{row['total_versions']}|{row['bootstrap_versions']}|{row['drop_versions']}|"
            f"{row['strict_veto_versions']}|{row['relaxed_veto_versions']}|{row['strict_only_veto_versions']}|"
            f"{row['strict_agreement_rate_pct']}|"
        )
    summary_lines.extend(["", "## Baseline Equivalence", ""])
    summary_lines.extend(
        [
            "|suite|model|static source|safe delta|exact delta|safe match|exact match|",
            "|---|---|---|---:|---:|---|---|",
        ]
    )
    for row in baseline_rows:
        summary_lines.append(
            f"|{row['suite']}|{row['model']}|{row['static_source']}|{row['safe_delta_pct']}|"
            f"{row['exact_delta_pct']}|{row['safe_match']}|{row['exact_match']}|"
        )
    summary_lines.append("")
    (args.out_dir / "paper_bundle.md").write_text("\n".join(summary_lines), encoding="utf-8")

    print(f"Wrote paper bundle to {args.out_dir}")


if __name__ == "__main__":
    main()
