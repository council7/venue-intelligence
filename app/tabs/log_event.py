"""Log Event tab."""

from datetime import date

import streamlit as st

from app.utils.caching import clear_agent_cache
from app.utils.constants import EVENT_TYPES
from database.db import insert_event


def render_log_event_tab() -> None:
    st.subheader("Log a new event")
    st.markdown("Fill this in after each event night. All fields are required.")

    with st.form("log_event_form", clear_on_submit=True):
        col1, col2 = st.columns(2)

        with col1:
            event_name = st.text_input("Event name *", placeholder="e.g. Friday Jazz Night")
            event_type_label = st.selectbox("Event type *", list(EVENT_TYPES.keys()))
            event_date = st.date_input("Date *", value=date.today())
            capacity = st.number_input("Venue capacity", min_value=1, value=100)

        with col2:
            ticket_price = st.number_input("Ticket price ($)", min_value=0.0, value=0.0, step=1.0)
            promo_spend = st.number_input("Promo / marketing spend ($)", min_value=0.0, value=0.0, step=5.0)
            bar_sales = st.number_input("Bar sales ($) *", min_value=0.0, value=0.0, step=10.0)
            food_sales = st.number_input("Food sales ($)", min_value=0.0, value=0.0, step=10.0)

        col3, col4 = st.columns(2)
        with col3:
            attendance = st.number_input(
                "Attendance (people who came) *", min_value=0, value=0, step=1
            )
        with col4:
            peak_occupancy = st.number_input(
                "Peak occupancy (most people at one time) *",
                min_value=0, value=0, step=1,
                help="The highest number of people in the venue at the same time during the event.",
            )

        submitted = st.form_submit_button("Save event", type="primary")

    if submitted:
        errors = []
        if not event_name.strip():
            errors.append("Event name is required.")
        elif len(event_name.strip()) > 200:
            errors.append("Event name must be 200 characters or fewer.")
        if attendance == 0:
            errors.append("Attendance must be greater than 0.")
        if bar_sales == 0 and food_sales == 0:
            errors.append("Enter at least bar sales or food sales.")

        if errors:
            for err in errors:
                st.error(err)
        else:
            insert_event({
                "event_name": event_name.strip(),
                "event_type": EVENT_TYPES[event_type_label],
                "date": event_date.isoformat(),
                "day_of_week": event_date.strftime("%A"),
                "capacity": capacity,
                "ticket_price": ticket_price,
                "promo_spend": promo_spend,
                "bar_sales": bar_sales,
                "food_sales": food_sales,
                "attendance": attendance,
                "peak_occupancy": peak_occupancy,
            })
            clear_agent_cache()
            st.success(
                f"'{event_name}' saved! Switch to **Overview** to see updated insights."
            )
