"""
Business metric calculations for Zippto Night Owl.

All formulas match the validated SQL in business_questions.sql.
"""

import pandas as pd
from src.cleaning import LAUNCH_DATE, IST


# ---------------------------------------------------------------------------
# Contribution margin
# ---------------------------------------------------------------------------

def add_contribution(
    delivered: pd.DataFrame,
    rider_costs: pd.DataFrame,
    gross_margin: float = 0.22,
    packaging: float = 7.0,
) -> pd.DataFrame:
    """
    Attach per-order contribution columns to delivered orders.

    net_revenue = 22% × (gmv − discount) + delivery_fee
    contribution_before_store = net_revenue − rider_cost − packaging
    """
    df = delivered.merge(
        rider_costs.rename(columns={"hour": "hour", "rider_cost_per_order": "rider_cost"}),
        left_on="hour",
        right_on="hour",
        how="left",
    )
    df["net_revenue"] = gross_margin * (df["gmv"] - df["discount"]) + df["delivery_fee"]
    df["packaging_cost"] = packaging
    df["contribution_before_store"] = (
        df["net_revenue"] - df["rider_cost"] - df["packaging_cost"]
    )
    return df


def night_store_fixed_cost(
    orders_raw: pd.DataFrame,
    stores: pd.DataFrame,
    cost_per_store_night: float = 2300.0,
) -> pd.DataFrame:
    """
    Fixed cost = night-enabled stores per city × calendar nights × ₹2,300.

    Calendar nights = distinct dates across the entire cleaned dataset
    (not just since launch), matching the SQL definition.
    """
    calendar_nights = orders_raw["created_at_ist"].dt.date.nunique()

    city_stores = (
        stores[stores["night_enabled"]]
        .groupby("city")
        .size()
        .reset_index(name="night_enabled_stores")
    )
    city_stores["calendar_nights"] = calendar_nights
    city_stores["fixed_night_store_cost"] = (
        city_stores["night_enabled_stores"] * calendar_nights * cost_per_store_night
    )
    return city_stores


def contribution_summary(
    contrib_df: pd.DataFrame,
    fixed_costs: pd.DataFrame,
) -> pd.DataFrame:
    """Day vs Night contribution margin summary."""
    total_fixed = fixed_costs["fixed_night_store_cost"].sum()

    grp = (
        contrib_df.groupby("time_period")
        .agg(
            delivered_orders=("order_id", "count"),
            net_revenue=("net_revenue", "sum"),
            rider_cost=("rider_cost", "sum"),
            packaging_cost=("packaging_cost", "sum"),
            contribution_before_store=("contribution_before_store", "sum"),
        )
        .reset_index()
    )
    grp["night_store_cost"] = grp["time_period"].map(
        lambda p: total_fixed if p == "Night" else 0.0
    )
    grp["total_contribution"] = (
        grp["contribution_before_store"] - grp["night_store_cost"]
    )
    grp["contribution_per_order"] = (
        grp["total_contribution"] / grp["delivered_orders"]
    )
    return grp


def city_night_contribution(
    contrib_df: pd.DataFrame,
    fixed_costs: pd.DataFrame,
) -> pd.DataFrame:
    """Per-city night contribution margin."""
    night = contrib_df[contrib_df["time_period"] == "Night"]
    grp = (
        night.groupby("city")
        .agg(
            night_orders=("order_id", "count"),
            net_revenue=("net_revenue", "sum"),
            rider_cost=("rider_cost", "sum"),
            packaging_cost=("packaging_cost", "sum"),
            contribution_before_store=("contribution_before_store", "sum"),
        )
        .reset_index()
    )
    grp = grp.merge(
        fixed_costs[["city", "fixed_night_store_cost"]], on="city", how="left"
    )
    grp["total_contribution"] = (
        grp["contribution_before_store"] - grp["fixed_night_store_cost"]
    )
    grp["contribution_per_order"] = (
        grp["total_contribution"] / grp["night_orders"]
    )
    return grp.sort_values("contribution_per_order")


# ---------------------------------------------------------------------------
# Refund rate
# ---------------------------------------------------------------------------

def refund_rate(
    delivered: pd.DataFrame,
    refunds: pd.DataFrame,
) -> pd.DataFrame:
    """
    Refund rate = refunded GMV / delivered GMV, grouped by time_period.
    Both delivered and refund records are classified by their own timestamp.
    """
    del_gmv = (
        delivered.groupby("time_period")["gmv"]
        .sum()
        .reset_index(name="delivered_gmv")
    )
    ref_summary = (
        refunds.groupby("time_period")
        .agg(refund_orders=("order_id", "count"), refund_gmv=("gmv", "sum"))
        .reset_index()
    )
    # Refund GMV rows are negative in the dataset; take absolute value
    ref_summary["refund_gmv"] = ref_summary["refund_gmv"].abs()

    merged = del_gmv.merge(ref_summary, on="time_period", how="left")
    merged["refund_rate_pct"] = (
        100.0 * merged["refund_gmv"] / merged["delivered_gmv"]
    )
    return merged


# ---------------------------------------------------------------------------
# Experiment analysis
# ---------------------------------------------------------------------------

def experiment_summary(
    delivered: pd.DataFrame,
    experiment: pd.DataFrame,
) -> pd.DataFrame:
    """
    Night order frequency and conversion by experiment group, since launch.
    """
    since = delivered[delivered["created_at_ist"] >= LAUNCH_DATE].copy()
    night = since[since["time_period"] == "Night"]

    assigned = (
        experiment.groupby("experiment_group")
        .size()
        .reset_index(name="assigned_users")
    )

    orders_per_group = (
        night.merge(experiment, on="customer_id", how="left")
        .groupby("experiment_group")
        .agg(
            night_orders=("order_id", "count"),
            users_with_night_orders=("customer_id", "nunique"),
        )
        .reset_index()
    )

    result = assigned.merge(orders_per_group, on="experiment_group", how="left")
    result["avg_night_orders_per_user"] = (
        result["night_orders"] / result["assigned_users"]
    )
    result["conversion_pct"] = (
        100.0 * result["users_with_night_orders"] / result["assigned_users"]
    )
    return result


def frequency_lift(exp_df: pd.DataFrame) -> float:
    """% lift in avg night orders per user: free_delivery vs control."""
    ctrl = exp_df.loc[exp_df["experiment_group"] == "control", "avg_night_orders_per_user"].iloc[0]
    free = exp_df.loc[exp_df["experiment_group"] == "free_delivery", "avg_night_orders_per_user"].iloc[0]
    return round((free - ctrl) / ctrl * 100, 2)


def conversion_diff(exp_df: pd.DataFrame) -> float:
    """Conversion rate difference in percentage points."""
    ctrl = exp_df.loc[exp_df["experiment_group"] == "control", "conversion_pct"].iloc[0]
    free = exp_df.loc[exp_df["experiment_group"] == "free_delivery", "conversion_pct"].iloc[0]
    return round(free - ctrl, 2)


# ---------------------------------------------------------------------------
# Hourly / demand trends
# ---------------------------------------------------------------------------

def hourly_orders(delivered: pd.DataFrame) -> pd.DataFrame:
    return (
        delivered.groupby("hour")
        .size()
        .reset_index(name="orders")
    )


def weekly_orders(delivered: pd.DataFrame) -> pd.DataFrame:
    df = delivered.copy()
    df["week"] = df["created_at_ist"].dt.to_period("W").dt.start_time
    return df.groupby("week").size().reset_index(name="orders")


# ---------------------------------------------------------------------------
# On-time delivery
# ---------------------------------------------------------------------------

def ontime_rate(delivered: pd.DataFrame) -> pd.DataFrame:
    df = delivered.dropna(subset=["promised_minutes", "delivered_minutes"]).copy()
    df["on_time"] = df["delivered_minutes"] <= df["promised_minutes"]
    return (
        df.groupby("time_period")
        .agg(
            eligible_orders=("order_id", "count"),
            on_time_orders=("on_time", "sum"),
        )
        .assign(on_time_pct=lambda x: 100.0 * x["on_time_orders"] / x["eligible_orders"])
        .reset_index()
    )


# ---------------------------------------------------------------------------
# Repeat customers
# ---------------------------------------------------------------------------

def night_repeat_customers(delivered: pd.DataFrame) -> dict:
    night = delivered[delivered["time_period"] == "Night"]
    counts = night.groupby("customer_id").size()
    total = len(counts)
    repeat = (counts >= 2).sum()
    return {
        "night_customers": total,
        "repeat_customers": int(repeat),
        "one_time_customers": int(total - repeat),
        "repeat_pct": round(100.0 * repeat / total, 2) if total else 0,
        "avg_night_orders": round(counts.mean(), 2),
    }
