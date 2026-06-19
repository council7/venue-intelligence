"""Day-of-week × event-type revenue heatmap."""

import plotly.graph_objects as go
import streamlit as st

from app.utils.constants import DAY_ORDER, ROSE, TYPE_DISPLAY


def render_day_type_heatmap(day_type_matrix: dict) -> None:
    cells = day_type_matrix.get("cells", [])
    if not cells:
        st.caption("Log more events across different nights to see day×type patterns.")
        return

    event_types = sorted({c["event_type"] for c in cells})
    days_present = [d for d in DAY_ORDER if any(c["day_of_week"] == d for c in cells)]

    z = []
    text = []
    for etype in event_types:
        row_vals = []
        row_text = []
        for day in days_present:
            match = next(
                (c for c in cells if c["event_type"] == etype and c["day_of_week"] == day),
                None,
            )
            if match:
                row_vals.append(match["avg_revenue"])
                suffix = " †" if match.get("low_confidence") else ""
                row_text.append(f"${match['avg_revenue']:,}{suffix}")
            else:
                row_vals.append(0)
                row_text.append("—")
        z.append(row_vals)
        text.append(row_text)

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
                [0, ROSE["bg"]],
                [0.5, ROSE["deep"]],
                [1, ROSE["primary"]],
            ],
            showscale=False,
            hovertemplate="%{y} on %{x}<br>Avg revenue: $%{z:,}<extra></extra>",
        )
    )
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"family": "Jost, sans-serif", "color": ROSE["text"], "size": 12},
        margin=dict(l=10, r=10, t=30, b=10),
        height=max(220, 50 * len(event_types) + 80),
        title={"text": "Best night by format", "font": {"size": 14, "color": ROSE["heading"]}},
    )
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(showgrid=False)

    st.plotly_chart(fig, use_container_width=True)
    st.caption("† directional only — fewer than 2 events in this cell.")
