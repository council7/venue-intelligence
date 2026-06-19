"""Insight highlight cards."""

import streamlit as st


def render_insight_card(
    label: str,
    title: str,
    value: str,
    variant: str = "neutral",
) -> None:
  variant_class = {
      "positive": "insight-card-positive",
      "attention": "insight-card-attention",
      "premium": "insight-card-premium",
  }.get(variant, "")

  st.markdown(
      f"""
<div class="insight-card {variant_class}">
  <div class="insight-card-label">{label}</div>
  <div class="insight-card-title">{title}</div>
  <div class="insight-card-value">{value}</div>
</div>
""",
      unsafe_allow_html=True,
  )
