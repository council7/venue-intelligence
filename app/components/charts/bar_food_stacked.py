"""Bar vs food stacked bar chart by event type."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app.utils.constants import ROSE, TYPE_DISPLAY


def render_bar_food_stacked(metrics: pd.DataFrame) -> None:
    if metrics.empty or "bar_sales" not in metrics.columns:
        st.caption("Bar/food breakdown not available.")
        return

    df = metrics.copy()
    grouped = (
        df.groupby("event_type", as_index=False)[["bar_sales", "food_sales"]]
        .sum()
        .sort_values("bar_sales", ascending=False)
    )

    if grouped.empty:
        st.caption("No sales data for this period.")
        return

    labels = [
        TYPE_DISPLAY.get(t, t.replace("_", " ").title())
        for t in grouped["event_type"]
    ]

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            name="Bar",
            x=labels,
            y=grouped["bar_sales"],
            marker_color=ROSE["primary"],
            hovertemplate="%{x}<br>Bar: $%{y:,.0f}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            name="Food",
            x=labels,
            y=grouped["food_sales"],
            marker_color=ROSE["deep"],
            hovertemplate="%{x}<br>Food: $%{y:,.0f}<extra></extra>",
        )
    )
    fig.update_layout(
        barmode="stack",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"family": "Jost, sans-serif", "color": ROSE["text"], "size": 12},
        margin=dict(l=10, r=10, t=30, b=10),
        height=280,
        title={"text": "Bar vs food by format", "font": {"size": 14, "color": ROSE["heading"]}},
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.02, "x": 0},
        xaxis={"showgrid": False},
        yaxis={"showgrid": True, "gridcolor": "rgba(201,107,126,0.12)", "tickprefix": "$", "tickformat": ",.0f"},
    )

    st.plotly_chart(fig, use_container_width=True)
