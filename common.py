"""
common.py
---------
Cross-cutting helpers shared by the agents, the data layer, and the dashboard.
Kept dependency-light (stdlib only) so any layer can import it without cycles.

Two concerns live here:

1. The "PF" (Planned Feature) convention
   ----------------------------------------
   Some values depend on integrations that are not wired up yet (POS/Toast,
   the Customer Flow / hourly-headcount feed, manual schedule uploads). Rather
   than fabricate a number or scatter ad-hoc "N/A (awaiting X)" strings, we mark
   the value as a Planned Feature with the PF sentinel and render a consistent
   badge + one-line legend in the UI. When the data source is connected, the
   agent simply returns a real value instead of PF and the badge disappears.

2. The venue "day" clock
   ----------------------------------------
   The once-per-day AI brief resets at 3am US Eastern (after close), not at
   UTC midnight. venue_date() returns the business date under that rule and is
   used as the cache key so a brief generated at 1am still belongs to the night
   that just happened.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

# ---------------------------------------------------------------------------
# PF (Planned Feature) convention
# ---------------------------------------------------------------------------

# Sentinel an agent returns in place of a value whose data source isn't
# connected yet. Use is_pf() to test and the render helpers below to display.
PF = "__PF__"

# Shown once per view wherever any PF badge appears.
PF_LEGEND = "PF = planned feature, awaiting data source"


def is_pf(value) -> bool:
    """True if a value is the Planned-Feature sentinel."""
    return value == PF


def pf_text(value, formatter=None, *, missing: str = "PF") -> str:
    """
    Plain-text render: returns the `missing` marker for PF/None, otherwise the
    formatted value. `formatter` is an optional callable applied to real values
    (e.g. lambda v: f"${v:,.0f}").
    """
    if value is None or is_pf(value):
        return missing
    return formatter(value) if formatter else str(value)


def pf_badge_html() -> str:
    """A small inline PF chip for st.markdown(..., unsafe_allow_html=True)."""
    return (
        '<span title="' + PF_LEGEND + '" '
        'style="font-family:Jost,sans-serif;font-size:0.58rem;letter-spacing:0.14em;'
        'text-transform:uppercase;color:#9b7a84;border:1px solid rgba(201,107,126,0.35);'
        'border-radius:4px;padding:0.05rem 0.35rem;vertical-align:middle;">PF</span>'
    )


def pf_html(value, formatter=None) -> str:
    """HTML render: a PF chip for PF/None values, else the formatted value."""
    if value is None or is_pf(value):
        return pf_badge_html()
    return formatter(value) if formatter else str(value)


# ---------------------------------------------------------------------------
# Venue "day" clock — 3am US Eastern rollover
# ---------------------------------------------------------------------------

VENUE_TZ = ZoneInfo("America/New_York")
_ROLLOVER_HOUR = 3  # business day flips at 3am local (after close)


def venue_now() -> datetime:
    """Current time in the venue's local timezone (DST-aware)."""
    return datetime.now(VENUE_TZ)


def venue_date(now: datetime | None = None):
    """
    The business date under the 3am-Eastern rollover rule. Anything before 3am
    local still counts as the previous calendar day (the night that just ended),
    so a brief generated at 1:30am keys to that night, not the new morning.
    """
    now = now or venue_now()
    if now.tzinfo is None:
        now = now.replace(tzinfo=VENUE_TZ)
    else:
        now = now.astimezone(VENUE_TZ)
    if now.hour < _ROLLOVER_HOUR:
        now = now - timedelta(days=1)
    return now.date()
