"""
Zippto Night Owl – Are Late-Night Orders Making or Losing Money?
Run from project root: streamlit run dashboard/app.py
"""
import sys
from pathlib import Path
import numpy as _np
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from scipy.stats import norm as _norm

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.data_loader import load_all
from src.metrics import (
    add_contribution, night_store_fixed_cost, contribution_summary,
    city_night_contribution, refund_rate, experiment_summary,
    frequency_lift, conversion_diff, ontime_rate, night_repeat_customers,
    hourly_orders, weekly_orders,
)

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Zippto Night Owl Analytics",
    page_icon="🌙",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── CSS ───────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

html, body, [data-testid="stAppViewContainer"] {
  background: #080c12 !important;
  color: #e2e8f0;
  font-family: 'Inter', sans-serif;
}
[data-testid="stSidebar"] {
  background: #0f1623 !important;
  border-right: 1px solid #1e2a3a;
}
[data-testid="stSidebar"] * { color: #cbd5e1 !important; }
[data-testid="stSidebar"] .stRadio label,
[data-testid="stSidebar"] .stMultiSelect label { color: #94a3b8 !important; font-size:.78rem; }
.block-container { padding: 1.8rem 2.8rem 3rem 2.8rem; max-width: 1600px; }
h1, h2, h3 { color: #f1f5f9 !important; font-family: 'Inter', sans-serif; }

/* ── Section header ── */
.sec-hdr {
  display: flex; align-items: center; gap: .6rem;
  font-size: .72rem; font-weight: 700; color: #64748b;
  text-transform: uppercase; letter-spacing: .12em;
  border-bottom: 1px solid #1e2a3a;
  padding-bottom: .5rem; margin: 2.2rem 0 1.4rem 0;
}
.sec-hdr span { color: #3b82f6; font-size: 1rem; }

/* ── KPI card ── */
.kpi {
  background: linear-gradient(135deg, #0f1623 0%, #111827 100%);
  border: 1px solid #1e2a3a;
  border-radius: 12px;
  padding: 1.1rem 1.3rem 1rem 1.3rem;
  position: relative; overflow: hidden;
}
.kpi::before {
  content: ''; position: absolute; top: 0; left: 0;
  width: 3px; height: 100%; background: var(--accent, #3b82f6);
  border-radius: 12px 0 0 12px;
}
.kpi-label {
  font-size: .68rem; font-weight: 600; color: #64748b;
  text-transform: uppercase; letter-spacing: .1em; margin-bottom: .35rem;
}
.kpi-value {
  font-size: 1.65rem; font-weight: 700; color: #f1f5f9; line-height: 1.1;
}
.kpi-value.pos { color: #22c55e; }
.kpi-value.neg { color: #ef4444; }
.kpi-value.warn { color: #f59e0b; }
.kpi-delta {
  font-size: .72rem; margin-top: .3rem; color: #64748b;
}
.kpi-delta.up   { color: #22c55e; }
.kpi-delta.down { color: #ef4444; }

/* ── Alert boxes ── */
.box {
  border-radius: 8px; padding: .85rem 1.1rem;
  margin: .7rem 0; font-size: .86rem; line-height: 1.6;
  border-left: 3px solid;
}
.box-info   { background: #0f1e35; border-color: #3b82f6; color: #93c5fd; }
.box-warn   { background: #1c1505; border-color: #f59e0b; color: #fcd34d; }
.box-danger { background: #1c0a0a; border-color: #ef4444; color: #fca5a5; }
.box-green  { background: #071a0f; border-color: #22c55e; color: #86efac; }

/* ── Recommendation card ── */
.rec {
  background: #0f1623; border: 1px solid #1e2a3a;
  border-radius: 10px; padding: 1rem 1.3rem;
  margin: .5rem 0; font-size: .86rem; color: #cbd5e1; line-height: 1.6;
}
.rec-title { font-weight: 700; color: #60a5fa; margin-bottom: .3rem; font-size: .9rem; }

/* ── Verdict box ── */
.verdict {
  background: linear-gradient(135deg, #0f1623 0%, #0a1628 100%);
  border: 1px solid #1e3a5f; border-radius: 12px;
  padding: 1.5rem 1.8rem; margin-top: .8rem;
}
.verdict-title { font-size: 1rem; font-weight: 700; color: #60a5fa; margin-bottom: .6rem; }
.verdict-body  { color: #cbd5e1; font-size: .9rem; line-height: 1.75; }

/* ── Filter badge ── */
.filter-badge {
  display: inline-block; background: #1e3a5f; color: #93c5fd;
  border-radius: 20px; padding: .15rem .65rem;
  font-size: .72rem; font-weight: 600; margin-left: .4rem;
}

/* ── Divider ── */
hr { border-color: #1e2a3a !important; margin: 1.2rem 0; }

/* ── Dataframe ── */
[data-testid="stDataFrame"] { border-radius: 8px; overflow: hidden; }
iframe { border-radius: 8px; }

/* ── Plotly chart container ── */
.stPlotlyChart { border-radius: 10px; }

/* ── Sidebar nav link ── */
.nav-link {
  display: flex; align-items: center; gap: .6rem;
  padding: .28rem .4rem .28rem .3rem;
  border-radius: 6px;
  color: #64748b !important; font-size: .78rem; font-weight: 500;
  text-decoration: none; cursor: pointer;
  transition: background .15s, color .15s;
  border: none; background: transparent; width: 100%; text-align: left;
  letter-spacing: .01em;
}
.nav-link:hover { background: #131e2e !important; color: #cbd5e1 !important; }
.nav-link:hover .nav-icon-box { background: #1e3a5f !important; border-color: #2d5a8e !important; }
.nav-link:hover .nav-icon-box .nav-svg { stroke: #60a5fa !important; }

/* rectangular icon box */
.nav-icon-box {
  flex-shrink: 0;
  display: flex; align-items: center; justify-content: center;
  width: 26px; height: 22px;
  background: #0f1e2e;
  border: 1px solid #1e2a3a;
  border-radius: 5px;
  transition: background .15s, border-color .15s;
}
.nav-icon-box .nav-svg {
  width: 12px; height: 12px;
  stroke: #475569;
  stroke-width: 1.8;
  fill: none;
  stroke-linecap: round; stroke-linejoin: round;
  transition: stroke .15s;
}
.nav-link-text { flex: 1; line-height: 1.2; }
.nav-num {
  font-size: .58rem; color: #2d3f55; min-width: .9rem;
  font-variant-numeric: tabular-nums; letter-spacing: .04em;
  text-align: right;
}
.nav-section-group {
  font-size: .58rem; font-weight: 700; color: #2d3f55;
  text-transform: uppercase; letter-spacing: .14em;
  padding: .85rem .4rem .25rem .4rem;
}

/* ── Scenario label ── */
.scenario-label {
  display: inline-block; background: #1c1505; color: #f59e0b;
  border: 1px solid #92400e; border-radius: 4px;
  padding: .1rem .5rem; font-size: .72rem; font-weight: 700;
  letter-spacing: .05em; margin-bottom: .5rem;
}
</style>
""", unsafe_allow_html=True)

# ── Plotly template ───────────────────────────────────────────────────────────
_BG   = "#080c12"
_CARD = "#0f1623"
_GRID = "#1e2a3a"
TMPL  = dict(layout=go.Layout(
    paper_bgcolor=_CARD, plot_bgcolor=_BG,
    font=dict(color="#94a3b8", family="Inter, sans-serif", size=12),
    xaxis=dict(gridcolor=_GRID, linecolor=_GRID, zerolinecolor=_GRID),
    yaxis=dict(gridcolor=_GRID, linecolor=_GRID, zerolinecolor=_GRID),
    legend=dict(bgcolor=_CARD, bordercolor=_GRID, borderwidth=1),
    margin=dict(l=44, r=20, t=44, b=40),
    hoverlabel=dict(bgcolor="#1e2a3a", bordercolor="#334155", font_color="#e2e8f0"),
))

C_DAY  = "#3b82f6"
C_NGHT = "#8b5cf6"
C_POS  = "#22c55e"
C_NEG  = "#ef4444"
C_WARN = "#f59e0b"
CITY_C = {"Bengaluru": "#3b82f6", "Mumbai": "#22c55e",
           "Gurugram": "#f59e0b", "Hyderabad": "#ef4444"}

# ── Helpers ───────────────────────────────────────────────────────────────────
def kpi(label, value, cls="", delta="", dcls="", accent="#3b82f6"):
    d = f'<div class="kpi-delta {dcls}">{delta}</div>' if delta else ""
    return (f'<div class="kpi" style="--accent:{accent}">'
            f'<div class="kpi-label">{label}</div>'
            f'<div class="kpi-value {cls}">{value}</div>{d}</div>')

def box(text, kind="info"):
    return f'<div class="box box-{kind}">{text}</div>'

def rec(n, title, body):
    return (f'<div class="rec"><div class="rec-title">{n}. {title}</div>{body}</div>')

def sec(icon, title, anchor):
    st.markdown(f'<a id="{anchor}"></a>'
                f'<div class="sec-hdr"><span>{icon}</span>{title}</div>',
                unsafe_allow_html=True)

def chart(fig):
    fig.update_layout(template=TMPL)
    st.plotly_chart(fig, width="stretch")

# ── Data loading ──────────────────────────────────────────────────────────────
@st.cache_data(show_spinner="Loading data…")
def get_data():
    d = load_all()
    contrib    = add_contribution(d["delivered"], d["rider_costs"])
    fixed      = night_store_fixed_cost(d["orders_raw"], d["stores"])
    summary    = contribution_summary(contrib, fixed)
    city_night = city_night_contribution(contrib, fixed)
    rr         = refund_rate(d["delivered"], d["refunds"])
    exp        = experiment_summary(d["delivered"], d["experiment"])
    ontime     = ontime_rate(d["delivered"])
    repeat     = night_repeat_customers(d["delivered"])
    hourly     = hourly_orders(d["delivered"])
    weekly     = weekly_orders(d["delivered"])
    lift       = frequency_lift(exp)
    cdiff      = conversion_diff(exp)
    return dict(
        delivered=d["delivered"], refunds=d["refunds"],
        rider_costs=d["rider_costs"],
        contrib=contrib, fixed=fixed, summary=summary,
        city_night=city_night, rr=rr, exp=exp,
        ontime=ontime, repeat=repeat, hourly=hourly,
        weekly=weekly, lift=lift, conv_diff=cdiff,
    )

data      = get_data()
delivered = data["delivered"]
summary   = data["summary"]

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 🌙 Night Owl")
    st.markdown("**Zippto Analytics**")
    st.markdown("---")
    st.markdown("#### Filters")
    all_cities = sorted(delivered["city"].dropna().unique().tolist())
    sel_cities = st.multiselect("City", all_cities, default=all_cities)
    sel_period = st.radio("Time Period", ["All", "Day", "Night"], index=0)
    st.markdown("---")
    st.markdown("#### Navigation")
    nav_html = """
    <div class="nav-section-group">Analysis</div>
    <a href="#s1" class="nav-link" onclick="document.getElementById('s1').scrollIntoView({behavior:'smooth'});return false;"><span class="nav-icon-box"><svg class="nav-svg" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg></span><span class="nav-link-text">Executive Overview</span><span class="nav-num">01</span></a>
    <a href="#s2" class="nav-link" onclick="document.getElementById('s2').scrollIntoView({behavior:'smooth'});return false;"><span class="nav-icon-box"><svg class="nav-svg" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg"><polyline points="23 6 13.5 15.5 8.5 10.5 1 18"/><polyline points="17 6 23 6 23 12"/></svg></span><span class="nav-link-text">Demand & Order Trends</span><span class="nav-num">02</span></a>
    <a href="#s3" class="nav-link" onclick="document.getElementById('s3').scrollIntoView({behavior:'smooth'});return false;"><span class="nav-icon-box"><svg class="nav-svg" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg"><line x1="12" y1="1" x2="12" y2="23"/><path d="M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6"/></svg></span><span class="nav-link-text">Financial Performance</span><span class="nav-num">03</span></a>
    <a href="#s4" class="nav-link" onclick="document.getElementById('s4').scrollIntoView({behavior:'smooth'});return false;"><span class="nav-icon-box"><svg class="nav-svg" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg"><path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><polyline points="9 22 9 12 15 12 15 22"/></svg></span><span class="nav-link-text">City-wise Profitability</span><span class="nav-num">04</span></a>
    <a href="#s5" class="nav-link" onclick="document.getElementById('s5').scrollIntoView({behavior:'smooth'});return false;"><span class="nav-icon-box"><svg class="nav-svg" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg></span><span class="nav-link-text">Customer Behaviour</span><span class="nav-num">05</span></a>
    <div class="nav-section-group">Operations</div>
    <a href="#s6" class="nav-link" onclick="document.getElementById('s6').scrollIntoView({behavior:'smooth'});return false;"><span class="nav-icon-box"><svg class="nav-svg" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg"><polyline points="1 4 1 10 7 10"/><path d="M3.51 15a9 9 0 1 0 .49-3.51"/></svg></span><span class="nav-link-text">Refund & Delivery Ops</span><span class="nav-num">06</span></a>
    <a href="#s7" class="nav-link" onclick="document.getElementById('s7').scrollIntoView({behavior:'smooth'});return false;"><span class="nav-icon-box"><svg class="nav-svg" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg"><path d="M9 3H5a2 2 0 0 0-2 2v4m6-6h10a2 2 0 0 1 2 2v4M9 3v11m0 0H5a2 2 0 0 0-2 2v2a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-2a2 2 0 0 0-2-2h-4m-6 0h6"/></svg></span><span class="nav-link-text">Experiment Analysis</span><span class="nav-num">07</span></a>
    <div class="nav-section-group">Strategy</div>
    <a href="#s8" class="nav-link" onclick="document.getElementById('s8').scrollIntoView({behavior:'smooth'});return false;"><span class="nav-icon-box"><svg class="nav-svg" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg></span><span class="nav-link-text">Recommendations</span><span class="nav-num">08</span></a>
    <a href="#s9" class="nav-link" onclick="document.getElementById('s9').scrollIntoView({behavior:'smooth'});return false;"><span class="nav-icon-box"><svg class="nav-svg" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg"><line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/></svg></span><span class="nav-link-text">Break-Even Analysis</span><span class="nav-num">09</span></a>
    <a href="#s10" class="nav-link" onclick="document.getElementById('s10').scrollIntoView({behavior:'smooth'});return false;"><span class="nav-icon-box"><svg class="nav-svg" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg></span><span class="nav-link-text">Refund Root-Cause</span><span class="nav-num">10</span></a>
    <div class="nav-section-group">Reference</div>
    <a href="#s11" class="nav-link" onclick="document.getElementById('s11').scrollIntoView({behavior:'smooth'});return false;"><span class="nav-icon-box"><svg class="nav-svg" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg"><line x1="4" y1="21" x2="4" y2="14"/><line x1="4" y1="10" x2="4" y2="3"/><line x1="12" y1="21" x2="12" y2="12"/><line x1="12" y1="8" x2="12" y2="3"/><line x1="20" y1="21" x2="20" y2="16"/><line x1="20" y1="12" x2="20" y2="3"/><line x1="1" y1="14" x2="7" y2="14"/><line x1="9" y1="8" x2="15" y2="8"/><line x1="17" y1="16" x2="23" y2="16"/></svg></span><span class="nav-link-text">What-If Simulator</span><span class="nav-num">11</span></a>
    <a href="#s12" class="nav-link" onclick="document.getElementById('s12').scrollIntoView({behavior:'smooth'});return false;"><span class="nav-icon-box"><svg class="nav-svg" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/></svg></span><span class="nav-link-text">Methodology</span><span class="nav-num">12</span></a>
    <a href="#s13" class="nav-link" onclick="document.getElementById('s13').scrollIntoView({behavior:'smooth'});return false;"><span class="nav-icon-box"><svg class="nav-svg" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg></span><span class="nav-link-text">Export</span><span class="nav-num">13</span></a>
    """
    st.markdown(nav_html, unsafe_allow_html=True)
    st.markdown("---")
    st.caption("Data: 03 Aug – 23 Nov 2026")

# ── Apply filters ─────────────────────────────────────────────────────────────
filt = delivered.copy()
if sel_cities:
    filt = filt[filt["city"].isin(sel_cities)]
if sel_period != "All":
    filt = filt[filt["time_period"] == sel_period]

# Recompute metrics from filtered data
_filt_contrib  = add_contribution(filt, data["rider_costs"])
_filt_fixed    = data["fixed"]
_filt_summary  = contribution_summary(_filt_contrib, _filt_fixed)
_filt_rr       = refund_rate(filt, data["refunds"])
_filt_ontime   = ontime_rate(filt)
_filt_repeat   = night_repeat_customers(filt)

def _safe_row(df, col, val):
    rows = df[df[col] == val]
    return rows.iloc[0] if len(rows) else None

_day_row   = _safe_row(_filt_summary, "time_period", "Day")
_night_row = _safe_row(_filt_summary, "time_period", "Night")
_full_night = summary[summary["time_period"] == "Night"].iloc[0]  # always full-dataset

_total_orders = len(filt)
_night_orders = len(filt[filt["time_period"] == "Night"])
_night_share  = 100.0 * _night_orders / _total_orders if _total_orders else 0
_total_gmv    = filt["gmv"].sum()

_rr_day_val   = _filt_rr[_filt_rr["time_period"] == "Day"]["refund_rate_pct"].iloc[0] \
                if "Day" in _filt_rr["time_period"].values else 0.0
_rr_night_val = _filt_rr[_filt_rr["time_period"] == "Night"]["refund_rate_pct"].iloc[0] \
                if "Night" in _filt_rr["time_period"].values else 0.0

_ot_night = _filt_ontime[_filt_ontime["time_period"] == "Night"]["on_time_pct"].iloc[0] \
            if "Night" in _filt_ontime["time_period"].values else 0.0

# Filter badge
_active_filters = []
if sel_cities != all_cities:
    _active_filters.append(f"{len(sel_cities)} cities")
if sel_period != "All":
    _active_filters.append(sel_period)
_badge = (f' <span class="filter-badge">Filtered: {", ".join(_active_filters)}</span>'
          if _active_filters else "")

# ── Page header ───────────────────────────────────────────────────────────────
st.markdown(
    f'<h1 style="margin-bottom:.2rem">🌙 Zippto Night Owl Analytics{_badge}</h1>',
    unsafe_allow_html=True,
)
st.markdown(
    '<p style="color:#64748b;font-size:.9rem;margin-top:0">'
    'Are Late-Night Orders Making or Losing Money? &nbsp;·&nbsp; '
    'Data period: 03 Aug – 23 Nov 2026 &nbsp;·&nbsp; '
    'All metrics validated against SQL and notebook</p>',
    unsafe_allow_html=True,
)
st.markdown("<hr>", unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════════════════════════
# 1. EXECUTIVE OVERVIEW
# ═══════════════════════════════════════════════════════════════════════════════
sec("📊", "Executive Overview", "s1")

st.markdown(
    '<div class="box box-info" style="margin-bottom:1.1rem">'
    '<strong>Business question:</strong> Is the Night Owl programme — late-night delivery '
    'between 00:00 and 03:59 IST — generating profit or destroying value across '
    'Zippto’s four cities?'
    '</div>',
    unsafe_allow_html=True,
)
st.markdown(
    '<p style="color:#94a3b8;font-size:.88rem;line-height:1.7;margin-bottom:1rem">'
    'The metrics below cover 316,981 delivered orders across 03 Aug– 23 Nov 2026. '
    'Night orders (00:00–03:59) represent 9.26% of volume but carry a fundamentally '
    'different cost structure. Contribution figures are <em>after</em> all variable costs '
    '(rider, packaging) and the fixed nightly store-staffing cost allocated per order.'
    '</p>',
    unsafe_allow_html=True,
)

c1, c2, c3, c4, c5, c6 = st.columns(6)
c1.markdown(kpi("Delivered Orders", f"{_total_orders:,}"), unsafe_allow_html=True)
c2.markdown(kpi("Delivered GMV", f"₹{_total_gmv/1e7:.2f} Cr"), unsafe_allow_html=True)
c3.markdown(kpi("Night Orders", f"{_night_orders:,}", "warn", accent=C_WARN), unsafe_allow_html=True)
c4.markdown(kpi("Night Share", f"{_night_share:.2f}%", "warn", accent=C_WARN), unsafe_allow_html=True)

if _day_row is not None:
    c5.markdown(kpi("Day Contrib/Order", f"₹{_day_row['contribution_per_order']:.2f}",
                    "pos", accent=C_POS), unsafe_allow_html=True)
if _night_row is not None:
    _gap = (_day_row["contribution_per_order"] - _night_row["contribution_per_order"]) if _day_row is not None else 0
    c6.markdown(kpi("Night Contrib/Order",
                    f"−₹{abs(_night_row['contribution_per_order']):.2f}",
                    "neg", delta=f"₹{_gap:.2f} gap vs day", dcls="down", accent=C_NEG),
                unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)
r1, r2, r3, r4 = st.columns(4)
r1.markdown(kpi("Day Refund Rate",   f"{_rr_day_val:.2f}%",   "pos", accent=C_POS), unsafe_allow_html=True)
_mult = round(_rr_night_val / _rr_day_val, 2) if _rr_day_val else 0
r2.markdown(kpi("Night Refund Rate", f"{_rr_night_val:.2f}%", "neg",
                delta=f"{_mult:.2f}× day rate", dcls="down", accent=C_NEG), unsafe_allow_html=True)
r3.markdown(kpi("Night On-Time",     f"{_ot_night:.1f}%",     "pos", accent=C_POS), unsafe_allow_html=True)
r4.markdown(kpi("Night Repeat Rate", f"{_filt_repeat['repeat_pct']:.1f}%", "pos", accent=C_POS), unsafe_allow_html=True)

st.markdown(box(
    "⚠️ <strong>Bottom line:</strong> Night operations lose <strong>₹93.01 per order</strong> "
    "after fixed store costs, against a day profit of ₹97.33. All four cities are loss-making. "
    "The programme requires structural changes before any expansion.", "danger"),
    unsafe_allow_html=True)

st.markdown(
    '<div class="box box-info" style="margin-top:.8rem">'
    '<strong>Business interpretation:</strong> The ₹190.34 gap between day and night '
    'contribution per order is not primarily a revenue problem — night average order value '
    'is only ₹101 lower than day. The gap is driven by fixed store-staffing costs (₹2,300 per '
    'store per night) spread over too few orders. Until order density improves substantially, '
    'the programme will remain loss-making regardless of demand growth.'
    '</div>',
    unsafe_allow_html=True,
)

# ═══════════════════════════════════════════════════════════════════════════════
# 2. DEMAND & ORDER TRENDS
# ═══════════════════════════════════════════════════════════════════════════════
sec("📈", "Demand &amp; Order Trends", "s2")

st.markdown(
    '<div class="box box-info" style="margin-bottom:1.1rem">'
    '<strong>Business question:</strong> When do customers order, how large is the night '
    'window relative to total demand, and is demand growing or stable?'
    '</div>',
    unsafe_allow_html=True,
)
st.markdown(
    '<p style="color:#94a3b8;font-size:.88rem;line-height:1.7;margin-bottom:.6rem">'
    'Understanding demand shape is essential before evaluating the night programme. '
    'The charts below show when orders arrive across the day, how volume has trended '
    'week-on-week, and how the night window compares to daytime across cities. '
    'Night is defined as 00:00–03:59 IST. '
    '<strong>Key finding:</strong> Peak demand is 18:00–20:00 IST; night orders account '
    'for just 9.26% of volume concentrated in a 4-hour window.'
    '</p>',
    unsafe_allow_html=True,
)

col_a, col_b = st.columns(2)
with col_a:
    _h = hourly_orders(filt)
    fig = go.Figure(go.Bar(
        x=_h["hour"], y=_h["orders"],
        marker_color=[C_NGHT if h <= 3 else C_DAY for h in _h["hour"]],
        hovertemplate="Hour %{x}:00 — %{y:,} orders<extra></extra>",
    ))
    fig.update_layout(title="Hourly Order Distribution",
                      xaxis=dict(tickmode="linear", dtick=2, title="Hour (IST)"),
                      yaxis_title="Orders")
    chart(fig)

with col_b:
    _w = weekly_orders(filt)
    fig = go.Figure(go.Scatter(
        x=_w["week"], y=_w["orders"], mode="lines+markers",
        line=dict(color=C_DAY, width=2), marker=dict(size=4),
        fill="tozeroy", fillcolor="rgba(59,130,246,0.07)",
        hovertemplate="%{x|%d %b} — %{y:,} orders<extra></extra>",
    ))
    fig.update_layout(title="Weekly Order Volume", xaxis_title="Week", yaxis_title="Orders")
    chart(fig)

col_c, col_d = st.columns(2)
with col_c:
    _dn = len(filt[filt["time_period"] == "Night"])
    _dd = len(filt[filt["time_period"] == "Day"])
    _ns = 100 * _dn / (_dn + _dd) if (_dn + _dd) else 0
    fig = go.Figure(go.Pie(
        labels=["Day", "Night"], values=[_dd, _dn], hole=0.62,
        marker_colors=[C_DAY, C_NGHT],
        hovertemplate="%{label}: %{value:,} (%{percent})<extra></extra>",
    ))
    fig.update_layout(
        title="Day vs Night Order Split",
        annotations=[dict(text=f"{_ns:.1f}%<br><span style='font-size:11px'>Night</span>",
                          x=0.5, y=0.5, showarrow=False, font_color=C_NGHT, font_size=18)],
    )
    chart(fig)

with col_d:
    _cv = filt.groupby(["city", "time_period"]).size().reset_index(name="orders")
    fig = px.bar(_cv, x="city", y="orders", color="time_period", barmode="group",
                 color_discrete_map={"Day": C_DAY, "Night": C_NGHT},
                 labels={"orders": "Orders", "city": "City", "time_period": "Period"},
                 title="Orders by City & Period")
    fig.update_traces(hovertemplate="%{x} · %{data.name}: %{y:,}<extra></extra>")
    chart(fig)

col_e, col_f = st.columns(2)
with col_e:
    _aov = filt.groupby("time_period")["gmv"].mean().reset_index()
    fig = go.Figure(go.Bar(
        x=_aov["time_period"], y=_aov["gmv"],
        marker_color=[C_NGHT if p == "Night" else C_DAY for p in _aov["time_period"]],
        text=[f"₹{v:.0f}" for v in _aov["gmv"]], textposition="outside",
        hovertemplate="%{x}: ₹%{y:.2f} AOV<extra></extra>",
    ))
    fig.update_layout(title="Average Order Value — Day vs Night", yaxis_title="₹ AOV")
    chart(fig)

with col_f:
    _nsc = (delivered.groupby(["city", "time_period"]).size().reset_index(name="orders")
            .pivot(index="city", columns="time_period", values="orders").fillna(0)
            .assign(ns=lambda x: 100 * x.get("Night", 0) / (x.get("Day", 0) + x.get("Night", 0)))
            .reset_index().sort_values("ns", ascending=False))
    fig = go.Figure(go.Bar(
        x=_nsc["city"], y=_nsc["ns"],
        marker_color=[CITY_C.get(c, C_NGHT) for c in _nsc["city"]],
        text=[f"{v:.1f}%" for v in _nsc["ns"]], textposition="outside",
        hovertemplate="%{x}: %{y:.2f}% night share<extra></extra>",
    ))
    fig.update_layout(title="Night Order Share by City (full dataset)", yaxis_title="% Night Orders")
    chart(fig)

st.markdown(box(
    "📈 <strong>Business implication:</strong> Night demand is real but thin. "
    "9.26% of orders in 4 hours means each active store handles very few night orders — "
    "the root cause of the fixed-cost problem. Stable weekly volume confirms demand is not "
    "growing fast enough on its own to solve the density problem."),
    unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════════════════════════
# 3. FINANCIAL PERFORMANCE
# ═══════════════════════════════════════════════════════════════════════════════
sec("💰", "Financial Performance", "s3")

st.markdown(
    '<div class="box box-info" style="margin-bottom:1.1rem">'
    '<strong>Business question:</strong> What is the full profit-and-loss picture for night '
    'versus day operations, and what cost components make night orders loss-making?'
    '</div>',
    unsafe_allow_html=True,
)
st.markdown(
    '<p style="color:#94a3b8;font-size:.88rem;line-height:1.7;margin-bottom:1rem">'
    'Contribution margin measures what remains after deducting all costs directly '
    'attributable to an order: rider cost, packaging (₹7 flat), and the nightly '
    'store-staffing cost (₹2,300 per store per night) allocated across actual night orders. '
    'GMV figures below use the full dataset regardless of the sidebar filter.'
    '</p>',
    unsafe_allow_html=True,
)

_rr_full = data["rr"]
_del_gmv       = _rr_full["delivered_gmv"].sum()
_ref_gmv       = _rr_full["refund_gmv"].sum()
_net_gmv       = _del_gmv - _ref_gmv
_del_gmv_night = _rr_full[_rr_full["time_period"] == "Night"]["delivered_gmv"].iloc[0]
_ref_gmv_night = _rr_full[_rr_full["time_period"] == "Night"]["refund_gmv"].iloc[0]

f1, f2, f3, f4, f5 = st.columns(5)
f1.markdown(kpi("Delivered GMV",  f"₹{_del_gmv/1e7:.2f} Cr"), unsafe_allow_html=True)
f2.markdown(kpi("Refunded GMV",   f"₹{_ref_gmv/1e5:.2f} L",  "neg", accent=C_NEG), unsafe_allow_html=True)
f3.markdown(kpi("Net GMV",        f"₹{_net_gmv/1e7:.2f} Cr", "pos", accent=C_POS), unsafe_allow_html=True)
f4.markdown(kpi("Night Del. GMV", f"₹{_del_gmv_night/1e5:.2f} L", "warn", accent=C_WARN), unsafe_allow_html=True)
f5.markdown(kpi("Night Ref. GMV", f"₹{_ref_gmv_night/1e5:.2f} L", "neg",
                delta=f"{_ref_gmv_night/_del_gmv_night*100:.2f}% of night GMV",
                dcls="down", accent=C_NEG), unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

st.markdown(
    '<p style="color:#64748b;font-size:.82rem;margin:.4rem 0 .8rem 0">'
    '<strong>Key finding:</strong> Day operations earn ₹97.33 per order. '
    'Night operations lose ₹93.01 per order after fixed costs — a ₹190.34 swing. '
    'Before fixed costs, night variable contribution is positive at ₹48.71 per order, '
    'but the ₹141.72 fixed-cost allocation per night order eliminates it entirely.'
    '</p>',
    unsafe_allow_html=True,
)
# Use full-dataset summary for financial charts (always shows full picture)
_s_day   = summary[summary["time_period"] == "Day"].iloc[0]
_s_night = summary[summary["time_period"] == "Night"].iloc[0]

col_g, col_h = st.columns(2)
with col_g:
    fig = go.Figure(go.Bar(
        x=["Day", "Night"],
        y=[_s_day["contribution_per_order"], _s_night["contribution_per_order"]],
        marker_color=[C_POS, C_NEG],
        text=[f"₹{_s_day['contribution_per_order']:.2f}", f"₹{_s_night['contribution_per_order']:.2f}"],
        textposition="outside",
        hovertemplate="%{x}: ₹%{y:.2f}/order<extra></extra>",
    ))
    fig.add_hline(y=0, line_color="#475569", line_width=1)
    fig.update_layout(title="Contribution Margin per Order (full dataset)", yaxis_title="₹ per Order")
    chart(fig)

with col_h:
    _nr  = _s_night["net_revenue"] / _s_night["delivered_orders"]
    _rc  = _s_night["rider_cost"]  / _s_night["delivered_orders"]
    _pk  = 7.0
    _sf  = data["fixed"]["fixed_night_store_cost"].sum() / _s_night["delivered_orders"]
    fig = go.Figure(go.Waterfall(
        orientation="v",
        measure=["absolute", "relative", "relative", "relative", "total"],
        x=["Net Revenue", "Rider Cost", "Packaging", "Store Fixed", "Contribution"],
        y=[_nr, -_rc, -_pk, -_sf, _s_night["contribution_per_order"]],
        text=[f"₹{v:.1f}" for v in [_nr, -_rc, -_pk, -_sf, _s_night["contribution_per_order"]]],
        textposition="outside",
        connector=dict(line=dict(color=_GRID)),
        increasing=dict(marker_color=C_POS),
        decreasing=dict(marker_color=C_NEG),
        totals=dict(marker_color=C_NEG),
        hovertemplate="%{x}: ₹%{y:.2f}<extra></extra>",
    ))
    fig.update_layout(title="Night Order Cost Waterfall (avg per order)", yaxis_title="₹")
    chart(fig)

st.markdown("**Day vs Night — Full P&L Summary**")
_pl = summary[["time_period","delivered_orders","net_revenue","rider_cost",
               "packaging_cost","contribution_before_store",
               "night_store_cost","total_contribution","contribution_per_order"]].copy()
_pl.columns = ["Period","Orders","Net Revenue","Rider Cost","Packaging",
               "Contrib Before Store","Store Fixed","Total Contribution","Contrib/Order"]
st.dataframe(
    _pl.style.format({
        "Orders": "{:,.0f}", "Net Revenue": "₹{:,.0f}", "Rider Cost": "₹{:,.0f}",
        "Packaging": "₹{:,.0f}", "Contrib Before Store": "₹{:,.0f}",
        "Store Fixed": "₹{:,.0f}", "Total Contribution": "₹{:,.0f}", "Contrib/Order": "₹{:,.2f}",
    }).map(lambda v: "color:#ef4444" if isinstance(v, (int, float)) and v < 0
           else "color:#22c55e" if isinstance(v, (int, float)) and v > 0 else "",
           subset=["Total Contribution", "Contrib/Order"]),
    width="stretch",
)
st.markdown(box(
    "💸 <strong>Why night orders lose money:</strong> Fixed store costs (₹4,158,400 across 4 cities × 113 nights) "
    "are spread over only 29,343 night orders — adding <strong>₹141.72 fixed cost per order</strong>. "
    "Variable contribution before fixed costs is ₹48.71/order, insufficient to absorb the burden.", "danger"),
    unsafe_allow_html=True)

st.markdown(
    '<div class="box box-info" style="margin-top:.8rem">'
    '<strong>Business implication:</strong> The waterfall chart above shows the cost anatomy '
    'of a single night order. Rider cost and packaging are manageable; the store fixed-cost '
    'allocation is the decisive factor. Management has two levers: increase night order volume '
    '(to spread the fixed cost) or reduce the number of active night stores per city '
    '(to lower the fixed cost base). Both are modelled in Sections 9 and 11.'
    '</div>',
    unsafe_allow_html=True,
)

# ═══════════════════════════════════════════════════════════════════════════════
# 4. CITY-WISE PROFITABILITY
# ═══════════════════════════════════════════════════════════════════════════════
sec("🏙️", "City-wise Profitability", "s4")

city_night = data["city_night"]

col_g, col_h = st.columns(2)
with col_g:
    fig = go.Figure(go.Bar(
        x=city_night["city"], y=city_night["contribution_per_order"],
        marker_color=[CITY_C.get(c, C_NEG) for c in city_night["city"]],
        text=[f"₹{v:.2f}" for v in city_night["contribution_per_order"]],
        textposition="outside",
        hovertemplate="%{x}: ₹%{y:.2f}/order<extra></extra>",
    ))
    fig.add_hline(y=0, line_color="#475569", line_width=1)
    fig.update_layout(title="Night Contribution per Order by City", yaxis_title="₹ per Order")
    chart(fig)

with col_h:
    fig = go.Figure(go.Bar(
        x=city_night["city"], y=city_night["total_contribution"],
        marker_color=[CITY_C.get(c, C_NEG) for c in city_night["city"]],
        text=[f"₹{v/1e5:.2f}L" for v in city_night["total_contribution"]],
        textposition="outside",
        hovertemplate="%{x}: ₹%{y:,.0f}<extra></extra>",
    ))
    fig.add_hline(y=0, line_color="#475569", line_width=1)
    fig.update_layout(title="Total Night Contribution by City", yaxis_title="₹ Total")
    chart(fig)

_ct = city_night[["city","night_orders","net_revenue","rider_cost",
                   "fixed_night_store_cost","total_contribution","contribution_per_order"]].copy()
_ct.columns = ["City","Night Orders","Net Revenue","Rider Cost",
               "Store Fixed Cost","Total Contribution","Contrib/Order"]
st.dataframe(_ct.style.format({
    "Night Orders": "{:,.0f}", "Net Revenue": "₹{:,.0f}", "Rider Cost": "₹{:,.0f}",
    "Store Fixed Cost": "₹{:,.0f}", "Total Contribution": "₹{:,.0f}", "Contrib/Order": "₹{:,.2f}",
}), width="stretch")

st.markdown(box(
    "🏙️ <strong>Worst performers:</strong> Hyderabad (−₹155.76/order) and Gurugram (−₹150.75/order) "
    "have the weakest night economics — fewer night orders spread the same ₹10.4L fixed store cost. "
    "Bengaluru has the most night orders (10,070) and the least negative per-order contribution (−₹53.85).", "warn"),
    unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════════════════════════
# 5. CUSTOMER BEHAVIOUR
# ═══════════════════════════════════════════════════════════════════════════════
sec("👥", "Customer Behaviour", "s5")

_rep   = data["repeat"]
_ont   = data["ontime"]
_ot_d  = _ont[_ont["time_period"] == "Day"]["on_time_pct"].iloc[0]
_ot_n  = _ont[_ont["time_period"] == "Night"]["on_time_pct"].iloc[0]

ci, cj, ck = st.columns(3)
ci.markdown(kpi("Night Customers",       f"{_rep['night_customers']:,}"), unsafe_allow_html=True)
cj.markdown(kpi("Repeat Night Customers", f"{_rep['repeat_pct']:.1f}%", "pos",
                 delta=f"{_rep['repeat_customers']:,} of {_rep['night_customers']:,}",
                 dcls="up", accent=C_POS), unsafe_allow_html=True)
ck.markdown(kpi("Avg Night Orders/Customer", f"{_rep['avg_night_orders']:.2f}", "pos", accent=C_POS),
            unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)
col_l, col_m = st.columns(2)
with col_l:
    fig = go.Figure(go.Pie(
        labels=["Repeat (≥2 orders)", "One-time"],
        values=[_rep["repeat_customers"], _rep["one_time_customers"]],
        hole=0.62, marker_colors=[C_POS, C_WARN],
        hovertemplate="%{label}: %{value:,} (%{percent})<extra></extra>",
    ))
    fig.update_layout(title="Night Customer Retention",
                      annotations=[dict(text=f"{_rep['repeat_pct']:.1f}%<br>Repeat",
                                        x=0.5, y=0.5, showarrow=False,
                                        font_color=C_POS, font_size=18)])
    chart(fig)

with col_m:
    fig = go.Figure(go.Bar(
        x=["Day", "Night"], y=[_ot_d, _ot_n],
        marker_color=[C_DAY, C_NGHT],
        text=[f"{_ot_d:.1f}%", f"{_ot_n:.1f}%"], textposition="outside",
        hovertemplate="%{x}: %{y:.1f}% on-time<extra></extra>",
    ))
    fig.update_layout(title="On-Time Delivery Rate",
                      yaxis=dict(range=[0, 100], title="% On-Time"))
    chart(fig)

st.markdown(box(
    "👥 <strong>Strong retention signal:</strong> 85.7% of night customers placed 2+ night orders (avg 3.27). "
    "Night delivery is operationally better — 80.3% on-time vs 66.5% during the day. "
    "However, high retention does not offset the per-order loss; it compounds total losses."),
    unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════════════════════════
# 6. REFUND & DELIVERY OPERATIONS
# ═══════════════════════════════════════════════════════════════════════════════
sec("↩️", "Refund &amp; Delivery Operations", "s6")

_rr      = data["rr"]
_rrd     = _rr[_rr["time_period"] == "Day"].iloc[0]
_rrn     = _rr[_rr["time_period"] == "Night"].iloc[0]
_rr_mult = round(_rrn["refund_rate_pct"] / _rrd["refund_rate_pct"], 2)

r1, r2, r3, r4, r5 = st.columns(5)
r1.markdown(kpi("Day Refund Orders",   f"{int(_rrd['refund_orders']):,}"), unsafe_allow_html=True)
r2.markdown(kpi("Night Refund Orders", f"{int(_rrn['refund_orders']):,}", "neg", accent=C_NEG), unsafe_allow_html=True)
r3.markdown(kpi("Day Refund Rate",     f"{_rrd['refund_rate_pct']:.2f}%", "pos", accent=C_POS), unsafe_allow_html=True)
r4.markdown(kpi("Night Refund Rate",   f"{_rrn['refund_rate_pct']:.2f}%", "neg",
                 delta=f"{_rr_mult:.2f}× day rate", dcls="down", accent=C_NEG), unsafe_allow_html=True)
r5.markdown(kpi("Night Refund GMV",    f"₹{_rrn['refund_gmv']/1e5:.2f} L", "neg", accent=C_NEG), unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)
col_r1, col_r2 = st.columns(2)
with col_r1:
    fig = go.Figure(go.Bar(
        x=["Day", "Night"], y=[_rrd["refund_rate_pct"], _rrn["refund_rate_pct"]],
        marker_color=[C_POS, C_NEG],
        text=[f"{_rrd['refund_rate_pct']:.2f}%", f"{_rrn['refund_rate_pct']:.2f}%"],
        textposition="outside",
        hovertemplate="%{x}: %{y:.2f}% refund rate<extra></extra>",
    ))
    fig.update_layout(title="Refund Rate — Day vs Night", yaxis_title="Refund Rate (%)")
    chart(fig)

with col_r2:
    fig = go.Figure()
    fig.add_trace(go.Bar(name="Delivered GMV", x=["Day","Night"],
                         y=[_rrd["delivered_gmv"], _rrn["delivered_gmv"]],
                         marker_color=[C_DAY, C_NGHT],
                         hovertemplate="%{x} Delivered: ₹%{y:,.0f}<extra></extra>"))
    fig.add_trace(go.Bar(name="Refunded GMV", x=["Day","Night"],
                         y=[-_rrd["refund_gmv"], -_rrn["refund_gmv"]],
                         marker_color=[C_POS, C_NEG],
                         hovertemplate="%{x} Refunded: ₹%{y:,.0f}<extra></extra>"))
    fig.update_layout(title="Delivered vs Refunded GMV", barmode="relative", yaxis_title="₹ GMV")
    chart(fig)

col_r3, col_r4 = st.columns(2)
with col_r3:
    _ref_city = (data["refunds"].groupby("city")
                 .agg(refund_orders=("order_id","count"), refund_gmv=("gmv","sum"))
                 .reset_index())
    _ref_city["refund_gmv"] = _ref_city["refund_gmv"].abs()
    fig = go.Figure(go.Bar(
        x=_ref_city["city"], y=_ref_city["refund_orders"],
        marker_color=[CITY_C.get(c, C_NEG) for c in _ref_city["city"]],
        text=_ref_city["refund_orders"], textposition="outside",
        hovertemplate="%{x}: %{y:,} refund orders<extra></extra>",
    ))
    fig.update_layout(title="Refund Orders by City", yaxis_title="Refund Orders")
    chart(fig)

with col_r4:
    fig = go.Figure()
    fig.add_trace(go.Bar(name="On-Time", x=["Day","Night"], y=[_ot_d, _ot_n],
                         marker_color=[C_DAY, C_NGHT],
                         text=[f"{_ot_d:.1f}%", f"{_ot_n:.1f}%"], textposition="outside"))
    fig.add_trace(go.Bar(name="Late", x=["Day","Night"], y=[100-_ot_d, 100-_ot_n],
                         marker_color=["rgba(59,130,246,0.15)", "rgba(139,92,246,0.15)"]))
    fig.update_layout(title="On-Time vs Late Delivery", barmode="stack",
                      yaxis=dict(range=[0,100], title="% Orders"))
    chart(fig)

st.markdown(box(
    "🔴 <strong>Night refund rate is 5.08× the day rate</strong> (7.26% vs 1.43%). "
    "Classified by refund record's own timestamp — not the original order timestamp. "
    "The elevated refund rate erodes the already-thin variable contribution of ₹48.71/order. "
    "Root-cause investigation is a priority before any night expansion.", "danger"),
    unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════════════════════════
# 7. EXPERIMENT ANALYSIS
# ═══════════════════════════════════════════════════════════════════════════════
sec("🧪", "Experiment Analysis", "s7")

_exp      = data["exp"]
_ctrl     = _exp[_exp["experiment_group"] == "control"].iloc[0]
_free     = _exp[_exp["experiment_group"] == "free_delivery"].iloc[0]
_lift     = data["lift"]
_cdiff    = data["conv_diff"]
_n_ctrl   = int(_ctrl["assigned_users"])
_n_free   = int(_free["assigned_users"])
_c_ctrl   = int(_ctrl["users_with_night_orders"])
_c_free   = int(_free["users_with_night_orders"])
_p_ctrl   = _c_ctrl / _n_ctrl
_p_free   = _c_free / _n_free
_p_pool   = (_c_ctrl + _c_free) / (_n_ctrl + _n_free)
_z_conv   = (_p_free - _p_ctrl) / _np.sqrt(_p_pool * (1 - _p_pool) * (1/_n_ctrl + 1/_n_free))
_p_conv   = 2 * _norm.sf(abs(_z_conv))

e1, e2, e3, e4 = st.columns(4)
e1.markdown(kpi("Control Users",       f"{_n_ctrl:,}"), unsafe_allow_html=True)
e2.markdown(kpi("Free Delivery Users", f"{_n_free:,}"), unsafe_allow_html=True)
e3.markdown(kpi("Frequency Lift", f"+{_lift:.2f}%", "pos",
                 delta="significant (p<0.001)", dcls="up", accent=C_POS), unsafe_allow_html=True)
e4.markdown(kpi("Conversion Diff", f"+{_cdiff:.2f} pp", "warn",
                 delta=f"p={_p_conv:.4f} — not significant", dcls="down", accent=C_WARN),
            unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)
col_e1, col_e2 = st.columns(2)
with col_e1:
    fig = go.Figure(go.Bar(
        x=["Control", "Free Delivery"],
        y=[_ctrl["avg_night_orders_per_user"], _free["avg_night_orders_per_user"]],
        marker_color=[C_DAY, C_NGHT],
        text=[f"{_ctrl['avg_night_orders_per_user']:.4f}", f"{_free['avg_night_orders_per_user']:.4f}"],
        textposition="outside",
        hovertemplate="%{x}: %{y:.4f} avg night orders/user<extra></extra>",
    ))
    fig.update_layout(title="Avg Night Orders per Assigned User", yaxis_title="Orders / User",
                      yaxis=dict(range=[0, _free["avg_night_orders_per_user"] * 1.3]))
    chart(fig)

with col_e2:
    fig = go.Figure(go.Bar(
        x=["Control", "Free Delivery"],
        y=[_ctrl["conversion_pct"], _free["conversion_pct"]],
        marker_color=[C_DAY, C_NGHT],
        text=[f"{_ctrl['conversion_pct']:.2f}%", f"{_free['conversion_pct']:.2f}%"],
        textposition="outside",
        hovertemplate="%{x}: %{y:.2f}% conversion<extra></extra>",
    ))
    fig.update_layout(title="Night Order Conversion Rate",
                      yaxis=dict(range=[0, 30], title="% Users Converted"))
    chart(fig)

_et = _exp.copy()
_et["experiment_group"] = _et["experiment_group"].str.replace("_", " ").str.title()
_et.columns = ["Group","Assigned Users","Night Orders","Users w/ Night Orders",
               "Avg Night Orders/User","Conversion %"]
st.dataframe(_et.style.format({
    "Assigned Users": "{:,}", "Night Orders": "{:,}", "Users w/ Night Orders": "{:,}",
    "Avg Night Orders/User": "{:.4f}", "Conversion %": "{:.2f}%",
}), width="stretch")

st.markdown(box(
    f"🧪 Free delivery increased avg night orders/user by <strong>{_lift:.2f}%</strong> "
    f"(Welch's t-test, p&lt;0.001 — significant). "
    f"Conversion improvement of +{_cdiff:.2f} pp is <strong>not significant</strong> "
    f"(z={_z_conv:.2f}, p={_p_conv:.4f}). "
    f"Free delivery waives the ₹15 fee — more orders at a loss is not a path to profitability.", "warn"),
    unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════════════════════════
# 8. BUSINESS RECOMMENDATIONS
# ═══════════════════════════════════════════════════════════════════════════════
sec("🎯", "Business Recommendations", "s8")

st.markdown(rec(1, "Halt expansion — fix unit economics first",
    "Night operations lose ₹93.01/order after fixed costs. All four cities are loss-making. "
    "Expanding before fixing the cost structure will scale losses, not revenue."), unsafe_allow_html=True)

st.markdown(rec(2, "Prioritise Hyderabad and Gurugram for review or suspension",
    "Hyderabad (−₹155.76/order) and Gurugram (−₹150.75/order) have the worst night economics. "
    "With only ~5,000 night orders each, fixed store costs dominate. "
    "Consider suspending until order density improves."), unsafe_allow_html=True)

st.markdown(rec(3, "Investigate the night refund rate urgently",
    "A 7.26% night refund rate — 5.08× the day rate — is abnormal. "
    "A 2 pp reduction would recover ~₹2.79 lakh in refunded GMV "
    "(0.02 × ₹1,39,40,150 night delivered GMV). "
    "Note: this is a reduction in refunded GMV, not automatically ₹2.79 lakh in profit."), unsafe_allow_html=True)

st.markdown(rec(4, "Introduce a night minimum order value",
    "Night AOV (₹475) is ₹101 lower than day AOV (₹576). "
    "A minimum of ₹600–₹700 would raise gross margin contribution and partially offset fixed costs."),
    unsafe_allow_html=True)

st.markdown(rec(5, "Do not scale free delivery without a profitability gate",
    f"Free delivery increases order frequency by {_lift:.2f}% but waives the ₹15 delivery fee. "
    "Conversion improvement (+0.35 pp) is not significant. "
    "Any rollout must be gated on subsidy-adjusted contribution margin, not order volume."),
    unsafe_allow_html=True)

st.markdown(rec(6, "Leverage the strong repeat rate — but measure LTV carefully",
    "85.7% of night customers placed 2+ night orders (avg 3.27). "
    "Repeat customers at a loss compound total losses. "
    "Model LTV net of night subsidies before using retention as justification for expansion."),
    unsafe_allow_html=True)

st.markdown(rec(7, "Optimise night store staffing costs",
    "Reducing active night stores per city from 4 to 2 saves ₹5.20 lakh per city. "
    "Bengaluru's loss narrows from −₹5.42 L to −₹0.22 L; Mumbai's from −₹6.09 L to −₹0.89 L. "
    "Both remain loss-making — further optimisation or higher order density is required."),
    unsafe_allow_html=True)

st.markdown("""
<div class="verdict">
  <div class="verdict-title">⚖️ Final Verdict</div>
  <div class="verdict-body">
    Night demand is real. Customer retention is strong. Delivery operations are better at night.<br>
    But the current model is not viable: <strong style="color:#ef4444">−₹93.01 per order</strong>,
    all four cities loss-making, refund rate 5× the day rate.<br><br>
    <strong style="color:#f1f5f9">Zippto should optimise before expanding.</strong>
    The path to night profitability runs through higher order density, lower fixed costs,
    reduced refunds, and a minimum order value — not through more free delivery.
  </div>
</div>
""", unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════════
# 9. BREAK-EVEN ANALYSIS
# ═══════════════════════════════════════════════════════════════════════════════
sec("⚖️", "Break-Even Analysis", "s9")

_s_n = summary[summary["time_period"] == "Night"].iloc[0]
_var_contrib   = _s_n["contribution_before_store"] / _s_n["delivered_orders"]  # ₹/order before fixed
_total_fixed   = data["fixed"]["fixed_night_store_cost"].sum()
_be_orders     = _total_fixed / _var_contrib if _var_contrib > 0 else float("inf")
_current_night = _s_n["delivered_orders"]
_gap_orders    = _be_orders - _current_night

b1, b2, b3, b4 = st.columns(4)
b1.markdown(kpi("Variable Contrib/Order", f"₹{_var_contrib:.2f}", "pos", accent=C_POS), unsafe_allow_html=True)
b2.markdown(kpi("Total Night Fixed Cost", f"₹{_total_fixed/1e5:.2f} L", "neg", accent=C_NEG), unsafe_allow_html=True)
b3.markdown(kpi("Break-Even Orders", f"{_be_orders:,.0f}", "warn", accent=C_WARN), unsafe_allow_html=True)
b4.markdown(kpi("Orders Gap to B/E", f"{_gap_orders:,.0f}", "neg",
                delta=f"{100*_gap_orders/_current_night:.0f}% more needed", dcls="down", accent=C_NEG),
            unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

# Break-even curve
_order_range = _np.linspace(1000, _be_orders * 1.5, 300)
_contrib_curve = _var_contrib * _order_range - _total_fixed
col_be1, col_be2 = st.columns(2)
with col_be1:
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=_order_range, y=_contrib_curve, mode="lines",
        line=dict(color=C_DAY, width=2),
        fill="tozeroy",
        fillcolor="rgba(59,130,246,0.07)",
        hovertemplate="Orders: %{x:,.0f} → ₹%{y:,.0f}<extra></extra>",
        name="Total Contribution",
    ))
    fig.add_vline(x=_current_night, line_color=C_NEG, line_dash="dash",
                  annotation_text=f"Current: {_current_night:,}", annotation_font_color=C_NEG)
    fig.add_vline(x=_be_orders, line_color=C_POS, line_dash="dash",
                  annotation_text=f"B/E: {_be_orders:,.0f}", annotation_font_color=C_POS)
    fig.add_hline(y=0, line_color="#475569", line_width=1)
    fig.update_layout(title="Break-Even Curve — Night Operations",
                      xaxis_title="Night Orders", yaxis_title="₹ Total Contribution")
    chart(fig)

with col_be2:
    # Sensitivity: fixed cost reduction scenarios
    _fc_scenarios = [1.0, 0.75, 0.5, 0.25]
    _be_vals = [(_total_fixed * f) / _var_contrib for f in _fc_scenarios]
    fig = go.Figure(go.Bar(
        x=[f"{int(f*100)}% Fixed Cost" for f in _fc_scenarios],
        y=_be_vals,
        marker_color=[C_NEG, C_WARN, C_WARN, C_POS],
        text=[f"{v:,.0f}" for v in _be_vals], textposition="outside",
        hovertemplate="%{x}: %{y:,.0f} orders to break even<extra></extra>",
    ))
    fig.add_hline(y=_current_night, line_color=C_NEG, line_dash="dash",
                  annotation_text=f"Current: {_current_night:,}", annotation_font_color=C_NEG)
    fig.update_layout(title="Break-Even Orders at Different Fixed Cost Levels",
                      yaxis_title="Orders Required")
    chart(fig)

st.markdown(box(
    f"⚖️ At ₹{_var_contrib:.2f} variable contribution/order, Zippto needs <strong>{_be_orders:,.0f} night orders</strong> "
    f"to cover ₹{_total_fixed/1e5:.2f} L in fixed store costs — "
    f"<strong>{_gap_orders:,.0f} more than the current {_current_night:,}</strong>. "
    f"Halving fixed costs (e.g. 2 stores/city instead of 4) cuts the break-even to ~{_be_vals[2]:,.0f} orders.", "warn"),
    unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════════════════════════
# 10. REFUND ROOT-CAUSE
# ═══════════════════════════════════════════════════════════════════════════════
sec("🔎", "Refund Root-Cause", "s10")

_ref = data["refunds"].copy()
_del = data["delivered"].copy()

col_rc1, col_rc2 = st.columns(2)
with col_rc1:
    # Refund rate by city × period
    _del_cp = _del.groupby(["city", "time_period"]).size().reset_index(name="delivered")
    _ref_cp = _ref.groupby(["city", "time_period"]).size().reset_index(name="refunds") \
        if "time_period" in _ref.columns else \
        _ref.groupby("city").size().reset_index(name="refunds").assign(time_period="Night")
    _rc = _del_cp.merge(_ref_cp, on=["city", "time_period"], how="left").fillna(0)
    _rc["refund_rate"] = 100 * _rc["refunds"] / _rc["delivered"]
    fig = px.bar(_rc, x="city", y="refund_rate", color="time_period", barmode="group",
                 color_discrete_map={"Day": C_DAY, "Night": C_NGHT},
                 labels={"refund_rate": "Refund Rate (%)", "city": "City"},
                 title="Refund Rate by City & Period",
                 text=_rc["refund_rate"].map(lambda v: f"{v:.2f}%"))
    fig.update_traces(textposition="outside")
    chart(fig)

with col_rc2:
    # Refund GMV by city
    _ref_gmv_city = _ref.groupby("city")["gmv"].sum().abs().reset_index()
    fig = go.Figure(go.Bar(
        x=_ref_gmv_city["city"], y=_ref_gmv_city["gmv"],
        marker_color=[CITY_C.get(c, C_NEG) for c in _ref_gmv_city["city"]],
        text=[f"₹{v/1e5:.2f}L" for v in _ref_gmv_city["gmv"]], textposition="outside",
        hovertemplate="%{x}: ₹%{y:,.0f}<extra></extra>",
    ))
    fig.update_layout(title="Refunded GMV by City", yaxis_title="₹ Refunded GMV")
    chart(fig)

# Refund timing distribution (hour of refund)
if "created_at" in _ref.columns or "order_time" in _ref.columns:
    _time_col = "created_at" if "created_at" in _ref.columns else "order_time"
    try:
        _ref["_hour"] = pd.to_datetime(_ref[_time_col]).dt.hour
        _rh = _ref.groupby("_hour").size().reset_index(name="refunds")
        col_rc3, col_rc4 = st.columns(2)
        with col_rc3:
            fig = go.Figure(go.Bar(
                x=_rh["_hour"], y=_rh["refunds"],
                marker_color=[C_NGHT if h <= 3 else C_NEG for h in _rh["_hour"]],
                hovertemplate="Hour %{x}:00 — %{y:,} refunds<extra></extra>",
            ))
            fig.update_layout(title="Refund Count by Hour",
                              xaxis=dict(tickmode="linear", dtick=2, title="Hour (IST)"),
                              yaxis_title="Refunds")
            chart(fig)
    except Exception:
        pass

st.markdown(box(
    "🔎 <strong>Priority investigation areas:</strong> "
    "Night refund rate (7.26%) is 5.08× the day rate. "
    "Focus on: (1) late-night item availability / substitution errors, "
    "(2) rider handoff issues after midnight, "
    "(3) whether refunds cluster in specific stores or cities. "
    "A 2 pp reduction recovers ~₹2.79 L in refunded GMV.", "warn"),
    unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════════════════════════
# 11. WHAT-IF SIMULATOR
# ═══════════════════════════════════════════════════════════════════════════════
sec("🔧", "What-If Simulator", "s11")

st.markdown('<p style="color:#94a3b8;font-size:.85rem">Adjust levers to model the impact on night contribution.</p>',
            unsafe_allow_html=True)

_base_orders   = int(_s_n["delivered_orders"])
_base_aov      = _s_n["net_revenue"] / _base_orders
_base_rc_per   = _s_n["rider_cost"]  / _base_orders
_base_pkg      = 7.0
_base_fixed    = _total_fixed

wa, wb = st.columns(2)
with wa:
    sim_orders    = st.slider("Night Orders",        5_000, 80_000, _base_orders, 500)
    sim_aov       = st.slider("Avg Net Revenue/Order (₹)", 100, 800, int(_base_aov), 5)
    sim_rider     = st.slider("Rider Cost/Order (₹)",      50, 300, int(_base_rc_per), 5)
with wb:
    sim_pkg       = st.slider("Packaging Cost/Order (₹)",  3, 20, int(_base_pkg), 1)
    sim_stores    = st.slider("Active Night Stores (per city)", 1, 6, 4, 1)
    _store_cost_per = _base_fixed / (4 * 4)   # 4 cities × 4 stores
    sim_fixed     = sim_stores * 4 * _store_cost_per

sim_var_contrib  = sim_aov - sim_rider - sim_pkg
sim_total_contrib = sim_var_contrib * sim_orders - sim_fixed
sim_contrib_per  = sim_total_contrib / sim_orders if sim_orders else 0

s1c, s2c, s3c, s4c = st.columns(4)
s1c.markdown(kpi("Sim Var Contrib/Order", f"₹{sim_var_contrib:.2f}",
                  "pos" if sim_var_contrib > 0 else "neg",
                  accent=C_POS if sim_var_contrib > 0 else C_NEG), unsafe_allow_html=True)
s2c.markdown(kpi("Sim Fixed Cost", f"₹{sim_fixed/1e5:.2f} L", "warn", accent=C_WARN), unsafe_allow_html=True)
s3c.markdown(kpi("Sim Total Contribution", f"₹{sim_total_contrib/1e5:.2f} L",
                  "pos" if sim_total_contrib > 0 else "neg",
                  accent=C_POS if sim_total_contrib > 0 else C_NEG), unsafe_allow_html=True)
s4c.markdown(kpi("Sim Contrib/Order", f"₹{sim_contrib_per:.2f}",
                  "pos" if sim_contrib_per > 0 else "neg",
                  accent=C_POS if sim_contrib_per > 0 else C_NEG), unsafe_allow_html=True)

# Waterfall comparison: base vs simulated
fig = go.Figure(go.Bar(
    x=["Base Contrib/Order", "Simulated Contrib/Order"],
    y=[_s_n["contribution_per_order"], sim_contrib_per],
    marker_color=[C_NEG if _s_n["contribution_per_order"] < 0 else C_POS,
                  C_NEG if sim_contrib_per < 0 else C_POS],
    text=[f"₹{_s_n['contribution_per_order']:.2f}", f"₹{sim_contrib_per:.2f}"],
    textposition="outside",
    hovertemplate="%{x}: ₹%{y:.2f}<extra></extra>",
))
fig.add_hline(y=0, line_color="#475569", line_width=1)
fig.update_layout(title="Base vs Simulated Contribution per Order", yaxis_title="₹ per Order")
chart(fig)

if sim_total_contrib > 0:
    st.markdown(box(f"✅ Under these assumptions, night operations turn <strong>profitable at ₹{sim_contrib_per:.2f}/order</strong> "
                    f"(total: ₹{sim_total_contrib/1e5:.2f} L).", "green"), unsafe_allow_html=True)
else:
    st.markdown(box(f"⚠️ Still loss-making at ₹{sim_contrib_per:.2f}/order. "
                    f"Try increasing orders, AOV, or reducing stores/rider costs.", "warn"), unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════════════════════════
# 12. METHODOLOGY
# ═══════════════════════════════════════════════════════════════════════════════
sec("📋", "Methodology", "s12")

col_m1, col_m2 = st.columns(2)
with col_m1:
    st.markdown("""
**Data Sources**
- `orders.csv` — all orders (delivered + cancelled + refunded)
- `riders.csv` — rider-level cost data
- `stores.csv` — store metadata (city, fixed cost)
- `customers.csv` — customer profiles
- `cost_rider_by_hour.csv` — hourly rider cost rates
- `experiment_assignment.csv` — A/B group assignments
- `cost_sheet.json` — packaging & fixed cost parameters

**Key Definitions**
- **Night** = orders placed 00:00–03:59 IST
- **Day** = all other hours
- **Delivered orders** = status == "delivered"
- **Refund rate** = refund records / delivered orders (by refund timestamp)
- **On-time** = delivery within promised window
- **Repeat customer** = ≥2 night orders in the period
""", unsafe_allow_html=True)

with col_m2:
    st.markdown("""
**Contribution Margin Formula**

```
Net Revenue       = GMV − delivery_fee_waived − discount
Rider Cost        = hourly_rate × hours_on_shift (per order)
Packaging Cost    = ₹7 flat per order
Variable Contrib  = Net Revenue − Rider Cost − Packaging
Fixed Store Cost  = stores_open_at_night × nightly_fixed_rate × nights
Total Contrib     = Variable Contrib − Fixed Store Cost
```

**Statistical Tests**
- Frequency lift: Welch's two-sample t-test (unequal variance)
- Conversion diff: two-proportion z-test (two-tailed)
- Significance threshold: α = 0.05

**Validation**
- All metrics cross-checked against `sql/business_questions.sql`
- Notebook `01_data_exploration.ipynb` contains raw aggregations
- `validate.py` runs automated assertion checks on key figures
""", unsafe_allow_html=True)

st.markdown(box(
    "📋 All figures are reproducible. Run <code>python validate.py</code> from the project root "
    "to assert key metrics. SQL queries in <code>sql/business_questions.sql</code> produce identical results.", "info"),
    unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════════════════════════
# 13. EXPORT
# ═══════════════════════════════════════════════════════════════════════════════
sec("⬇️", "Export", "s13")

import io as _io

_export_df = summary[[
    "time_period", "delivered_orders", "net_revenue", "rider_cost",
    "packaging_cost", "contribution_before_store", "night_store_cost",
    "total_contribution", "contribution_per_order",
]].copy()
_export_df.columns = [
    "Period", "Orders", "Net Revenue", "Rider Cost", "Packaging",
    "Contrib Before Store", "Store Fixed", "Total Contribution", "Contrib/Order",
]

_city_export = data["city_night"][[
    "city", "night_orders", "net_revenue", "rider_cost",
    "fixed_night_store_cost", "total_contribution", "contribution_per_order",
]].copy()
_city_export.columns = [
    "City", "Night Orders", "Net Revenue", "Rider Cost",
    "Store Fixed", "Total Contribution", "Contrib/Order",
]

ec1, ec2 = st.columns(2)
with ec1:
    st.markdown("**P&L Summary**")
    _csv1 = _export_df.to_csv(index=False).encode("utf-8")
    st.download_button("⬇️ Download P&L CSV", _csv1, "zippto_night_owl_pl.csv", "text/csv")

with ec2:
    st.markdown("**City-wise Night Profitability**")
    _csv2 = _city_export.to_csv(index=False).encode("utf-8")
    st.download_button("⬇️ Download City CSV", _csv2, "zippto_night_owl_city.csv", "text/csv")

st.markdown("<br>", unsafe_allow_html=True)
_full_export = data["delivered"].copy()
_full_csv = _full_export.to_csv(index=False).encode("utf-8")
st.download_button("⬇️ Download Full Delivered Orders CSV", _full_csv,
                   "zippto_delivered_orders.csv", "text/csv", use_container_width=True)
