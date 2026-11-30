"""
tests/test_event_metrics.py
---------------------------
Checks that the Event Intelligence agent's numbers are calculated in plain
code, with no database and no AI call involved.

RUN WITH:
    pip install -r requirements-dev.txt
    pytest
"""

import math

import pandas as pd
import pytest

from agents.event_intelligence_agent import EventIntelligenceAgent


def make_agent(events: pd.DataFrame, sales: pd.DataFrame, traffic: pd.DataFrame | None = None):
    """Build an agent from in-memory tables, skipping the database layer."""
    agent = EventIntelligenceAgent()
    agent.events = events
    agent.sales = sales
    agent.traffic = traffic if traffic is not None else pd.DataFrame()
    return agent


@pytest.fixture
def agent():
    events = pd.DataFrame(
        {
            "event_id": ["E1", "E2", "E3"],
            "date": ["2026-05-01", "2026-05-02", "2026-05-03"],
            "event_name": ["Friday Jazz", "Saturday DJ", "Sunday Trivia"],
            "event_type": ["live_music", "dj", "trivia"],
            "day_of_week": ["Friday", "Saturday", "Sunday"],
            "capacity": [100, 100, 100],
            "ticket_price": [10, 15, 0],
            "promo_spend": [150, 300, 50],
            "attendance": [80, 100, 20],
            "peak_occupancy": [60, 95, 15],
        }
    )
    sales = pd.DataFrame(
        {
            "event_id": ["E1", "E2", "E3"],
            "date": ["2026-05-01", "2026-05-02", "2026-05-03"],
            "bar_sales": [1800, 3000, 300],
            "food_sales": [600, 1000, 100],
        }
    )
    agent = make_agent(events, sales)
    agent.compute_metrics()
    return agent


def test_total_sales_is_bar_plus_food(agent):
    assert agent.metrics["total_sales"].tolist() == [2400, 4000, 400]


def test_avg_spend_per_guest(agent):
    # 2400 / 80, 4000 / 100, 400 / 20
    assert agent.metrics["avg_spend_per_guest"].tolist() == [30.0, 40.0, 20.0]


def test_occupancy_pct_is_peak_over_capacity(agent):
    assert agent.metrics["occupancy_pct"].tolist() == [60.0, 95.0, 15.0]


def test_summary_picks_best_and_weakest_by_total_sales(agent):
    summary = agent.summarize()
    assert summary["event_count"] == 3
    assert summary["best_event_name"] == "Saturday DJ"
    assert summary["weakest_event_name"] == "Sunday Trivia"
    assert summary["total_sales"] == 6800.0
    assert summary["total_attendance"] == 200


def test_summary_spend_per_guest_is_not_an_average_of_averages(agent):
    # Overall: 6800 / 200 = 34.00. The average of the three per-event
    # figures (30, 40, 20) would be 30.00, which is the wrong number.
    assert agent.summarize()["avg_spend_per_guest"] == 34.0


def test_zero_attendance_does_not_crash():
    events = pd.DataFrame(
        {
            "event_id": ["E1"],
            "date": ["2026-05-01"],
            "event_name": ["Empty Night"],
            "event_type": ["trivia"],
            "day_of_week": ["Friday"],
            "capacity": [100],
            "ticket_price": [0],
            "promo_spend": [0],
            "attendance": [0],
            "peak_occupancy": [0],
        }
    )
    sales = pd.DataFrame(
        {"event_id": ["E1"], "date": ["2026-05-01"], "bar_sales": [0], "food_sales": [0]}
    )
    agent = make_agent(events, sales)
    metrics = agent.compute_metrics()
    assert math.isnan(metrics["avg_spend_per_guest"].iloc[0])


def test_hourly_traffic_is_rolled_up_when_events_lack_attendance():
    # Legacy CSV path: attendance = sum of hourly entries,
    # peak occupancy = highest hourly occupancy.
    events = pd.DataFrame(
        {
            "event_id": ["E1"],
            "date": ["2026-05-01"],
            "event_name": ["Friday Jazz"],
            "event_type": ["live_music"],
            "day_of_week": ["Friday"],
            "capacity": [100],
            "ticket_price": [10],
            "promo_spend": [150],
        }
    )
    sales = pd.DataFrame(
        {"event_id": ["E1"], "date": ["2026-05-01"], "bar_sales": [1800], "food_sales": [600]}
    )
    traffic = pd.DataFrame(
        {
            "event_id": ["E1", "E1", "E1"],
            "date": ["2026-05-01"] * 3,
            "hour": [19, 20, 21],
            "entries": [30, 25, 30],
            "occupancy": [30, 52, 68],
        }
    )
    metrics = make_agent(events, sales, traffic).compute_metrics()
    assert metrics["attendance"].iloc[0] == 85
    assert metrics["peak_occupancy"].iloc[0] == 68


def test_promo_roi_is_revenue_per_promo_dollar(agent):
    # 6800 total sales / 500 promo spend = 13.6
    assert agent.compute_roi_summary()["promo_roi"] == 13.6


def test_recommendations_fall_back_to_rules_without_an_api_key(agent, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    recs = agent.generate_recommendations(agent.summarize())
    assert recs, "expected at least one recommendation"
    assert all(isinstance(r, str) for r in recs)
    assert "Saturday DJ" in recs[0]
