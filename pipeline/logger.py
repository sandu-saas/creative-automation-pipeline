"""
logger.py
---------
Records a detailed run report after each pipeline execution.

Outputs:
  • logs/run_YYYY-MM-DD_HH-MM-SS.json  — full structured report
  • logs/runs_summary.csv              — append-only summary for trend tracking

Design decision: JSON for full detail (queryable by downstream tools),
CSV for at-a-glance trend tracking — maps directly to the client's
"gain actionable insights" business goal.
"""

import json
import csv
from datetime import datetime
from pathlib import Path


def create_run_report(
    brief: dict,
    product_results: list,
    start_time: datetime,
    end_time: datetime,
    logs_root: str,
) -> dict:
    """
    Build and save the full run report.

    Args:
        brief:           Parsed brief dict.
        product_results: List of per-product result dicts from the pipeline.
        start_time:      Pipeline start datetime.
        end_time:        Pipeline end datetime.
        logs_root:       Path to the logs/ folder.

    Returns:
        The complete report dict.
    """
    campaign = brief.get("campaign", {})
    duration_seconds = round((end_time - start_time).total_seconds(), 2)

    # Aggregate stats
    total_products = len(product_results)
    assets_reused = sum(1 for r in product_results if r.get("asset_reused", False))
    assets_generated = total_products - assets_reused
    total_creatives = sum(len(r.get("output_paths", {})) for r in product_results)
    compliance_passed = sum(
        1 for r in product_results
        if r.get("compliance", {}).get("overall_pass", True)
    )

    report = {
        "run_id": end_time.strftime("%Y%m%d_%H%M%S"),
        "timestamp": end_time.isoformat(),
        "duration_seconds": duration_seconds,
        "campaign": {
            "target_region": campaign.get("target_region", ""),
            "target_audience": campaign.get("target_audience", ""),
            "campaign_message": campaign.get("campaign_message", ""),
            "language": campaign.get("language", "en"),
        },
        "summary": {
            "total_products": total_products,
            "assets_reused": assets_reused,
            "assets_generated": assets_generated,
            "total_creatives_produced": total_creatives,
            "compliance_passed": compliance_passed,
            "compliance_failed": total_products - compliance_passed,
        },
        "products": product_results,
    }

    # ── Save JSON report ─────────────────────────────────────────────────────
    logs_path = Path(logs_root)
    logs_path.mkdir(parents=True, exist_ok=True)

    json_filename = f"run_{end_time.strftime('%Y-%m-%d_%H-%M-%S')}.json"
    json_path = logs_path / json_filename
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, default=str)

    # ── Append to CSV summary ────────────────────────────────────────────────
    csv_path = logs_path / "runs_summary.csv"
    _append_to_csv(csv_path, report)

    return report


def _append_to_csv(csv_path: Path, report: dict):
    """Append a one-line summary of this run to the rolling CSV."""
    fieldnames = [
        "run_id",
        "timestamp",
        "duration_seconds",
        "target_region",
        "target_audience",
        "campaign_message",
        "total_products",
        "assets_reused",
        "assets_generated",
        "total_creatives_produced",
        "compliance_passed",
        "compliance_failed",
    ]

    row = {
        "run_id": report["run_id"],
        "timestamp": report["timestamp"],
        "duration_seconds": report["duration_seconds"],
        "target_region": report["campaign"]["target_region"],
        "target_audience": report["campaign"]["target_audience"],
        "campaign_message": report["campaign"]["campaign_message"],
        **report["summary"],
    }

    write_header = not csv_path.exists()
    with open(csv_path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if write_header:
            writer.writeheader()
        writer.writerow(row)


def format_report_for_display(report: dict) -> str:
    """Return a human-readable summary of the run report for the Streamlit UI."""
    s = report["summary"]
    c = report["campaign"]
    lines = [
        f"**Run ID:** `{report['run_id']}`",
        f"**Duration:** {report['duration_seconds']}s",
        f"**Region:** {c['target_region']}",
        f"**Message:** \"{c['campaign_message']}\"",
        "",
        f"📦 Products processed: **{s['total_products']}**",
        f"♻️  Assets reused: **{s['assets_reused']}** | 🎨 Generated: **{s['assets_generated']}**",
        f"🖼️  Total creatives produced: **{s['total_creatives_produced']}**",
        f"✅ Compliance passed: **{s['compliance_passed']}** | ⚠️  Failed: **{s['compliance_failed']}**",
    ]
    return "\n".join(lines)
