"""Rose lounge theme CSS for Streamlit — Urban Rose Venue Intelligence."""

import streamlit as st


ROSE_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,300;0,400;0,600;1,300;1,400&family=Jost:wght@300;400;500&display=swap');
@import url('https://fonts.googleapis.com/css2?family=Material+Symbols+Rounded:opsz,wght,FILL,GRAD@24,400,0,0');

/* ── BASE ─────────────────────────────────────────────────── */
html, body, .stApp { background: #0f0b12; color: #ede0e5; }

section[data-testid="stSidebar"],
div[data-testid="stForm"],
div[data-testid="stVerticalBlock"] > div[data-testid="stHorizontalBlock"] {
    background: transparent;
}

/* ── CHROME SUPPRESSION ───────────────────────────────────── */
header[data-testid="stHeader"]            { display: none !important; }
#MainMenu                                  { visibility: hidden !important; }
footer                                     { visibility: hidden !important; }
.stDeployButton                            { display: none !important; }
[data-testid="stDecoration"]              { display: none !important; }
[data-testid="stStatusWidget"]            { display: none !important; }
[data-testid="stToolbar"]                 { display: none !important; }

/* Content padding — nav is at top, no bottom bar reserve needed */
.block-container {
    padding-top: 0.5rem !important;
    padding-bottom: 1.5rem !important;
    max-width: 1200px !important;
}

/* Tighten vertical gaps between Streamlit blocks */
[data-testid="stVerticalBlock"] > div[data-testid="stVerticalBlockBorderWrapper"] {
    gap: 0.35rem !important;
}

/* KPI grid must span full width inside markdown */
.stMarkdown .kpi-grid { width: 100%; }

@media (max-width: 900px) {
    .kpi-grid { grid-template-columns: repeat(2, 1fr) !important; }
}

/* ── TYPOGRAPHY ───────────────────────────────────────────── */
h1, h2, h3, h4 {
    font-family: 'Cormorant Garamond', Georgia, serif !important;
    letter-spacing: 0.04em;
    font-weight: 400;
}

/* Scope Jost to content — do NOT apply to bare div/span (breaks Material icons) */
.stApp .stMarkdown p,
.stApp .stMarkdown li,
.stApp label,
.stApp td,
.stApp th,
.stApp .stCaption,
.stApp [data-testid="stMetricLabel"] p,
.stApp [data-testid="stExpander"] details summary p {
    font-family: 'Jost', sans-serif !important;
    font-weight: 300;
}

/* Streamlit Material icon ligatures (expander chevrons, widget icons) */
.material-symbols-rounded,
[data-testid="stIconMaterial"],
[data-testid="stExpander"] [data-testid="stIconMaterial"] {
    font-family: 'Material Symbols Rounded', sans-serif !important;
    font-weight: normal !important;
    font-style: normal !important;
    letter-spacing: normal !important;
    text-transform: none !important;
    line-height: 1 !important;
    font-variation-settings: 'FILL' 0, 'wght' 400, 'GRAD' 0, 'opsz' 24 !important;
    -webkit-font-smoothing: antialiased;
    speak: never;
}

/* Expander header layout — keep chevron from overlapping label */
[data-testid="stExpander"] details > summary {
    display: flex !important;
    align-items: center !important;
    gap: 0.45rem !important;
}

[data-testid="stExpander"] details > summary > span,
[data-testid="stExpander"] details > summary > div {
    display: flex !important;
    align-items: center !important;
    gap: 0.45rem !important;
}

[data-testid="stExpander"] details > summary p {
    margin: 0 !important;
    color: #c9a0aa !important;
    font-size: 0.82rem !important;
    letter-spacing: 0.06em !important;
}

/* Fallback: hide leaked ligature text (e.g. keyboard_arrow_right) and show chevron */
[data-testid="stExpander"] [data-testid="stIconMaterial"] {
    font-size: 0 !important;
    width: 1.1rem;
    min-width: 1.1rem;
    overflow: hidden;
    display: inline-flex !important;
    align-items: center;
    justify-content: center;
}

[data-testid="stExpander"] [data-testid="stIconMaterial"]::before {
    content: "▸";
    font-family: 'Jost', sans-serif !important;
    font-size: 0.95rem !important;
    color: #c96b7e;
    line-height: 1;
}

[data-testid="stExpander"] details[open] > summary [data-testid="stIconMaterial"]::before {
    content: "▾";
}

h2 {
    font-size: 1.15rem !important;
    color: #e8c0ca !important;
    margin-top: 1.2rem !important;
    margin-bottom: 0.5rem !important;
}

small, .stCaption, [data-testid="stCaptionContainer"] p {
    color: #8a6e78 !important;
    font-size: 0.72rem !important;
    letter-spacing: 0.06em;
}

hr { border-color: rgba(201, 107, 126, 0.18) !important; }

/* ── HEADER ROW ───────────────────────────────────────────── */
.vi-header-brand { padding: 0.6rem 0 0.2rem; }

.vi-header-controls {
    display: flex;
    justify-content: flex-end;
    align-items: center;
    gap: 0.55rem;
    padding-top: 1.1rem;
    margin-bottom: 0.35rem;
}

.vi-header-rule {
    height: 1px;
    background: rgba(201,107,126,0.18);
    margin: 0 0 1.1rem;
}

.vi-brand-name {
    font-family: 'Cormorant Garamond', Georgia, serif;
    font-size: 2.4rem;
    font-weight: 300;
    line-height: 1;
    background: linear-gradient(100deg, #f0c4cc 0%, #c96b7e 45%, #7d3a54 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
    letter-spacing: 0.03em;
}

.vi-brand-sub {
    font-family: 'Jost', sans-serif;
    font-size: 0.62rem;
    font-weight: 500;
    letter-spacing: 0.28em;
    text-transform: uppercase;
    color: #8a6e78;
    margin-top: 0.2rem;
}

.vi-header-right {
    display: flex;
    align-items: center;
    gap: 0.75rem;
    padding-bottom: 0.35rem;
}

.vi-db-badge {
    font-family: 'Jost', sans-serif;
    font-size: 0.62rem;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: #6a5060;
    border: 1px solid rgba(201,107,126,0.2);
    border-radius: 20px;
    padding: 0.2rem 0.65rem;
    white-space: nowrap;
}

/* ── TOP NAV (session-state buttons) ──────────────────────── */
#vi-top-nav-anchor + div {
    position: sticky !important;
    top: 0 !important;
    z-index: 9999 !important;
    background: rgba(12, 9, 16, 0.97) !important;
    backdrop-filter: blur(20px) !important;
    -webkit-backdrop-filter: blur(20px) !important;
    border-bottom: 1px solid rgba(201, 107, 126, 0.28) !important;
    padding: 0.35rem 0.75rem !important;
    margin: 0 0 1.1rem !important;
    width: 100% !important;
    max-width: 100% !important;
}

#vi-top-nav-anchor + div [data-testid="stHorizontalBlock"] {
    gap: 0.15rem !important;
    align-items: center !important;
    max-width: 1200px !important;
    margin: 0 auto !important;
}

#vi-top-nav-anchor + div [data-testid="column"] button {
    background: transparent !important;
    border: none !important;
    color: #6a5060 !important;
    font-family: 'Jost', sans-serif !important;
    font-size: 0.56rem !important;
    font-weight: 500 !important;
    letter-spacing: 0.08em !important;
    text-transform: uppercase !important;
    white-space: pre-line !important;
    line-height: 1.3 !important;
    padding: 0.35rem 0.15rem !important;
    box-shadow: none !important;
    min-height: 2.6rem !important;
}

#vi-top-nav-anchor + div [data-testid="column"] button:hover {
    color: #c96b7e !important;
    border: none !important;
}

#vi-top-nav-anchor + div [data-testid="column"]:nth-child(3) button {
    background: linear-gradient(135deg, #7d3a54 0%, #c96b7e 100%) !important;
    color: #fce8ed !important;
    border-radius: 22px !important;
    font-size: 0.62rem !important;
    padding: 0.48rem 0.6rem !important;
    box-shadow: 0 4px 16px rgba(201, 107, 126, 0.42) !important;
    min-height: 2.2rem !important;
}

#vi-top-nav-anchor + div [data-testid="column"]:nth-child(3) button:hover {
    color: #fff !important;
    opacity: 0.92 !important;
}

#vi-top-nav-anchor + div [data-testid="column"] .vi-nav-slot[data-active="true"][data-fab="false"]
    ~ div[data-testid="stVerticalBlock"] .stButton > button {
    color: #f0c4cc !important;
}

#vi-top-nav-anchor + div [data-testid="column"] .vi-nav-slot[data-active="true"][data-fab="true"]
    ~ div[data-testid="stVerticalBlock"] .stButton > button {
    box-shadow: 0 4px 16px rgba(201, 107, 126, 0.42),
                0 0 0 2px rgba(240, 196, 204, 0.35) !important;
}

.vi-nav-active-indicator {
    width: 1.25rem;
    height: 2px;
    border-radius: 1px;
    background: #c96b7e;
    margin: 0.12rem auto 0;
}

/* Settings sub-tabs (Toast / Daily Report / Customer Flow) */
.stTabs [data-baseweb="tab-list"] {
    gap: 0.35rem !important;
    border-bottom: 1px solid rgba(201, 107, 126, 0.18) !important;
    background: transparent !important;
}

.stTabs [data-baseweb="tab"] {
    background: transparent !important;
    color: #6a5060 !important;
    font-family: 'Jost', sans-serif !important;
    font-size: 0.68rem !important;
    font-weight: 500 !important;
    letter-spacing: 0.1em !important;
    text-transform: uppercase !important;
    padding: 0.45rem 0.75rem !important;
    border-bottom: 2px solid transparent !important;
}

.stTabs [data-baseweb="tab"]:hover {
    color: #c96b7e !important;
}

.stTabs [aria-selected="true"] {
    color: #f0c4cc !important;
    border-bottom-color: #c96b7e !important;
}

.stTabs [data-baseweb="tab-panel"] {
    padding-top: 1rem !important;
}

/* KPI cards in column layout */
[data-testid="column"] .kpi-card {
    width: 100%;
    box-sizing: border-box;
    min-height: 118px;
}

.kpi-card {
    background: rgba(201, 107, 126, 0.055);
    border: 1px solid rgba(201, 107, 126, 0.2);
    border-radius: 12px;
    padding: 0.95rem 1rem 0.75rem;
    position: relative;
    overflow: hidden;
    margin-bottom: 0.5rem;
}

.kpi-icon-circle {
    width: 30px;
    height: 30px;
    border-radius: 50%;
    background: rgba(201, 107, 126, 0.14);
    border: 1px solid rgba(201, 107, 126, 0.28);
    display: flex;
    align-items: center;
    justify-content: center;
    margin-bottom: 0.6rem;
}

.kpi-label {
    font-family: 'Jost', sans-serif;
    font-size: 0.58rem;
    letter-spacing: 0.15em;
    text-transform: uppercase;
    color: #8a6e78;
    margin-bottom: 0.1rem;
}

.kpi-body {
    display: flex;
    align-items: flex-end;
    justify-content: space-between;
}

.kpi-value-wrap {}

.kpi-value {
    font-family: 'Cormorant Garamond', Georgia, serif;
    font-size: 1.85rem;
    font-weight: 300;
    color: #f0d8de;
    line-height: 1.05;
    display: block;
}

.kpi-delta {
    display: block;
    font-family: 'Jost', sans-serif;
    font-size: 0.68rem;
    font-weight: 400;
    margin-top: 0.1rem;
}

.kpi-delta-pos  { color: #7ec99a; }
.kpi-delta-neg  { color: #c97a7a; }
.kpi-delta-warn { color: #e8b86d; }
.kpi-delta-muted { color: #6a5060; }

.kpi-spark {
    flex-shrink: 0;
    align-self: flex-end;
    margin-left: 0.4rem;
}

/* ── SECTION LABEL (replaces st.subheader) ────────────────── */
.vi-section-label {
    font-family: 'Jost', sans-serif;
    font-size: 0.6rem;
    letter-spacing: 0.2em;
    text-transform: uppercase;
    color: #6a5060;
    margin: 1.6rem 0 0.8rem;
    display: flex;
    align-items: center;
    gap: 0.6rem;
}

.vi-section-label::after {
    content: "";
    flex: 1;
    height: 1px;
    background: rgba(201,107,126,0.14);
}

/* ── ROI OPPORTUNITY CARD ─────────────────────────────────── */
.roi-card {
    background: linear-gradient(135deg, rgba(125,58,84,0.18) 0%, rgba(201,107,126,0.09) 100%);
    border: 1px solid rgba(201,107,126,0.35);
    border-radius: 12px;
    padding: 1.4rem 1.6rem 1.3rem;
    margin: 0 0 0.4rem;
    position: relative;
    overflow: hidden;
    min-height: 160px;
}

.roi-watermark {
    position: absolute;
    right: -1rem;
    bottom: -1.5rem;
    opacity: 0.06;
    pointer-events: none;
    z-index: 0;
}

.roi-content { position: relative; z-index: 1; }

.roi-headline {
    font-family: 'Cormorant Garamond', Georgia, serif;
    font-size: 3.2rem;
    font-weight: 300;
    color: #f0d8de;
    line-height: 1;
    margin: 0 0 0.1rem;
}

.roi-label {
    font-family: 'Jost', sans-serif;
    font-size: 0.62rem;
    letter-spacing: 0.18em;
    text-transform: uppercase;
    color: #9b7a84;
    margin-bottom: 1rem;
}

.roi-divider {
    border: none;
    border-top: 1px solid rgba(201,107,126,0.18);
    margin: 0.8rem 0 0.9rem;
}

.roi-bullets { display: flex; flex-direction: column; gap: 0.45rem; }

.roi-bullet {
    display: flex;
    align-items: flex-start;
    gap: 0.55rem;
    font-family: 'Jost', sans-serif;
    font-size: 0.82rem;
    color: #c9a0aa;
    line-height: 1.45;
}

.roi-bullet-icon {
    width: 22px;
    height: 22px;
    border-radius: 50%;
    background: rgba(201,107,126,0.12);
    border: 1px solid rgba(201,107,126,0.22);
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    margin-top: 0.05rem;
}

/* ── FOCUS PANEL ──────────────────────────────────────────── */
.focus-panel {
    background: rgba(28, 21, 36, 0.6);
    border: 1px solid rgba(201, 107, 126, 0.2);
    border-radius: 12px;
    padding: 1.1rem 1.3rem;
    margin: 0 0 0.4rem;
    min-height: 160px;
}

.focus-panel-label {
    font-family: 'Jost', sans-serif;
    font-size: 0.6rem;
    letter-spacing: 0.18em;
    text-transform: uppercase;
    color: #9b6e7a;
    margin-bottom: 0.8rem;
}

.focus-item {
    display: flex;
    gap: 0.65rem;
    align-items: flex-start;
    padding: 0.5rem 0;
    border-bottom: 1px solid rgba(201,107,126,0.08);
    font-family: 'Jost', sans-serif;
    font-size: 0.82rem;
    color: #e0ccd2;
    line-height: 1.5;
}

.focus-item:last-child { border-bottom: none; }

.focus-num {
    font-family: 'Cormorant Garamond', Georgia, serif;
    font-size: 1.05rem;
    color: #c96b7e;
    min-width: 1.1rem;
    line-height: 1.4;
}

.focus-icon {
    width: 20px;
    height: 20px;
    flex-shrink: 0;
    margin-top: 0.1rem;
}

.focus-text { flex: 1; }

.focus-title {
    font-family: 'Jost', sans-serif;
    font-size: 0.84rem;
    font-weight: 500;
    color: #ede0e5;
    line-height: 1.35;
    margin-bottom: 0.15rem;
}

.focus-body {
    font-family: 'Jost', sans-serif;
    font-size: 0.74rem;
    color: #8a6e78;
    line-height: 1.4;
}

/* ── CHART CARDS ──────────────────────────────────────────── */
.chart-card {
    background: rgba(201, 107, 126, 0.04);
    border: 1px solid rgba(201, 107, 126, 0.18);
    border-radius: 12px;
    padding: 0.85rem 0.9rem 0.4rem;
    margin-bottom: 0.5rem;
    min-height: 300px;
}

.chart-card-title {
    font-family: 'Cormorant Garamond', Georgia, serif;
    font-size: 1.05rem;
    color: #e8c0ca;
    margin-bottom: 0.35rem;
    letter-spacing: 0.02em;
}

/* Native Streamlit bordered containers used for charts */
[data-testid="stVerticalBlockBorderWrapper"] {
    background: rgba(201, 107, 126, 0.04) !important;
    border-color: rgba(201, 107, 126, 0.18) !important;
    border-radius: 12px !important;
}

/* ── INSIGHT HIGHLIGHT CARDS ──────────────────────────────── */
.insight-card {
    background: rgba(201, 107, 126, 0.055);
    border: 1px solid rgba(201, 107, 126, 0.2);
    border-radius: 10px;
    padding: 1rem 1.1rem 0.85rem;
    margin: 0.35rem 0;
    min-height: 5.5rem;
    position: relative;
    overflow: hidden;
}

.insight-card-positive { border-left: 3px solid #7ec99a; }
.insight-card-attention { border-left: 3px solid #e8b86d; }
.insight-card-premium   { border-left: 3px solid #c96b7e; }

.insight-card-header {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    margin-bottom: 0.45rem;
}

.insight-card-icon-circle {
    width: 26px;
    height: 26px;
    border-radius: 50%;
    background: rgba(201,107,126,0.1);
    border: 1px solid rgba(201,107,126,0.2);
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
}

.insight-card-label {
    font-family: 'Jost', sans-serif;
    font-size: 0.6rem;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: #9b7a84;
}

.insight-card-title {
    font-family: 'Cormorant Garamond', Georgia, serif;
    font-size: 1.1rem;
    color: #ede0e5;
    margin: 0 0 0.15rem;
}

.insight-card-body {
    display: flex;
    align-items: flex-end;
    justify-content: space-between;
}

.insight-card-value {
    font-family: 'Jost', sans-serif;
    font-size: 0.82rem;
    color: #c9a0aa;
    flex: 1;
}

.insight-card-minibar {
    flex-shrink: 0;
    margin-left: 0.5rem;
    align-self: flex-end;
}

/* ── BUTTONS ──────────────────────────────────────────────── */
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

/* ── ALERTS & FORMS ───────────────────────────────────────── */
div[data-testid="stAlert"] {
    border-radius: 8px;
    border-left-width: 3px !important;
}

/* ── SELECTBOX (date range) ───────────────────────────────── */
div[data-testid="stSelectbox"] > label { display: none !important; }
div[data-testid="stSelectbox"] > div > div {
    background: rgba(201,107,126,0.08) !important;
    border: 1px solid rgba(201,107,126,0.28) !important;
    border-radius: 20px !important;
    font-family: 'Jost', sans-serif !important;
    font-size: 0.72rem !important;
    letter-spacing: 0.1em !important;
    color: #c9a0aa !important;
    min-height: 0 !important;
}

/* ── FORECASTS & CHARTS (legacy, preserve for expanders) ──── */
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
.confidence-high   { color: #7ec99a; border: 1px solid rgba(126,201,154,0.4); }
.confidence-medium { color: #e8b86d; border: 1px solid rgba(232,184,109,0.4); }
.confidence-low    { color: #c97a7a; border: 1px solid rgba(201,122,122,0.4); }

/* ── SCHEDULE / OPTIMIZER WIDGETS ────────────────────────── */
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
.opt-event-date  { font-family: 'Jost', sans-serif; font-size: 0.72rem; color: #7a5a64; min-width: 90px; }
.opt-event-name  { font-family: 'Cormorant Garamond', serif; font-size: 1rem; color: #ede0e5; min-width: 160px; }
.opt-event-rev   { font-family: 'Jost', sans-serif; font-size: 0.82rem; color: #c9a0aa; min-width: 80px; }
.opt-event-factor{ font-family: 'Jost', sans-serif; font-size: 0.75rem; color: #7a5a64; font-style: italic; flex: 1; }
.opt-prev-row {
    display: flex;
    align-items: baseline;
    gap: 0.8rem;
    padding: 0.38rem 0;
    border-bottom: 1px solid rgba(201,107,126,0.07);
}
.opt-prev-row:last-child { border-bottom: none; }
.opt-actual-badge-pos { font-family: 'Jost', sans-serif; font-size: 0.72rem; color: #7ec99a; min-width: 70px; }
.opt-actual-badge-neg { font-family: 'Jost', sans-serif; font-size: 0.72rem; color: #c97a7a; min-width: 70px; }
</style>
"""


def inject_theme() -> None:
    st.markdown(ROSE_CSS, unsafe_allow_html=True)
