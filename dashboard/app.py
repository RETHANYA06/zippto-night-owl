import streamlit as st
import pandas as pd
import duckdb
from pathlib import Path

# ---------------- PAGE CONFIG ----------------
st.set_page_config(
    page_title="Zippto | Night Owl Analytics",
    page_icon="🌙",
    layout="wide"
)

st.title("🌙 Zippto Night Owl Analytics")
st.caption("Understanding late-night order performance and profitability")

# ---------------- DATA LOADING ----------------
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data" / "raw"

@st.cache_data
def load_data():
    con = duckdb.connect()

    orders = con.execute(f"""
        SELECT *
        FROM read_csv_auto('{(DATA_DIR / "orders.csv").as_posix()}',
        all_varchar=true)
    """).df()

    return orders

try:
    orders = load_data()
    st.success("Dataset loaded successfully!")
except Exception as e:
    st.error(f"Could not load dataset: {e}")
    st.stop()

# ---------------- BASIC CLEANING ----------------
orders["created_at"] = pd.to_datetime(
    orders["created_at"].str.replace("Z", "+00:00"),
    errors="coerce",
    utc=True
)

orders["created_at_ist"] = orders["created_at"].dt.tz_convert(
    "Asia/Kolkata"
)

orders["hour"] = orders["created_at_ist"].dt.hour

orders["gmv"] = pd.to_numeric(orders["gmv"], errors="coerce")
orders["discount"] = pd.to_numeric(orders["discount"], errors="coerce")
orders["delivery_fee"] = pd.to_numeric(
    orders["delivery_fee"], errors="coerce"
)

orders["is_test"] = orders["is_test"].astype(str).str.lower().eq("true")

orders = orders.drop_duplicates(
    subset="order_id",
    keep="first"
)
# Normalize city names
city_mapping = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad"
}

orders["city"] = (
    orders["city"].str.strip().str.lower().map(city_mapping)
)

orders = orders[
    (orders["is_test"] == False)
    & (orders["status"] == "DELIVERED")
].copy()

orders["time_period"] = orders["hour"].apply(
    lambda x: "Night" if 0 <= x <= 3 else "Day"
)

# ---------------- KPI METRICS ----------------
total_orders = len(orders)
total_gmv = orders["gmv"].sum()
night_orders = len(orders[orders["time_period"] == "Night"])
night_share = night_orders / total_orders * 100 if total_orders else 0

# ---------------- KPI CARDS ----------------
st.divider()
st.subheader("📊 Business Overview")

c1, c2, c3, c4 = st.columns(4)

c1.metric("Delivered Orders", f"{total_orders:,}")
c2.metric("Delivered GMV", f"₹{total_gmv / 1e7:.2f} Cr")
c3.metric("Night Orders", f"{night_orders:,}")
c4.metric("Night Order Share", f"{night_share:.2f}%")

# ---------------- DAY VS NIGHT ----------------
st.divider()
st.subheader("☀️ Day vs 🌙 Night Performance")

comparison = orders.groupby("time_period").agg(
    orders=("order_id", "count"),
    average_order_value=("gmv", "mean"),
    total_gmv=("gmv", "sum")
).reset_index()

st.dataframe(
    comparison.style.format({
        "average_order_value": "₹{:,.2f}",
        "total_gmv": "₹{:,.2f}",
        "orders": "{:,.0f}"
    }),
    use_container_width=True
)

col1, col2 = st.columns(2)

with col1:
    st.markdown("**Order Volume**")
    st.bar_chart(
        comparison.set_index("time_period")["orders"]
    )

with col2:
    st.markdown("**Average Order Value**")
    st.bar_chart(
        comparison.set_index("time_period")["average_order_value"]
    )

# ---------------- HOURLY TRENDS ----------------
st.divider()
st.subheader("🕒 Hourly Order Trends")

hourly = orders.groupby("hour").size().reset_index(name="orders")
hourly = hourly.set_index("hour")

st.line_chart(hourly)

# ---------------- CITY ANALYSIS ----------------
st.divider()
st.subheader("🏙️ City-wise Order Performance")

city_data = orders.groupby("city").agg(
    orders=("order_id", "count"),
    gmv=("gmv", "sum")
).reset_index()

st.dataframe(
    city_data.sort_values("gmv", ascending=False).style.format({
        "orders": "{:,.0f}",
        "gmv": "₹{:,.2f}"
    }),
    use_container_width=True
)

st.bar_chart(
    city_data.set_index("city")["gmv"]
)

# ---------------- NIGHT CITY ANALYSIS ----------------
st.divider()
st.subheader("🌙 Night Orders by City")

night_data = orders[
    orders["time_period"] == "Night"
].groupby("city").agg(
    night_orders=("order_id", "count"),
    night_gmv=("gmv", "sum")
).reset_index()

st.dataframe(
    night_data.sort_values("night_orders", ascending=False),
    use_container_width=True
)

# ---------------- REFUND ANALYSIS ----------------
st.divider()
st.subheader("↩️ Refund Analysis")

st.info(
    "This initial dashboard focuses on delivered-order performance. "
    "Refund analysis and contribution-margin calculations will be "
    "added using the validated SQL results."
)

# ---------------- CONTRIBUTION MARGIN ----------------
st.divider()
st.subheader("💰 Contribution Margin: Day vs Night")

margin_data = pd.DataFrame({
    "Time Period": ["Day", "Night"],
    "Contribution per Order": [97.33, -93.01],
    "Total Contribution": [27994417, -2729113]
})

col1, col2 = st.columns(2)

with col1:
    st.metric(
        "Day Contribution / Order",
        "₹97.33",
        help="Positive contribution after variable costs"
    )

with col2:
    st.metric(
        "Night Contribution / Order",
        "−₹93.01",
        help="Negative contribution after allocated night store costs"
    )

st.bar_chart(
    margin_data.set_index("Time Period")["Contribution per Order"]
)

st.dataframe(
    margin_data.style.format({
        "Contribution per Order": "₹{:,.2f}",
        "Total Contribution": "₹{:,.0f}"
    }),
    use_container_width=True
)

# ---------------- CITY-WISE NIGHT PROFITABILITY ----------------
st.divider()
st.subheader("🏙️ City-wise Night Profitability")

city_margin = pd.DataFrame({
    "City": ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"],
    "Night Orders": [10070, 8973, 5239, 5061],
    "Total Contribution": [
        -542215.72,
        -608821.58,
        -789779.95,
        -788296.17
    ],
    "Contribution per Order": [
        -53.84,
        -67.85,
        -150.75,
        -155.76
    ]
})

st.bar_chart(
    city_margin.set_index("City")["Contribution per Order"]
)

st.dataframe(
    city_margin.style.format({
        "Night Orders": "{:,}",
        "Total Contribution": "₹{:,.2f}",
        "Contribution per Order": "₹{:,.2f}"
    }),
    use_container_width=True
)

st.warning(
    "All four cities have negative night contribution after fixed store costs. "
    "Hyderabad has the weakest per-order performance, while Gurugram has "
    "the lowest total contribution."
)

# ---------------- REFUND ANALYSIS ----------------
st.divider()
st.subheader("↩️ Day vs Night Refund Analysis")

refund_data = pd.DataFrame({
    "Time Period": ["Day", "Night"],
    "Refund Orders": [7059, 2946],
    "Refund GMV": [2362642.89, 1011910.56],
    "Refund Rate (%)": [1.43, 7.26]
})

col1, col2 = st.columns(2)

with col1:
    st.metric("Day Refund Rate", "1.43%")

with col2:
    st.metric(
        "Night Refund Rate",
        "7.26%",
        delta="+5.83 percentage points",
        delta_color="inverse"
    )

st.bar_chart(
    refund_data.set_index("Time Period")["Refund Rate (%)"]
)

st.dataframe(
    refund_data.style.format({
        "Refund Orders": "{:,}",
        "Refund GMV": "₹{:,.2f}",
        "Refund Rate (%)": "{:.2f}%"
    }),
    use_container_width=True
)

st.caption(
    "Refund rate is calculated using refund records grouped by their own "
    "creation time, divided by delivered GMV in the same period. "
    "It may not represent refunds against orders placed in that period."
)

# ---------------- FREE DELIVERY EXPERIMENT ----------------
st.divider()
st.subheader("🧪 Free Delivery Experiment")

experiment = pd.DataFrame({
    "Group": ["Control", "Free Delivery"],
    "Assigned Users": [20902, 21098],
    "Night Orders": [13589, 15754],
    "Users with Night Orders": [4426, 4542],
    "Avg Night Orders / User": [0.6501, 0.7467],
    "Conversion (%)": [21.18, 21.53]
})

col1, col2, col3 = st.columns(3)

with col1:
    st.metric("Night Order Frequency Lift", "+14.85%")

with col2:
    st.metric("Control Conversion", "21.18%")

with col3:
    st.metric("Free Delivery Conversion", "21.53%", "+0.35 pp")

st.bar_chart(
    experiment.set_index("Group")["Avg Night Orders / User"]
)

st.dataframe(
    experiment.style.format({
        "Assigned Users": "{:,}",
        "Night Orders": "{:,}",
        "Users with Night Orders": "{:,}",
        "Avg Night Orders / User": "{:.4f}",
        "Conversion (%)": "{:.2f}%"
    }),
    use_container_width=True
)

st.success(
    "Free delivery increased average night orders per assigned user by "
    "14.85%. The increase in conversion was not statistically significant "
    "(p = 0.3773)."
)

st.caption(
    "Night-order frequency difference was statistically significant "
    "(Welch's t-test, p < 0.001). Profitability after delivery subsidies "
    "has not yet been established."
)

# ---------------- EXECUTIVE RECOMMENDATION ----------------
st.divider()
st.subheader("🎯 Executive Summary & Recommendations")

st.markdown("""
### Key Findings

1. **Night operations are unprofitable:** Night contribution is
   -₹93.01 per order, compared with +₹97.33 during the day.

2. **Night customers show strong engagement:** 85.72% of night customers
   placed repeat night orders.

3. **Delivery performance is better at night:** 80.31% on-time delivery
   compared with 66.55% during the day.

4. **Refunds are a major concern:** Night refund rate is 7.26%,
   compared with 1.43% during the day.

5. **Free delivery increases order frequency:** Average night orders
   per assigned user increased by 14.85%, but conversion improvement
   was not statistically significant.

### Business Recommendations

- Avoid expanding night operations uniformly across all cities.
- Investigate Hyderabad and Gurugram, which have the weakest
  night contribution per order.
- Identify the causes of elevated night refunds.
- Test targeted minimum-order values and delivery-fee changes.
- Continue controlled free-delivery experiments while measuring
  subsidy-adjusted contribution margin.

### Final Decision

**Optimize before expanding.**

Night demand and customer retention are promising, but the current
night operating model is not financially sustainable after fixed
store costs.
""")

# ---------------- FOOTER ----------------
st.divider()
st.caption(
    "Zippto Night Owl Analytics | Data period: "
    "03 Aug 2026 – 23 Nov 2026"
)