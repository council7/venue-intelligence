"""Rose lounge theme CSS for Streamlit."""

import streamlit as st


ROSE_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,300;0,400;0,600;1,300;1,400&family=Jost:wght@300;400;500&display=swap');

html, body, .stApp { background: #0f0b12; }

section[data-testid="stSidebar"],
div[data-testid="stForm"],
div[data-testid="stVerticalBlock"] > div[data-testid="stHorizontalBlock"] {
    background: transparent;
}

h1, h2, h3, h4 {
    font-family: 'Cormorant Garamond', Georgia, serif !important;
    letter-spacing: 0.04em;
    font-weight: 400;
}

p, label, div, span, td, th, .stMarkdown {
    font-family: 'Jost', sans-serif !important;
    font-weight: 300;
}

h1 {
    font-size: 2.6rem !important;
    font-weight: 300 !important;
    background: linear-gradient(100deg, #f0c4cc 0%, #c96b7e 45%, #7d3a54 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
    padding-bottom: 0.15rem;
}

h1::after {
    content: "";
    display: block;
    margin-top: 0.4rem;
    height: 1px;
    background: linear-gradient(90deg, #c96b7e44, #c96b7e, #c96b7e44);
}

.stTabs [data-baseweb="tab-list"] {
    border-bottom: 1px solid rgba(201, 107, 126, 0.25);
    gap: 0.5rem;
}

.stTabs [data-baseweb="tab"] {
    font-family: 'Jost', sans-serif !important;
    font-size: 0.72rem !important;
    font-weight: 500 !important;
    letter-spacing: 0.14em !important;
    text-transform: uppercase;
    color: #b8a0aa !important;
    padding: 0.5rem 1rem !important;
    border-radius: 0 !important;
    background: transparent !important;
    border-bottom: 2px solid transparent !important;
    transition: color 0.2s, border-color 0.2s;
}

.stTabs [aria-selected="true"] {
    color: #e8a0b0 !important;
    border-bottom: 2px solid #c96b7e !important;
    background: transparent !important;
}

[data-testid="stMetric"] {
    background: rgba(201, 107, 126, 0.07);
    border: 1px solid rgba(201, 107, 126, 0.22);
    border-radius: 10px;
    padding: 1rem 1.1rem !important;
}

[data-testid="stMetricLabel"] p {
    font-size: 0.7rem !important;
    letter-spacing: 0.12em !important;
    text-transform: uppercase;
    color: #b8a0aa !important;
}

[data-testid="stMetricValue"] {
    font-family: 'Cormorant Garamond', serif !important;
    font-size: 1.9rem !important;
    font-weight: 400 !important;
    color: #f0d8de !important;
}

[data-testid="stMetricDelta"] svg { display: none; }
[data-testid="stMetricDelta"] > div {
    font-size: 0.72rem !important;
    letter-spacing: 0.06em;
}

.stButton > button[kind="primary"],
button[kind="primary"] {
    background: linear-gradient(135deg, #7d3a54 0%, #c96b7e 100%) !important;
    border: none !important;
    border-radius: 6px !important;
    font-family: 'Jost', sans-serif !important;
    font-size: 0.78rem !important;
    letter-spacing: 0.12em !important;
    text-transform: uppercase;
    color: #fce8ed !important;
    padding: 0.45rem 1.4rem !important;
    transition: opacity 0.2s;
}

.stButton > button[kind="primary"]:hover { opacity: 0.85 !important; }

div[data-testid="stAlert"] {
    border-radius: 8px;
    border-left-width: 3px !important;
}

hr { border-color: rgba(201, 107, 126, 0.18) !important; }

h2 {
    font-size: 1.35rem !important;
    color: #e8c0ca !important;
    margin-top: 1.4rem !important;
}

small, .stCaption, [data-testid="stCaptionContainer"] p {
    color: #8a6e78 !important;
    font-size: 0.72rem !important;
    letter-spacing: 0.06em;
}

.date-range-bar {
    display: flex;
    align-items: center;
    justify-content: flex-end;
    gap: 0.75rem;
    margin: 0.2rem 0 1rem;
}

.date-range-label {
    font-family: 'Jost', sans-serif;
    font-size: 0.68rem;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: #8a6e78;
}

.roi-card {
    background: linear-gradient(135deg, rgba(125,58,84,0.18) 0%, rgba(201,107,126,0.10) 100%);
    border: 1px solid rgba(201,107,126,0.35);
    border-radius: 12px;
    padding: 1.4rem 1.8rem 1.2rem;
    margin: 1.2rem 0 0.4rem;
}
.roi-headline {
    font-family: 'Cormorant Garamond', serif;
    font-size: 3rem;
    font-weight: 300;
    color: #f0d8de;
    line-height: 1;
    margin: 0 0 0.15rem;
}
.roi-label {
    font-family: 'Jost', sans-serif;
    font-size: 0.7rem;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    color: #b8a0aa;
    margin-bottom: 1.1rem;
}
.roi-divider {
    border: none;
    border-top: 1px solid rgba(201,107,126,0.2);
    margin: 1rem 0 0.8rem;
}

.insight-card {
    background: rgba(201, 107, 126, 0.06);
    border: 1px solid rgba(201, 107, 126, 0.22);
    border-radius: 10px;
    padding: 1rem 1.2rem;
    margin: 0.4rem 0;
    min-height: 5.5rem;
}
.insight-card-positive { border-left: 3px solid #7ec99a; }
.insight-card-attention { border-left: 3px solid #e8b86d; }
.insight-card-premium { border-left: 3px solid #c96b7e; }
.insight-card-label {
    font-family: 'Jost', sans-serif;
    font-size: 0.65rem;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: #9b7a84;
    margin-bottom: 0.35rem;
}
.insight-card-title {
    font-family: 'Cormorant Garamond', serif;
    font-size: 1.15rem;
    color: #ede0e5;
    margin: 0 0 0.2rem;
}
.insight-card-value {
    font-family: 'Jost', sans-serif;
    font-size: 0.88rem;
    color: #c9a0aa;
}

.focus-panel {
    background: rgba(28, 21, 36, 0.6);
    border: 1px solid rgba(201, 107, 126, 0.2);
    border-radius: 10px;
    padding: 1.1rem 1.3rem;
    margin: 1rem 0;
}
.focus-panel-label {
    font-family: 'Jost', sans-serif;
    font-size: 0.68rem;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    color: #9b6e7a;
    margin-bottom: 0.7rem;
}
.focus-item {
    display: flex;
    gap: 0.7rem;
    padding: 0.45rem 0;
    border-bottom: 1px solid rgba(201,107,126,0.08);
    font-family: 'Jost', sans-serif;
    font-size: 0.86rem;
    color: #e0ccd2;
    line-height: 1.5;
}
.focus-item:last-child { border-bottom: none; }
.focus-num {
    font-family: 'Cormorant Garamond', serif;
    font-size: 1.1rem;
    color: #c96b7e;
    min-width: 1.2rem;
}

.forecast-row {
    display: flex;
    align-items: center;
    padding: 0.55rem 0;
    border-bottom: 1px solid rgba(201,107,126,0.10);
    gap: 0.5rem;
    flex-wrap: wrap;
}
.forecast-row:last-child { border-bottom: none; }
.forecast-type {
    font-family: 'Cormorant Garamond', serif;
    font-size: 1.05rem;
    font-weight: 400;
    color: #e8c0ca;
    min-width: 140px;
}
.forecast-revenue {
    font-family: 'Jost', sans-serif;
    font-size: 0.92rem;
    color: #f0d8de;
    font-weight: 500;
    min-width: 130px;
}
.forecast-sub {
    font-family: 'Jost', sans-serif;
    font-size: 0.78rem;
    color: #9b7a84;
    flex: 1;
    min-width: 160px;
}
.forecast-trend-up     { color: #7ec99a; font-size: 0.78rem; min-width: 90px; }
.forecast-trend-down   { color: #c97a7a; font-size: 0.78rem; min-width: 90px; }
.forecast-trend-stable { color: #9b8a7a; font-size: 0.78rem; min-width: 90px; }
.forecast-pts {
    font-family: 'Jost', sans-serif;
    font-size: 0.68rem;
    letter-spacing: 0.08em;
    color: #6a5060;
    text-align: right;
    min-width: 70px;
}

.confidence-badge {
    display: inline-block;
    font-family: 'Jost', sans-serif;
    font-size: 0.58rem;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    border-radius: 4px;
    padding: 0.12rem 0.35rem;
    margin-left: 0.35rem;
}
.confidence-high { color: #7ec99a; border: 1px solid rgba(126,201,154,0.4); }
.confidence-medium { color: #e8b86d; border: 1px solid rgba(232,184,109,0.4); }
.confidence-low { color: #c97a7a; border: 1px solid rgba(201,122,122,0.4); }

@keyframes roseGlow {
    from { box-shadow: 0 0 6px rgba(201,107,126,0.15), 0 0 14px rgba(201,107,126,0.07); }
    to   { box-shadow: 0 0 20px rgba(201,107,126,0.45), 0 0 36px rgba(201,107,126,0.18); }
}
.opt-week-new {
    border: 1px solid rgba(201,107,126,0.55);
    border-radius: 10px;
    padding: 1rem 1.4rem 0.8rem;
    margin-bottom: 1.2rem;
    animation: roseGlow 2.6s ease-in-out infinite alternate;
}
.opt-week-retained {
    border: 1px solid rgba(201,107,126,0.14);
    border-radius: 10px;
    padding: 1rem 1.4rem 0.8rem;
    margin-bottom: 1.2rem;
}
.opt-week-header {
    font-family: 'Cormorant Garamond', serif;
    font-size: 1.15rem;
    font-weight: 400;
    color: #e8c0ca;
    margin-bottom: 0.7rem;
    display: flex;
    align-items: center;
    gap: 0.6rem;
}
.opt-new-badge {
    font-family: 'Jost', sans-serif;
    font-size: 0.6rem;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: #c96b7e;
    border: 1px solid rgba(201,107,126,0.5);
    border-radius: 4px;
    padding: 0.1rem 0.4rem;
}
.opt-event-row {
    display: flex;
    align-items: baseline;
    gap: 0.8rem;
    padding: 0.38rem 0;
    border-bottom: 1px solid rgba(201,107,126,0.07);
    flex-wrap: wrap;
}
.opt-event-row:last-child { border-bottom: none; }
.opt-event-date {
    font-family: 'Jost', sans-serif;
    font-size: 0.72rem;
    color: #7a5a64;
    min-width: 90px;
}
.opt-event-name {
    font-family: 'Cormorant Garamond', serif;
    font-size: 1rem;
    color: #ede0e5;
    min-width: 160px;
}
.opt-event-rev {
    font-family: 'Jost', sans-serif;
    font-size: 0.82rem;
    color: #c9a0aa;
    min-width: 80px;
}
.opt-event-factor {
    font-family: 'Jost', sans-serif;
    font-size: 0.75rem;
    color: #7a5a64;
    font-style: italic;
    flex: 1;
}
.opt-prev-row {
    display: flex;
    align-items: baseline;
    gap: 0.8rem;
    padding: 0.38rem 0;
    border-bottom: 1px solid rgba(201,107,126,0.07);
}
.opt-prev-row:last-child { border-bottom: none; }
.opt-actual-badge-pos {
    font-family: 'Jost', sans-serif;
    font-size: 0.72rem;
    color: #7ec99a;
    min-width: 70px;
}
.opt-actual-badge-neg {
    font-family: 'Jost', sans-serif;
    font-size: 0.72rem;
    color: #c97a7a;
    min-width: 70px;
}
</style>
"""


def inject_theme() -> None:
    st.markdown(ROSE_CSS, unsafe_allow_html=True)
