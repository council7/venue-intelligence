"""Booking Optimizer / Schedule tab."""

from datetime import date as _date, timedelta as _td

import streamlit as st

from agents.booking_optimizer_agent import BookingOptimizerAgent
from app.utils.config import get_secret
from app.utils.constants import TYPE_DISPLAY
from app.utils.safe import h


def render_schedule_tab(full_results: dict) -> None:
    st.subheader("Booking Schedule")
    st.caption("3-week AI-recommended event calendar. Each week is generated once and retained until it passes.")

    if not get_secret("ANTHROPIC_API_KEY"):
        st.warning(
            "ANTHROPIC_API_KEY is required to generate schedules. "
            "Add it to .streamlit/secrets.toml."
        )
        return

    with st.spinner("Loading schedule…"):
        opt = BookingOptimizerAgent().run(full_results)

    if opt.get("error_message"):
        st.error(opt["error_message"])

    if not opt["weeks"] and not opt.get("error_message"):
        st.info("No schedule available yet. Cached weeks appear here after the first successful generation.")

    # Day-of-week scheduling insights
    matrix = full_results.get("day_type_matrix", {})
    best_per_type = matrix.get("best_day_per_type", {})
    if best_per_type:
        with st.expander("Best night by format (from your data)", expanded=False):
            for etype, info in sorted(
                best_per_type.items(),
                key=lambda x: x[1].get("avg_revenue", 0),
                reverse=True,
            ):
                label = TYPE_DISPLAY.get(etype, etype.replace("_", " ").title())
                conf = " †" if info.get("low_confidence") else ""
                spread = ""
                if info.get("day_spread_x"):
                    spread = f" · {info['day_spread_x']}× spread across nights"
                st.markdown(
                    f"**{label}** — {info['best_day']} "
                    f"(${info['avg_revenue']:,}/event, n={info['n']}{conf}{spread})"
                )

    prev_monday = (_date.today() - _td(days=_date.today().weekday())) - _td(weeks=1)
    prev_sunday = prev_monday + _td(days=6)

    st.markdown(
        f"#### Last week &nbsp;<span style='font-family:Jost;font-size:0.8rem;"
        f"color:#7a5a64;font-weight:300;'>{prev_monday.strftime('%b %d')} – "
        f"{prev_sunday.strftime('%b %d')}</span>",
        unsafe_allow_html=True,
    )

    prev = opt["previous_week_events"]
    if prev.empty:
        st.caption("No events logged for last week.")
    else:
        prev_rows = ""
        for _, row in prev.iterrows():
            rev = float(row.get("bar_sales", 0)) + float(row.get("food_sales", 0))
            prev_rows += f"""
<div class="opt-prev-row">
  <span class="opt-event-date">{h(row['date'])}</span>
  <span class="opt-event-name">{h(row['event_name'])}</span>
  <span class="opt-event-rev">${rev:,.0f}</span>
  <span class="opt-event-factor">peak {int(row.get('peak_occupancy', 0))} guests</span>
</div>"""
        st.markdown(f'<div style="margin-bottom:1.4rem;">{prev_rows}</div>', unsafe_allow_html=True)

    st.divider()
    st.markdown("#### Recommended schedule")

    actuals_by_date = {a["date"]: a for a in opt.get("actuals", [])}

    for week in opt["weeks"]:
        ws = week["week_start"]
        we = ws + _td(days=6)
        sched = week["schedule"]
        cls = "opt-week-new" if week["is_new"] else "opt-week-retained"
        badge = '<span class="opt-new-badge">new</span>' if week["is_new"] else ""

        event_rows = ""
        for ev in sched.get("events", []):
            dname = TYPE_DISPLAY.get(ev["event_type"], ev.get("display_name", ev["event_type"]))
            factor = ev.get("key_factor", "")
            actual = actuals_by_date.get(ev["date"])

            if actual:
                delta = actual["revenue_delta"]
                dpct = actual.get("revenue_delta_pct", 0) or 0
                dcls = "opt-actual-badge-pos" if delta >= 0 else "opt-actual-badge-neg"
                sign = "+" if delta >= 0 else ""
                actual_html = (
                    f'<span class="{dcls}">'
                    f'actual ${actual["actual_revenue"]:,.0f} ({sign}{dpct:.1f}%)'
                    f"</span>"
                )
            else:
                actual_html = ""

            event_rows += f"""
<div class="opt-event-row">
  <span class="opt-event-date">{h(ev['date'])} {h(ev.get('day_of_week','')[:3])}</span>
  <span class="opt-event-name">{h(dname)}</span>
  <span class="opt-event-rev">${ev['projected_revenue']:,}</span>
  <span class="opt-event-factor">{h(factor)}</span>
  {actual_html}
</div>"""

        st.markdown(
            f"""
<div class="{cls}">
  <div class="opt-week-header">
    {ws.strftime('%b %d')} – {we.strftime('%b %d, %Y')} {badge}
  </div>
  {event_rows}
</div>""",
            unsafe_allow_html=True,
        )

    st.markdown(
        f"<p style='font-family:Jost,sans-serif;font-size:0.68rem;color:#6a5060;"
        f"letter-spacing:0.08em;margin-top:0.5rem;'>"
        f"data fields analyzed: {opt['data_fields_analyzed']:,}</p>",
        unsafe_allow_html=True,
    )

    if opt.get("actuals"):
        st.divider()
        st.markdown("#### Actual vs. predicted")
        for a in opt["actuals"]:
            delta = a["revenue_delta"]
            dpct = a.get("revenue_delta_pct", 0) or 0
            color = "#7ec99a" if delta >= 0 else "#c97a7a"
            sign = "+" if delta >= 0 else ""
            st.markdown(
                f"<div style='font-family:Jost,sans-serif;font-size:0.85rem;"
                f"color:#e0ccd2;padding:0.3rem 0;border-bottom:1px solid rgba(201,107,126,0.08);'>"
                f"<b>{h(a['date'])}</b> &nbsp;·&nbsp; "
                f"predicted ${a['predicted_revenue']:,} &nbsp;→&nbsp; "
                f"actual <span style='color:{color};'>${a['actual_revenue']:,.0f} "
                f"({sign}{dpct:.1f}%)</span> &nbsp;·&nbsp; "
                f"{h(a['actual_attendance'])} guests"
                f"</div>",
                unsafe_allow_html=True,
            )
