"""
reports/report_generator.py
----------------------------
Turns the Event Intelligence Agent's results into a clean Markdown report
saved on disk. The dashboard shows numbers on screen; this file gives the
owner something they can read, print, or email.

Kept deliberately simple: it takes a metrics DataFrame plus a summary dict and
writes a formatted .md file. No business logic lives here — just formatting.
"""

from datetime import datetime
from pathlib import Path
import pandas as pd

from database.db import REPORTS_DIR


_DAY_SPREAD_CALLOUT = 1.5  # surface a day-effect note when best ≥ this × worst


def _day_type_section(matrix: dict) -> list[str]:
    """Render the day-of-week × event-type block as Markdown lines."""
    lines: list[str] = ["## Best Night by Event Type", ""]

    best = matrix.get("best_day_per_type", {})
    # Sort formats by their best-night revenue, strongest first.
    ordered = sorted(best.items(), key=lambda kv: kv[1]["avg_revenue"], reverse=True)

    lines.append("| Event type | Best night | Avg revenue | Confidence |")
    lines.append("|:-----------|:-----------|------------:|:-----------|")
    for etype, info in ordered:
        # n=1 cells (or single-day formats below the floor) are directional only.
        if info["low_confidence"]:
            confidence = f"⚠️ directional (n={info['n']})"
        elif info["days_observed"] == 1:
            confidence = f"single-day format (n={info['n']})"
        else:
            confidence = f"n={info['n']}"
        lines.append(
            f"| {etype} | {info['best_day']} | "
            f"${info['avg_revenue']:,} | {confidence} |"
        )
    lines.append("")

    # Day-effect callouts: only formats observed on multiple days carry a real,
    # de-confounded day signal worth acting on.
    callouts = [
        (etype, info)
        for etype, info in ordered
        if info.get("day_spread_x") and info["day_spread_x"] >= _DAY_SPREAD_CALLOUT
    ]
    if callouts:
        lines.append("**Day-of-week effects** (same format, different night):")
        for etype, info in callouts:
            lines.append(
                f"- **{etype}** earns ~{info['day_spread_x']}× more on its best "
                f"night ({info['best_day']}) than its weakest — schedule it on "
                f"{info['best_day']}."
            )
        lines.append("")

    # Day marginal: which nights perform regardless of format.
    by_day = matrix.get("by_day", {})
    if by_day:
        lines.append("**Revenue by night** (all formats):")
        lines.append("")
        lines.append("| Night | Avg revenue | Avg occupancy | Events |")
        lines.append("|:------|------------:|--------------:|-------:|")
        for day, vals in by_day.items():
            lines.append(
                f"| {day} | ${vals['avg_revenue']:,} | "
                f"{vals['avg_occupancy_pct']:.0f}% | {vals['n']} |"
            )
        lines.append("")

    return lines


def save_markdown_report(
    metrics_df: pd.DataFrame,
    summary: dict,
    recommendations: list[str],
    day_type_matrix: dict | None = None,
    filename: str = "event_intelligence_report.md",
) -> Path:
    """
    Write a Markdown report and return the path it was saved to.

    Parameters
    ----------
    metrics_df : per-event metrics table (one row per event).
    summary    : headline numbers (best/weakest event, totals, averages).
    recommendations : plain-English bullet points to include.
    day_type_matrix : optional output of
        EventIntelligenceAgent.compute_day_type_matrix(). When provided, a
        "Best Night by Event Type" section is added.
    """
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = REPORTS_DIR / filename

    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M")

    # Build the document as a list of lines, then join. Easy to read and tweak.
    lines: list[str] = []
    lines.append("# Event Intelligence Report")
    lines.append(f"_Generated {generated_at}_")
    lines.append("")

    # --- Headline summary -------------------------------------------------
    lines.append("## Summary")
    lines.append(f"- **Events analyzed:** {summary['event_count']}")
    lines.append(f"- **Total attendance:** {summary['total_attendance']:,} guests")
    lines.append(f"- **Total sales:** ${summary['total_sales']:,.0f}")
    lines.append(f"- **Average spend per guest:** ${summary['avg_spend_per_guest']:.2f}")
    lines.append(
        f"- **Best performing event:** {summary['best_event_name']} "
        f"(${summary['best_event_sales']:,.0f} in sales)"
    )
    lines.append(
        f"- **Weakest performing event:** {summary['weakest_event_name']} "
        f"(${summary['weakest_event_sales']:,.0f} in sales)"
    )
    lines.append("")

    # --- Recommendations --------------------------------------------------
    lines.append("## Recommendations")
    for rec in recommendations:
        lines.append(f"- {rec}")
    lines.append("")

    # --- Day-of-week × event-type ----------------------------------------
    if day_type_matrix:
        lines.extend(_day_type_section(day_type_matrix))

    # --- Full table -------------------------------------------------------
    lines.append("## Per-Event Metrics")
    lines.append("")
    # pandas can render a Markdown table directly (needs the `tabulate` package).
    lines.append(metrics_df.to_markdown(index=False))
    lines.append("")

    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path
