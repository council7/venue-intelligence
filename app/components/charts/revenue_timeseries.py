"""Weekly revenue time-series chart."""

from datetime import date, timedelta

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app.components.chart_card import render_chart_section
from app.utils.constants import ROSE


def render_revenue_timeseries(metrics: pd.DataFrame, weeks: int = 12) -> None:
    if metrics.empty:
        st.caption("No revenue data for this period.")
        return

    df = metrics.copy()
    df["date"] = pd.to_datetime(df["date"])
    cutoff = pd.Timestamp(date.today() - timedelta(weeks=weeks * 7))
    df = df[df["date"] >= cutoff]

    if df.empty:
        st.caption("No revenue data for this period.")
        return

    df["week"] = df["date"].dt.to_period("W").astype(str)
    weekly = (
        df.groupby("week", as_index=False)["total_sales"]
        .sum()
        .tail(weeks)
    )

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=weekly["week"],
            y=weekly["total_sales"],
            mode="lines+markers",
            line={"color": ROSE["primary"], "width": 2},
            marker={"size": 6, "color": ROSE["primary"]},
            fill="tozeroy",
            fillcolor="rgba(201, 107, 126, 0.15)",
            hovertemplate="Week %{x}<br>Revenue: $%{y:,.0f}<extra></extra>",
        )
    )
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"family": "Jost, sans-serif", "color": ROSE["text"], "size": 12},
        margin=dict(l=8, r=8, t=8, b=8),
        height=260,
        xaxis={"showgrid": False, "tickangle": -30},
        yaxis={"showgrid": True, "gridcolor": "rgba(201,107,126,0.12)", "tickprefix": "$", "tickformat": ",.0f"},
    )

    def _plot() -> None:
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

    render_chart_section(f"Revenue Trend · Last {weeks} weeks", _plot)
