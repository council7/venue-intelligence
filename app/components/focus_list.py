"""
app/components/focus_list.py
-----------------------------
Numbered focus list for top 3 weekly recommendations with per-item SVG icons.
"""

import streamlit as st

from app.utils.safe import h


_ICONS = [
    # 1 — calendar
    (
        '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" '
        'stroke="#c96b7e" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="3" y="4" width="18" height="18" rx="2" ry="2"/>'
        '<line x1="16" y1="2" x2="16" y2="6"/>'
        '<line x1="8" y1="2" x2="8" y2="6"/>'
        '<line x1="3" y1="10" x2="21" y2="10"/>'
        '</svg>'
    ),
    # 2 — cocktail glass
    (
        '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" '
        'stroke="#c96b7e" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M8 22h8M12 11v11M3 3l9 9 9-9H3z"/>'
        '</svg>'
    ),
    # 3 — megaphone
    (
        '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" '
        'stroke="#c96b7e" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M3 11v2M11.5 21L10 18H6l-1.5 3"/>'
        '<path d="M22 2L11 7H7a2 2 0 0 0-2 2v2a2 2 0 0 0 2 2h4l11 5V2z"/>'
        '</svg>'
    ),
]


def _focus_title_body(rec: str) -> tuple[str, str]:
    """Split a recommendation into a short title + supporting line."""
    if "—" in rec:
        title, body = rec.split("—", 1)
        return title.strip().strip("'\""), body.strip()
    if ". " in rec and len(rec) > 60:
        title, body = rec.split(". ", 1)
        return title.strip().strip("'\"") + ".", body.strip()
    if len(rec) > 52:
        return rec[:52].rsplit(" ", 1)[0] + "…", rec
    return rec, ""


def render_focus_list(recommendations: list[str], limit: int = 3) -> None:
    if not recommendations:
        return

    items = recommendations[:limit]
    items_html = ""
    for i, rec in enumerate(items):
        icon = _ICONS[i] if i < len(_ICONS) else ""
        title, body = _focus_title_body(rec)
        body_part = f'<div class="focus-body">{h(body)}</div>' if body else ""
        items_html += (
            f'<div class="focus-item">'
            f'<span class="focus-num">{i + 1}</span>'
            f'<span class="focus-icon">{icon}</span>'
            f'<div class="focus-text">'
            f'<div class="focus-title">{h(title)}</div>'
            f'{body_part}'
            f'</div>'
            f'</div>'
        )

    st.markdown(
        f"""
<div class="focus-panel">
  <div class="focus-panel-label">This week's focus</div>
  {items_html}
</div>
""",
        unsafe_allow_html=True,
    )
