"""Day-of-week × event-type heatmap showing relative performance (%)."""

import plotly.graph_objects as go
import streamlit as st

from app.components.chart_card import render_chart_section
from app.utils.constants import DAY_ORDER, ROSE, TYPE_DISPLAY


def render_day_type_heatmap(day_type_matrix: dict) -> None:
    cells = day_type_matrix.get("cells", [])
    if not cells:
        st.caption("Log more events across different nights to see day × format patterns.")
        return

    event_types = sorted({c["event_type"] for c in cells})
    days_present = [d for d in DAY_ORDER if any(c["day_of_week"] == d for c in cells)]

    # Build raw revenue matrix
    raw: list[list[float]] = []
    low_conf: list[list[bool]] = []
    for etype in event_types:
        row_vals: list[float] = []
        row_lc: list[bool] = []
        for day in days_present:
            match = next(
                (c for c in cells if c["event_type"] == etype and c["day_of_week"] == day),
                None,
            )
            if match:
                row_vals.append(float(match["avg_revenue"]))
                row_lc.append(bool(match.get("low_confidence", False)))
            else:
                row_vals.append(0.0)
                row_lc.append(False)
        raw.append(row_vals)
        low_conf.append(row_lc)

    # Convert to relative % of the overall max cell
    all_vals = [v for row in raw for v in row]
    max_val = max(all_vals) if all_vals else 1.0

    z: list[list[float]] = []
    text: list[list[str]] = []
    for r_idx, row in enumerate(raw):
        z_row: list[float] = []
        t_row: list[str] = []
        for c_idx, v in enumerate(row):
            pct = round(v / max_val * 100) if max_val > 0 else 0
            z_row.append(float(pct))
            suffix = " †" if low_conf[r_idx][c_idx] else ""
            t_row.append(f"{pct}%{suffix}" if v > 0 else "—")
        z.append(z_row)
        text.append(t_row)

    y_labels = [TYPE_DISPLAY.get(t, t.replace("_", " ").title()) for t in event_types]
    x_labels = [d[:3] for d in days_present]

    fig = go.Figure(
        data=go.Heatmap(
            z=z,
            x=x_labels,
            y=y_labels,
            text=text,
            texttemplate="%{text}",
            textfont={"size": 11, "color": "#ede0e5"},
            colorscale=[
                [0.0,  "rgba(15,11,18,1)"],
                [0.35, ROSE["deep"]],
                [1.0,  ROSE["primary"]],
            ],
            zmin=0,
            zmax=100,
            showscale=True,
            colorbar=dict(
                title=dict(text="% of peak", font=dict(size=10, color=ROSE["muted"])),
                tickfont=dict(size=9, color=ROSE["muted"]),
                ticksuffix="%",
                thickness=10,
                len=0.85,
                outlinewidth=0,
                bgcolor="rgba(0,0,0,0)",
            ),
            hovertemplate="%{y} on %{x}<br>%{text} of peak revenue<extra></extra>",
        )
    )
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"family": "Jost, sans-serif", "color": ROSE["text"], "size": 12},
        margin=dict(l=8, r=52, t=8, b=8),
        height=max(240, 52 * len(event_types) + 60),
    )
    fig.update_xaxes(showgrid=False, side="bottom")
    fig.update_yaxes(showgrid=False)

    def _plot() -> None:
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

    render_chart_section("Best Night by Format", _plot)
    if any(low_conf[r][c] for r in range(len(low_conf)) for c in range(len(low_conf[r]))):
        st.caption("† directional only — fewer than 2 events in this cell.")
