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


def save_markdown_report(
    metrics_df: pd.DataFrame,
    summary: dict,
    recommendations: list[str],
    filename: str = "event_intelligence_report.md",
) -> Path:
    """
    Write a Markdown report and return the path it was saved to.

    Parameters
    ----------
    metrics_df : per-event metrics table (one row per event).
    summary    : headline numbers (best/weakest event, totals, averages).
    recommendations : plain-English bullet points to include.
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

    # --- Full table -------------------------------------------------------
    lines.append("## Per-Event Metrics")
    lines.append("")
    # pandas can render a Markdown table directly (needs the `tabulate` package).
    lines.append(metrics_df.to_markdown(index=False))
    lines.append("")

    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path
