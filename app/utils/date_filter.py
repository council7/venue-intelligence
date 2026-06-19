"""Filter agent results by date range and recompute derived fields."""

from datetime import date, timedelta

import pandas as pd

from agents.event_intelligence_agent import EventIntelligenceAgent


def filter_metrics_by_days(metrics: pd.DataFrame, days: int | None) -> pd.DataFrame:
    if days is None or metrics.empty:
        return metrics
    cutoff = pd.Timestamp(date.today() - timedelta(days=days))
    df = metrics.copy()
    df["date"] = pd.to_datetime(df["date"])
    return df[df["date"] >= cutoff].reset_index(drop=True)


def filter_agent_results(raw_results: dict, days: int | None) -> dict:
    """
    Return a view of agent results scoped to the selected date range.
    Recomputes derived fields only when the filter actually removes events.
    """
    if days is None:
        return {**raw_results, "date_range_days": None}

    metrics = filter_metrics_by_days(raw_results["metrics"], days)

    if metrics.empty:
        return {
            **raw_results,
            "metrics": metrics,
            "summary": {
                "event_count": 0,
                "total_attendance": 0,
                "total_sales": 0.0,
                "avg_spend_per_guest": 0.0,
                "best_event_name": "—",
                "best_event_sales": 0.0,
                "best_event_type": "",
                "weakest_event_name": "—",
                "weakest_event_sales": 0.0,
                "weakest_event_type": "",
            },
            "trends": {"window_days": days},
            "forecasts": [],
            "roi": {},
            "day_type_matrix": {"cells": [], "best_day_per_type": {}, "by_day": {}},
            "recommendations": [],
            "date_range_days": days,
        }

    full = raw_results["metrics"]
    same_scope = (
        len(metrics) == len(full)
        and set(metrics["event_id"]) == set(full["event_id"])
    )
    if same_scope:
        return {**raw_results, "metrics": metrics, "date_range_days": days}

    agent = EventIntelligenceAgent()
    agent.metrics = metrics
    insights = agent.derive_insights(window_days=days, use_llm=False)

    return {
        **raw_results,
        "metrics": metrics,
        **insights,
        "date_range_days": days,
    }
