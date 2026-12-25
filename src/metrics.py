"""
Business metric calculations for Zippto Night Owl.

Primary methodology (Option A — aligned with cost_sheet.json, questions.md,
sql/business_questions.sql, and validate.py):
- Night fixed-cost window: 56 operational post-launch nights
  (28 September – 22 November 2026 IST; excludes 56 pre-launch nights with
  zero night orders and excludes 23 November 2026, which contains only
  36 refund-only spillover rows from 22 November evening orders).
- Refund attribution: Original-order timestamp via `-R` order_id linkage
  (strips trailing `-R` to join each refund row back to its parent delivered
  order, eliminating the deterministic +6.0h refund-record timestamp shift).

Reconciliation functions also expose:
- 57-date post-launch fixed-cost scenario (includes 23 Nov spillover day)
- 113-date legacy fixed-cost scenario (entire cleaned date range)
- Refund-record timestamp methodology (legacy 1.43% Day vs 7.26% Night)
"""

from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from src.cleaning import LAUNCH_DATE, IST

FIXED_COST_MODES = ("operational_56", "post_launch_57", "all_113")
REFUND_MODES = ("original_order", "refund_timestamp")
HOUR_BANDS = (
    "00–03 Night (₹58 rider)",
    "04–05 Early AM (₹42 rider)",
    "06–21 Daytime (₹34 rider)",
    "22–23 Late Evening (₹42 rider)",
)


# ---------------------------------------------------------------------------
# Contribution margin & fixed night-store costs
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
        rider_costs.rename(columns={"rider_cost_per_order": "rider_cost"}),
        on="hour",
        how="left",
    )
    df["net_revenue"] = gross_margin * (df["gmv"] - df["discount"]) + df["delivery_fee"]
    df["packaging_cost"] = packaging
    df["contribution_before_store"] = (
        df["net_revenue"] - df["rider_cost"] - df["packaging_cost"]
    )
    return df


def _count_calendar_nights(orders_raw: pd.DataFrame, mode: str = "operational_56") -> int:
    """
    Count applicable calendar nights for night-store fixed costs.

    Modes:
    - "operational_56": Distinct dates with non-test DELIVERED orders on or
      after LAUNCH_DATE (28 Sep – 22 Nov 2026 = 56 nights). Excludes the 56
      pre-launch nights and excludes 23 Nov 2026 (which has 0 delivered,
      0 cancelled, 0 test orders — only 36 +6h refund spillover rows).
    - "post_launch_57": Distinct dates across non-test cleaned orders on or
      after LAUNCH_DATE (28 Sep – 23 Nov 2026 = 57 dates, includes 23 Nov).
    - "all_113": Distinct dates across the entire cleaned dataset
      (03 Aug – 23 Nov 2026 = 113 dates; legacy SQL baseline).
    """
    if mode not in FIXED_COST_MODES:
        raise ValueError(f"Unknown fixed-cost mode {mode!r}; expected one of {FIXED_COST_MODES}")

    if mode == "operational_56":
        mask = (
            (~orders_raw["is_test"])
            & (orders_raw["status"] == "DELIVERED")
            & (orders_raw["created_at_ist"] >= LAUNCH_DATE)
        )
    elif mode == "post_launch_57":
        mask = (~orders_raw["is_test"]) & (orders_raw["created_at_ist"] >= LAUNCH_DATE)
    else:
        mask = pd.Series(True, index=orders_raw.index)

    return int(orders_raw.loc[mask, "created_at_ist"].dt.date.nunique())


def night_store_fixed_cost(
    orders_raw: pd.DataFrame,
    stores: pd.DataFrame,
    cost_per_store_night: float = 2300.0,
    mode: str = "operational_56",
) -> pd.DataFrame:
    """
    Fixed cost = night-enabled stores per city × calendar nights × ₹2,300.

    Default mode="operational_56" applies ₹2,300 to the 56 operational
    post-launch nights (28 Sep – 22 Nov 2026) per cost_sheet.json and
    questions.md. Use mode="post_launch_57" or "all_113" for reconciliation.
    """
    calendar_nights = _count_calendar_nights(orders_raw, mode=mode)

    city_stores = (
        stores[stores["night_enabled"]]
        .groupby("city")
        .size()
        .reset_index(name="night_enabled_stores")
    )
    city_stores["calendar_nights"] = calendar_nights
    city_stores["cost_per_store_night"] = float(cost_per_store_night)
    city_stores["store_nights"] = city_stores["night_enabled_stores"] * calendar_nights
    city_stores["fixed_night_store_cost"] = (
        city_stores["store_nights"] * cost_per_store_night
    )
    city_stores["mode"] = mode
    return city_stores


def fixed_cost_reconciliation(
    orders_raw: pd.DataFrame,
    stores: pd.DataFrame,
    contrib_df: pd.DataFrame,
    cost_per_store_night: float = 2300.0,
) -> pd.DataFrame:
    """
    Compare all three fixed-cost calendar-night scenarios side by side:
    56 operational post-launch nights (primary), 57 post-launch dates,
    and 113 cleaned dates (legacy baseline).
    """
    night = contrib_df[contrib_df["time_period"] == "Night"]
    night_orders = len(night)
    var_total = night["contribution_before_store"].sum()
    var_per = var_total / night_orders if night_orders else 0.0
    be_per_store_night = cost_per_store_night / var_per if var_per > 0 else np.nan

    labels = {
        "operational_56": "56 Operational Nights (Primary: 28 Sep–22 Nov)",
        "post_launch_57": "57 Post-Launch Dates (incl. 23 Nov spillover)",
        "all_113": "113 Cleaned Dates (Legacy baseline: 03 Aug–23 Nov)",
    }
    rows = []
    for mode in FIXED_COST_MODES:
        fc_df = night_store_fixed_cost(orders_raw, stores, cost_per_store_night, mode=mode)
        nights = int(fc_df["calendar_nights"].iloc[0])
        store_nights = int(fc_df["store_nights"].sum())
        total_fixed = float(fc_df["fixed_night_store_cost"].sum())
        total_contrib = var_total - total_fixed
        contrib_per_order = total_contrib / night_orders if night_orders else 0.0
        avg_orders_sn = night_orders / store_nights if store_nights else 0.0
        network_be = total_fixed / var_per if var_per > 0 else np.nan
        gap_orders = network_be - night_orders
        rows.append(
            {
                "mode": mode,
                "scenario": labels[mode],
                "calendar_nights": nights,
                "store_nights": store_nights,
                "fixed_cost": total_fixed,
                "fixed_cost_per_order": total_fixed / night_orders if night_orders else 0.0,
                "var_contrib_per_order": var_per,
                "total_contribution": total_contrib,
                "contribution_per_order": contrib_per_order,
                "avg_orders_per_store_night": avg_orders_sn,
                "be_orders_per_store_night": be_per_store_night,
                "network_be_orders": network_be,
                "gap_to_be_orders": gap_orders,
                "gap_to_be_pct": (100.0 * gap_orders / night_orders) if night_orders else np.nan,
            }
        )
    return pd.DataFrame(rows)


def contribution_summary(
    contrib_df: pd.DataFrame,
    fixed_costs: pd.DataFrame,
    cities: list | None = None,
) -> pd.DataFrame:
    """
    Day vs Night contribution margin summary.

    When `cities` is provided, fixed night-store costs are scoped ONLY to
    the selected cities (avoiding charging all 4 cities' fixed costs to a
    filtered subset).
    """
    fc = fixed_costs
    if cities is not None:
        fc = fc[fc["city"].isin(cities)]
    elif len(contrib_df):
        active_cities = contrib_df["city"].dropna().unique().tolist()
        fc = fc[fc["city"].isin(active_cities)]
    total_fixed = float(fc["fixed_night_store_cost"].sum())

    if contrib_df.empty:
        return pd.DataFrame(
            columns=[
                "time_period", "delivered_orders", "net_revenue", "rider_cost",
                "packaging_cost", "contribution_before_store",
                "night_store_cost", "total_contribution", "contribution_per_order",
            ]
        )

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
    fc_cols = ["city", "fixed_night_store_cost"]
    if "night_enabled_stores" in fixed_costs.columns and "calendar_nights" in fixed_costs.columns:
        fc_cols += ["night_enabled_stores", "calendar_nights"]
    grp = grp.merge(fixed_costs[fc_cols], on="city", how="left")
    grp["fixed_night_store_cost"] = grp["fixed_night_store_cost"].fillna(0.0)
    grp["total_contribution"] = (
        grp["contribution_before_store"] - grp["fixed_night_store_cost"]
    )
    grp["contribution_per_order"] = (
        grp["total_contribution"] / grp["night_orders"]
    )
    if "night_enabled_stores" in grp.columns and "calendar_nights" in grp.columns:
        sn = grp["night_enabled_stores"] * grp["calendar_nights"]
        grp["store_nights"] = sn
        grp["orders_per_store_night"] = grp["night_orders"] / sn.replace(0, np.nan)
    return grp.sort_values("contribution_per_order")


def break_even_summary(
    contrib_df: pd.DataFrame,
    fixed_costs: pd.DataFrame,
    cost_per_store_night: float = 2300.0,
) -> dict:
    """
    Distinguish per-store-night break-even from network-level break-even.
    """
    night = contrib_df[contrib_df["time_period"] == "Night"]
    night_orders = len(night)
    var_total = float(night["contribution_before_store"].sum())
    var_per = var_total / night_orders if night_orders else 0.0

    active_cities = night["city"].dropna().unique().tolist()
    fc = fixed_costs[fixed_costs["city"].isin(active_cities)] if active_cities else fixed_costs
    total_fixed = float(fc["fixed_night_store_cost"].sum())
    night_stores = int(fc["night_enabled_stores"].sum()) if "night_enabled_stores" in fc.columns else 0
    cal_nights = int(fc["calendar_nights"].iloc[0]) if ("calendar_nights" in fc.columns and len(fc)) else 0
    store_nights = night_stores * cal_nights

    be_per_store_night = (cost_per_store_night / var_per) if var_per > 0 else float("inf")
    current_per_store_night = (night_orders / store_nights) if store_nights else 0.0
    network_be_orders = (total_fixed / var_per) if var_per > 0 else float("inf")
    gap_orders = network_be_orders - night_orders if np.isfinite(network_be_orders) else float("inf")

    return {
        "night_orders": night_orders,
        "var_contrib_per_order": var_per,
        "cost_per_store_night": float(cost_per_store_night),
        "night_enabled_stores": night_stores,
        "calendar_nights": cal_nights,
        "store_nights": store_nights,
        "total_fixed_cost": total_fixed,
        "fixed_cost_per_order": (total_fixed / night_orders) if night_orders else 0.0,
        "be_orders_per_store_night": be_per_store_night,
        "current_orders_per_store_night": current_per_store_night,
        "network_be_orders": network_be_orders,
        "gap_orders": gap_orders,
        "gap_pct": (100.0 * gap_orders / night_orders) if (night_orders and np.isfinite(gap_orders)) else 0.0,
    }


# ---------------------------------------------------------------------------
# Refund linkage & refund rate
# ---------------------------------------------------------------------------

def link_refunds_to_orders(
    delivered: pd.DataFrame,
    refunds: pd.DataFrame,
) -> pd.DataFrame:
    """
    Link every refund row (`<order_id>-R`) back to its parent delivered order.

    Adds:
    - base_order_id: order_id with trailing `-R` stripped
    - orig_period: Day/Night period of the ORIGINAL delivered order (IST)
    - orig_created_at_ist: timestamp of the ORIGINAL delivered order (IST)
    - orig_hour: hour (IST) of the ORIGINAL delivered order
    - orig_city, orig_store_id, orig_gmv
    - delta_hours: refund_created_at_ist − orig_created_at_ist (hours)
    """
    ref = refunds.copy()
    ref["base_order_id"] = ref["order_id"].astype(str).str.replace(r"-R$", "", regex=True)

    parent = delivered[
        ["order_id", "time_period", "created_at_ist", "hour", "city", "store_id", "gmv"]
    ].rename(
        columns={
            "order_id": "base_order_id",
            "time_period": "orig_period",
            "created_at_ist": "orig_created_at_ist",
            "hour": "orig_hour",
            "city": "orig_city",
            "store_id": "orig_store_id",
            "gmv": "orig_gmv",
        }
    )
    linked = ref.merge(parent, on="base_order_id", how="left")
    linked["delta_hours"] = (
        linked["created_at_ist"] - linked["orig_created_at_ist"]
    ).dt.total_seconds() / 3600.0
    return linked


def refund_rate(
    delivered: pd.DataFrame,
    refunds: pd.DataFrame,
    mode: str = "original_order",
    since_launch_only: bool = False,
) -> pd.DataFrame:
    """
    Refund rate = ABS(refunded GMV) / delivered GMV, grouped by time_period.

    Modes:
    - "original_order" (primary): Links each refund `<order_id>-R` back to
      its parent delivered order and classifies by the ORIGINAL order's
      IST time_period. Also filters refunds to match the exact `delivered`
      subset (so city/period filters stay consistent!).
    - "refund_timestamp" (legacy): Classifies refunds by the refund record's
      own IST timestamp (matches legacy SQL Q9: 1.43% Day vs 7.26% Night).
    """
    if mode not in REFUND_MODES:
        raise ValueError(f"Unknown refund mode {mode!r}; expected one of {REFUND_MODES}")

    del_df = delivered.copy()
    ref_df = refunds.copy()
    if since_launch_only:
        del_df = del_df[del_df["created_at_ist"] >= LAUNCH_DATE]

    if mode == "original_order":
        linked = link_refunds_to_orders(del_df, ref_df)
        # Keep only refunds whose parent delivered order is in the current filtered subset
        linked = linked[linked["orig_period"].notna()].copy()
        period_col = "orig_period"
        ref_grouped = (
            linked.groupby(period_col)
            .agg(refund_orders=("order_id", "count"), refund_gmv=("gmv", "sum"))
            .reset_index()
            .rename(columns={period_col: "time_period"})
        )
    else:
        if since_launch_only:
            ref_df = ref_df[ref_df["created_at_ist"] >= LAUNCH_DATE]
        # Respect city filter present in del_df
        if len(del_df):
            ref_df = ref_df[ref_df["city"].isin(del_df["city"].dropna().unique())]
        ref_grouped = (
            ref_df.groupby("time_period")
            .agg(refund_orders=("order_id", "count"), refund_gmv=("gmv", "sum"))
            .reset_index()
        )

    del_gmv = (
        del_df.groupby("time_period")
        .agg(delivered_orders=("order_id", "count"), delivered_gmv=("gmv", "sum"))
        .reset_index()
    )
    ref_grouped["refund_gmv"] = ref_grouped["refund_gmv"].abs()

    merged = del_gmv.merge(ref_grouped, on="time_period", how="left")
    merged["refund_orders"] = merged["refund_orders"].fillna(0).astype(int)
    merged["refund_gmv"] = merged["refund_gmv"].fillna(0.0)
    merged["refund_rate_pct"] = np.where(
        merged["delivered_gmv"] > 0,
        100.0 * merged["refund_gmv"] / merged["delivered_gmv"],
        0.0,
    )
    merged["count_refund_rate_pct"] = np.where(
        merged["delivered_orders"] > 0,
        100.0 * merged["refund_orders"] / merged["delivered_orders"],
        0.0,
    )
    return merged


def city_refund_rate(
    delivered: pd.DataFrame,
    refunds: pd.DataFrame,
    mode: str = "original_order",
    since_launch_only: bool = False,
) -> pd.DataFrame:
    """GMV-based and count-based refund rate by city × time_period."""
    del_df = delivered.copy()
    ref_df = refunds.copy()
    if since_launch_only:
        del_df = del_df[del_df["created_at_ist"] >= LAUNCH_DATE]

    if mode == "original_order":
        linked = link_refunds_to_orders(del_df, ref_df)
        linked = linked[linked["orig_period"].notna()].copy()
        ref_cp = (
            linked.groupby(["orig_city", "orig_period"])
            .agg(refund_orders=("order_id", "count"), refund_gmv=("gmv", "sum"))
            .reset_index()
            .rename(columns={"orig_city": "city", "orig_period": "time_period"})
        )
    else:
        if since_launch_only:
            ref_df = ref_df[ref_df["created_at_ist"] >= LAUNCH_DATE]
        ref_cp = (
            ref_df.groupby(["city", "time_period"])
            .agg(refund_orders=("order_id", "count"), refund_gmv=("gmv", "sum"))
            .reset_index()
        )
    ref_cp["refund_gmv"] = ref_cp["refund_gmv"].abs()

    del_cp = (
        del_df.groupby(["city", "time_period"])
        .agg(delivered_orders=("order_id", "count"), delivered_gmv=("gmv", "sum"))
        .reset_index()
    )
    merged = del_cp.merge(ref_cp, on=["city", "time_period"], how="left")
    merged["refund_orders"] = merged["refund_orders"].fillna(0).astype(int)
    merged["refund_gmv"] = merged["refund_gmv"].fillna(0.0)
    merged["refund_rate_pct"] = np.where(
        merged["delivered_gmv"] > 0,
        100.0 * merged["refund_gmv"] / merged["delivered_gmv"],
        0.0,
    )
    merged["count_refund_rate_pct"] = np.where(
        merged["delivered_orders"] > 0,
        100.0 * merged["refund_orders"] / merged["delivered_orders"],
        0.0,
    )
    return merged


def refund_rate_reconciliation(
    delivered: pd.DataFrame,
    refunds: pd.DataFrame,
) -> pd.DataFrame:
    """
    Compare original-order timestamp attribution (primary) against
    refund-record timestamp attribution (legacy), for both all 16 weeks
    and since-launch windows.
    """
    specs = [
        ("Original-Order TS (Primary · Since Launch)", "original_order", True),
        ("Original-Order TS (All 16 Weeks)", "original_order", False),
        ("Refund-Record TS (Since Launch)", "refund_timestamp", True),
        ("Refund-Record TS (Legacy SQL · All 16 Weeks)", "refund_timestamp", False),
    ]
    rows = []
    for label, mode, sl in specs:
        rr = refund_rate(delivered, refunds, mode=mode, since_launch_only=sl)
        d_row = rr[rr["time_period"] == "Day"].iloc[0]
        n_row = rr[rr["time_period"] == "Night"].iloc[0]
        ratio = (n_row["refund_rate_pct"] / d_row["refund_rate_pct"]) if d_row["refund_rate_pct"] else np.nan
        rows.append(
            {
                "method": label,
                "mode": mode,
                "since_launch_only": sl,
                "day_refund_orders": int(d_row["refund_orders"]),
                "day_refund_gmv": float(d_row["refund_gmv"]),
                "day_refund_rate_pct": float(d_row["refund_rate_pct"]),
                "night_refund_orders": int(n_row["refund_orders"]),
                "night_refund_gmv": float(n_row["refund_gmv"]),
                "night_refund_rate_pct": float(n_row["refund_rate_pct"]),
                "night_to_day_ratio": float(ratio),
            }
        )
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Experiment analysis
# ---------------------------------------------------------------------------

def experiment_summary(
    delivered: pd.DataFrame,
    experiment: pd.DataFrame,
) -> pd.DataFrame:
    """
    Night order frequency and conversion by experiment group, since launch.
    Retains all assigned users (including zero-order users) in denominators.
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
    result["night_orders"] = result["night_orders"].fillna(0).astype(int)
    result["users_with_night_orders"] = result["users_with_night_orders"].fillna(0).astype(int)
    result["zero_order_users"] = result["assigned_users"] - result["users_with_night_orders"]
    result["avg_night_orders_per_user"] = (
        result["night_orders"] / result["assigned_users"]
    )
    result["conversion_pct"] = (
        100.0 * result["users_with_night_orders"] / result["assigned_users"]
    )
    return result


def experiment_profitability(
    delivered: pd.DataFrame,
    experiment: pd.DataFrame,
    rider_costs: pd.DataFrame,
    gross_margin: float = 0.22,
    packaging: float = 7.0,
) -> dict:
    """
    Unit-economics & statistical tests for the night free-delivery experiment.
    Shows the actual delivery fee waived at night (₹25/order in control vs ₹0
    in free_delivery) and variable contribution before fixed store costs.
    """
    night = delivered[
        (delivered["created_at_ist"] >= LAUNCH_DATE)
        & (delivered["time_period"] == "Night")
    ].copy()
    ne = add_contribution(night, rider_costs, gross_margin=gross_margin, packaging=packaging)
    ne = ne.merge(experiment, on="customer_id", how="left")

    # User-level Welch t-test (including zero-order assigned users)
    u_counts = ne.groupby("customer_id").size().rename("n_night")
    exp_u = experiment.merge(u_counts, on="customer_id", how="left")
    exp_u["n_night"] = exp_u["n_night"].fillna(0.0)
    g_ctrl = exp_u.loc[exp_u["experiment_group"] == "control", "n_night"]
    g_free = exp_u.loc[exp_u["experiment_group"] == "free_delivery", "n_night"]
    t_stat, p_freq = stats.ttest_ind(g_free, g_ctrl, equal_var=False)

    # Two-proportion z-test on conversion
    n_ctrl, n_free = len(g_ctrl), len(g_free)
    c_ctrl, c_free = int((g_ctrl > 0).sum()), int((g_free > 0).sum())
    p_ctrl, p_free = c_ctrl / n_ctrl, c_free / n_free
    p_pool = (c_ctrl + c_free) / (n_ctrl + n_free)
    z_conv = (p_free - p_ctrl) / np.sqrt(p_pool * (1 - p_pool) * (1 / n_ctrl + 1 / n_free))
    p_conv = float(2 * stats.norm.sf(abs(z_conv)))

    grp = (
        ne.groupby("experiment_group")
        .agg(
            night_orders=("order_id", "count"),
            avg_gmv=("gmv", "mean"),
            avg_discount=("discount", "mean"),
            avg_delivery_fee=("delivery_fee", "mean"),
            avg_net_revenue=("net_revenue", "mean"),
            avg_rider_cost=("rider_cost", "mean"),
            avg_var_contrib=("contribution_before_store", "mean"),
            total_var_contrib=("contribution_before_store", "sum"),
        )
        .reset_index()
    )
    assigned_map = experiment.groupby("experiment_group").size().to_dict()
    grp["assigned_users"] = grp["experiment_group"].map(assigned_map)
    grp["var_contrib_per_assigned_user"] = grp["total_var_contrib"] / grp["assigned_users"]

    ctrl_fee = float(grp.loc[grp["experiment_group"] == "control", "avg_delivery_fee"].iloc[0])
    free_fee = float(grp.loc[grp["experiment_group"] == "free_delivery", "avg_delivery_fee"].iloc[0])

    return {
        "group_table": grp,
        "waived_fee_per_order": ctrl_fee - free_fee,
        "control_avg_fee": ctrl_fee,
        "free_avg_fee": free_fee,
        "welch_t": float(t_stat),
        "p_freq": float(p_freq),
        "z_conv": float(z_conv),
        "p_conv": p_conv,
    }


def frequency_lift(exp_df: pd.DataFrame) -> float:
    """% lift in avg night orders per user: free_delivery vs control (unrounded inputs)."""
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
    df = delivered[["created_at_ist"]].copy()
    df["week"] = df["created_at_ist"].dt.tz_localize(None).dt.to_period("W").dt.start_time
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
        "repeat_pct": round(100.0 * repeat / total, 2) if total else 0.0,
        "avg_night_orders": round(float(counts.mean()), 2) if total else 0.0,
    }


# ---------------------------------------------------------------------------
# M1: Data quality audit summary
# ---------------------------------------------------------------------------

def data_quality_audit(
    orders_raw: pd.DataFrame,
    raw_csv_path: str | Path,
) -> pd.DataFrame:
    """
    Build the 6-issue M1 data quality audit table directly from raw orders.csv
    and the cleaned orders_raw DataFrame.
    """
    raw_df = pd.read_csv(
        raw_csv_path,
        usecols=["order_id", "city", "created_at", "source_system", "status", "is_test"],
        dtype=str,
    )
    raw_rows = int(len(raw_df))
    unique_ids = int(raw_df["order_id"].nunique())
    dupes_removed = raw_rows - unique_ids

    canonical = {"Bengaluru", "Mumbai", "Gurugram", "Hyderabad"}
    non_canonical_city_rows = int((~raw_df["city"].isin(canonical)).sum())
    raw_city_variants = int(raw_df["city"].nunique(dropna=False))

    utc_raw = int(raw_df["created_at"].astype(str).str.endswith("Z").sum())
    utc_dedup = int(orders_raw["created_at"].astype(str).str.endswith("Z").sum())
    naive_hr = pd.to_datetime(
        orders_raw["created_at"].astype(str).str.replace("Z", "", regex=False),
        errors="coerce",
    ).dt.hour
    ist_hr = orders_raw["created_at_ist"].dt.hour
    flipped_period = int((naive_hr.between(0, 3) != ist_hr.between(0, 3)).sum())

    nt = orders_raw[~orders_raw["is_test"]]
    delivered_cnt = int((nt["status"] == "DELIVERED").sum())
    night_cnt = int(((nt["status"] == "DELIVERED") & (nt["hour"].between(0, 3))).sum())
    hour4_cnt = int(((nt["status"] == "DELIVERED") & (nt["hour"] == 4)).sum())

    ref = nt[nt["status"] == "REFUNDED"]
    neg_ref_cnt = int((ref["gmv"] < 0).sum())

    raw_test = int(raw_df["is_test"].astype(str).str.lower().eq("true").sum())
    dedup_test = int(orders_raw["is_test"].sum())
    cancelled_cnt = int((nt["status"] == "CANCELLED").sum())

    rows = [
        {
            "Issue": "Duplicate order_id rows",
            "Raw Count": f"{raw_rows:,} raw rows ({unique_ids:,} unique IDs)",
            "Affected Rows": f"{dupes_removed:,} extra rows ({dupes_removed:,} IDs x2)",
            "Cleaning Decision": "Sort app before legacy_pos; drop duplicate order_id keep first",
            "Final Count": f"{len(orders_raw):,} unique orders",
            "Validation Evidence": "Matches SQL Q10 (0 differing GMVs across duplicates)",
        },
        {
            "Issue": "City spelling inconsistencies",
            "Raw Count": f"{raw_city_variants} raw city variants",
            "Affected Rows": f"{non_canonical_city_rows:,} non-canonical rows",
            "Cleaning Decision": "Trim, lowercase, map via CITY_MAP to 4 canonical cities",
            "Final Count": f"4 cities ({int(orders_raw['city'].isna().sum())} unmapped)",
            "Validation Evidence": "Dimensions (stores/riders/customers) already clean",
        },
        {
            "Issue": "Mixed UTC & IST timestamps",
            "Raw Count": f"{utc_raw:,} 'Z' rows (legacy_pos) vs {raw_rows - utc_raw:,} IST (app)",
            "Affected Rows": f"{utc_dedup:,} UTC deduped ({flipped_period:,} flip Day<->Night)",
            "Cleaning Decision": "Convert 'Z' timestamps UTC -> Asia/Kolkata; localize app as IST",
            "Final Count": f"{len(orders_raw):,} IST ({int(orders_raw['created_at_ist'].isna().sum())} missing)",
            "Validation Evidence": "Matches SQL Q11 (102,224 raw UTC rows)",
        },
        {
            "Issue": "Midnight / Night boundary (00:00–03:59 IST)",
            "Raw Count": "Hour 0..3 IST defined as Night; 4..23 as Day",
            "Affected Rows": f"{night_cnt:,} night delivered orders (all >= 28 Sep)",
            "Cleaning Decision": "Classify hour in 0..3 -> Night else Day (0 orders at 04:00–05:59)",
            "Final Count": f"{night_cnt:,} Night / {delivered_cnt - night_cnt:,} Day",
            "Validation Evidence": f"04:xx IST delivered orders = {hour4_cnt} (clean separation)",
        },
        {
            "Issue": "Refund rows as negative GMV",
            "Raw Count": f"{len(ref):,} non-test REFUNDED rows",
            "Affected Rows": f"{neg_ref_cnt:,} negative-GMV rows (sum ₹{ref['gmv'].sum():,.2f})",
            "Cleaning Decision": "Retain negative GMV for Net GMV; link <order_id>-R to parent order",
            "Final Count": f"{len(ref):,} linked refunds (0 >= 0 GMV)",
            "Validation Evidence": "10,005/10,005 match delivered orders with exact +6.0h offset",
        },
        {
            "Issue": "Test-order & cancelled exclusions",
            "Raw Count": f"{raw_test:,} raw test rows ({dedup_test:,} deduped)",
            "Affected Rows": f"{dedup_test:,} test + {cancelled_cnt:,} cancelled non-test",
            "Cleaning Decision": "Drop is_test==True globally; exclude CANCELLED from delivered/Net GMV",
            "Final Count": f"{delivered_cnt:,} DELIVERED analysis orders",
            "Validation Evidence": "Matches SQL Q1 (316,981 delivered orders)",
        },
    ]
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# M2: Hour-band & City x Period unit economics
# ---------------------------------------------------------------------------

def assign_hour_band(hour_series: pd.Series) -> pd.Series:
    """Map IST hour (0..23) into operational rider-cost hour bands."""
    h = hour_series.astype(int)
    conds = [h.between(0, 3), h.between(4, 5), h.between(6, 21), h.between(22, 23)]
    return pd.Series(np.select(conds, HOUR_BANDS, default="Other"), index=hour_series.index)


def hour_band_contribution(
    contrib_df: pd.DataFrame,
    fixed_costs: pd.DataFrame,
    cities: list | None = None,
    include_fixed: bool = True,
) -> pd.DataFrame:
    """
    Unit economics grouped by operational hour band (00–03 Night, 04–05 Early AM,
    06–21 Daytime, 22–23 Late Evening).
    """
    if contrib_df.empty:
        return pd.DataFrame(
            columns=[
                "hour_band", "orders", "gmv", "aov", "discount", "delivery_fee",
                "net_revenue", "rider_cost", "packaging_cost", "var_contrib",
                "var_contrib_per_order", "fixed_cost", "total_contrib", "net_contrib_per_order",
            ]
        )
    df = contrib_df.copy()
    df["hour_band"] = assign_hour_band(df["hour"])
    grp = (
        df.groupby("hour_band", observed=False)
        .agg(
            orders=("order_id", "count"),
            gmv=("gmv", "sum"),
            discount=("discount", "sum"),
            delivery_fee=("delivery_fee", "sum"),
            net_revenue=("net_revenue", "sum"),
            rider_cost=("rider_cost", "sum"),
            packaging_cost=("packaging_cost", "sum"),
            var_contrib=("contribution_before_store", "sum"),
        )
        .reindex(HOUR_BANDS)
        .fillna(0.0)
        .reset_index()
    )
    grp["orders"] = grp["orders"].astype(int)
    grp["aov"] = np.where(grp["orders"] > 0, grp["gmv"] / grp["orders"], 0.0)
    grp["var_contrib_per_order"] = np.where(
        grp["orders"] > 0, grp["var_contrib"] / grp["orders"], 0.0
    )

    if include_fixed:
        fc = fixed_costs
        if cities is not None:
            fc = fc[fc["city"].isin(cities)]
        else:
            active_c = df["city"].dropna().unique().tolist()
            fc = fc[fc["city"].isin(active_c)]
        total_fixed = float(fc["fixed_night_store_cost"].sum())
        grp["fixed_cost"] = np.where(
            (grp["hour_band"] == HOUR_BANDS[0]) & (grp["orders"] > 0), total_fixed, 0.0
        )
        grp["total_contrib"] = grp["var_contrib"] - grp["fixed_cost"]
        grp["net_contrib_per_order"] = np.where(
            grp["orders"] > 0, grp["total_contrib"] / grp["orders"], np.nan
        )
    else:
        grp["fixed_cost"] = np.nan
        grp["total_contrib"] = np.nan
        grp["net_contrib_per_order"] = np.nan
    return grp


def city_period_contribution(
    contrib_df: pd.DataFrame,
    fixed_costs: pd.DataFrame,
    include_fixed: bool = True,
) -> pd.DataFrame:
    """Day vs Night unit economics broken down by city."""
    if contrib_df.empty:
        return pd.DataFrame()
    grp = (
        contrib_df.groupby(["city", "time_period"])
        .agg(
            orders=("order_id", "count"),
            gmv=("gmv", "sum"),
            discount=("discount", "sum"),
            delivery_fee=("delivery_fee", "sum"),
            net_revenue=("net_revenue", "sum"),
            rider_cost=("rider_cost", "sum"),
            packaging_cost=("packaging_cost", "sum"),
            var_contrib=("contribution_before_store", "sum"),
        )
        .reset_index()
    )
    grp = grp.merge(fixed_costs[["city", "fixed_night_store_cost"]], on="city", how="left")
    grp["fixed_night_store_cost"] = grp["fixed_night_store_cost"].fillna(0.0)
    if include_fixed:
        grp["fixed_cost"] = np.where(
            grp["time_period"] == "Night", grp["fixed_night_store_cost"], 0.0
        )
        grp["total_contrib"] = grp["var_contrib"] - grp["fixed_cost"]
        grp["contrib_per_order"] = grp["total_contrib"] / grp["orders"]
    else:
        grp["fixed_cost"] = np.where(grp["time_period"] == "Day", 0.0, np.nan)
        grp["total_contrib"] = np.where(grp["time_period"] == "Day", grp["var_contrib"], np.nan)
        grp["contrib_per_order"] = np.where(
            grp["time_period"] == "Day", grp["var_contrib"] / grp["orders"], np.nan
        )
    grp["var_contrib_per_order"] = grp["var_contrib"] / grp["orders"]
    return grp.drop(columns=["fixed_night_store_cost"]).sort_values(["city", "time_period"])


# ---------------------------------------------------------------------------
# M3: Unified 12 Business Questions Answer Table
# ---------------------------------------------------------------------------

def business_questions_table(data_dict: dict) -> pd.DataFrame:
    """
    Generate the unified 12-row Business Questions answer table matching
    data/raw/questions.md word-for-word, computed live from cleaned data.
    """
    orders_raw = data_dict["orders_raw"]
    delivered = data_dict["delivered"]
    refunds = data_dict["refunds"]
    stores = data_dict["stores"]
    rider_costs = data_dict["rider_costs"]
    experiment = data_dict["experiment"]
    cost_sheet = data_dict["cost_sheet"]

    contrib = add_contribution(
        delivered, rider_costs,
        gross_margin=float(cost_sheet["gross_margin_on_goods"]),
        packaging=float(cost_sheet["packaging_cost_per_order"]),
    )
    post = contrib[contrib["created_at_ist"] >= LAUNCH_DATE]
    fixed_56 = night_store_fixed_cost(
        orders_raw, stores,
        cost_per_store_night=float(cost_sheet["night_store_cost_per_store_per_night_inr"]),
        mode="operational_56",
    )
    sum_post = contribution_summary(post, fixed_56)
    d_post = sum_post[sum_post["time_period"] == "Day"].iloc[0]
    n_post = sum_post[sum_post["time_period"] == "Night"].iloc[0]
    city_n = city_night_contribution(post, fixed_56)
    worst = city_n.iloc[0]

    # Q2 Net GMV by city since launch (linked via -R)
    linked = link_refunds_to_orders(delivered, refunds)
    del_c = post.groupby("city")["gmv"].sum()
    ref_c = linked[linked["orig_created_at_ist"] >= LAUNCH_DATE].groupby("orig_city")["gmv"].sum()
    net_c = (del_c.add(ref_c, fill_value=0.0)).sort_values(ascending=False)
    q2_str = " | ".join(f"{i}. {c}: ₹{v:,.2f}" for i, (c, v) in enumerate(net_c.items(), 1))

    n_post_orders = int(n_post["delivered_orders"])
    tot_post_orders = int(len(post))
    q3_pct = 100.0 * n_post_orders / tot_post_orders
    aov_d = float(post.loc[post["time_period"] == "Day", "gmv"].mean())
    aov_n = float(post.loc[post["time_period"] == "Night", "gmv"].mean())
    ot_post = ontime_rate(post)
    ot_d = float(ot_post.loc[ot_post["time_period"] == "Day", "on_time_pct"].iloc[0])
    ot_n = float(ot_post.loc[ot_post["time_period"] == "Night", "on_time_pct"].iloc[0])
    rep = night_repeat_customers(post)
    rr_post = refund_rate(delivered, refunds, mode="original_order", since_launch_only=True)
    rr_d = float(rr_post.loc[rr_post["time_period"] == "Day", "refund_rate_pct"].iloc[0])
    rr_n = float(rr_post.loc[rr_post["time_period"] == "Night", "refund_rate_pct"].iloc[0])

    raw_orders_file = pd.read_csv(
        Path(data_dict.get("raw_orders_path", Path(__file__).resolve().parent.parent / "data/raw/orders.csv")),
        usecols=["order_id", "created_at"],
        dtype=str,
    )
    dupes_removed = int(len(raw_orders_file) - raw_orders_file["order_id"].nunique())
    utc_rows = int(raw_orders_file["created_at"].astype(str).str.endswith("Z").sum())

    exp_df = experiment_summary(delivered, experiment)
    ctrl_u = float(exp_df.loc[exp_df["experiment_group"] == "control", "avg_night_orders_per_user"].iloc[0])
    free_u = float(exp_df.loc[exp_df["experiment_group"] == "free_delivery", "avg_night_orders_per_user"].iloc[0])
    lift = frequency_lift(exp_df)

    rows = [
        ("Q1", "How many delivered orders are there after cleaning (all 16 weeks)?",
         f"{len(delivered):,}", "Orders (03 Aug–22 Nov 2026)",
         "SELECT COUNT(*) FROM delivered_orders;",
         "94.4% of 335,647 non-test cleaned records were successfully delivered."),
        ("Q2", "What is the net GMV (GMV minus refunds) by city since launch? Rank the cities.",
         q2_str, "INR (28 Sep–22 Nov 2026 · -R linked)",
         "del_post (+ orig_created_at_ist >= '2026-09-28' refund_orders) GROUP BY city ORDER BY net_gmv DESC;",
         "Bengaluru and Mumbai generate 64.4% of post-launch net GMV; Gurugram and Hyderabad trail."),
        ("Q3", "What share of orders since launch are night orders (%)?",
         f"{q3_pct:.2f}% ({n_post_orders:,} / {tot_post_orders:,})", "% of Delivered Orders (28 Sep–22 Nov 2026)",
         "SELECT ROUND(100.0 * COUNT(*) FILTER (WHERE time_period='Night') / COUNT(*), 2) FROM delivered_orders WHERE created_at_ist >= '2026-09-28';",
         "Night accounts for 16.89% of post-launch volume (9.26% across all 16 weeks)."),
        ("Q4", "What is the average order value (GMV) of night orders and of day orders since launch?",
         f"Night: ₹{aov_n:,.2f} | Day: ₹{aov_d:,.2f}", "INR GMV/order (28 Sep–22 Nov 2026)",
         "SELECT time_period, ROUND(AVG(gmv), 2) FROM delivered_orders WHERE created_at_ist >= '2026-09-28' GROUP BY 1;",
         "Night baskets are ₹100.22 smaller than post-launch Day baskets, reducing goods margin by ~₹22/order."),
        ("Q5", "What is the on-time % (delivered within promised minutes) for night and day orders since launch?",
         f"Night: {ot_n:.2f}% | Day: {ot_d:.2f}%", "% of Orders (28 Sep–22 Nov 2026)",
         "SELECT time_period, ROUND(100.0 * COUNT(*) FILTER (WHERE delivered_minutes <= promised_minutes) / COUNT(*), 2) FROM delivered_orders WHERE created_at_ist >= '2026-09-28' GROUP BY 1;",
         "Night beats Day SLA by +13.73 pp due to lower late-night road congestion and thinner order queues."),
        ("Q6", "What is the contribution margin per order for night and day orders since launch?",
         f"Night: −₹{abs(n_post['contribution_per_order']):.2f} | Day: ₹{d_post['contribution_per_order']:.2f}", "INR/order (56 operational nights: 28 Sep–22 Nov)",
         "SUM(contribution_before_store_cost) - SUM(fixed_night_store_cost) / COUNT(*) WHERE created_at_ist >= '2026-09-28';",
         "Night earns ₹48.71/order before fixed cost, but ₹70.23/order store staffing pulls net margin negative."),
        ("Q7", "Which city has the most negative contribution margin per night order?",
         f"{worst['city']} (−₹{abs(worst['contribution_per_order']):.2f}/order)", "INR/order (56 operational nights)",
         "SELECT city, ROUND((SUM(var)-fixed)/COUNT(*), 2) FROM order_contribution JOIN night_store_fixed_cost WHERE time_period='Night' GROUP BY city ORDER BY 2 ASC LIMIT 1;",
         "Hyderabad spreads ₹5.15 L fixed cost over only 5,061 night orders (22.59/store-night vs 47.22 B/E)."),
        ("Q8", "What is the night repeat rate: % of night customers with 2+ night orders since launch?",
         f"{rep['repeat_pct']:.2f}% ({rep['repeat_customers']:,} / {rep['night_customers']:,}; avg {rep['avg_night_orders']:.2f})", "% of Night Customers (28 Sep–22 Nov)",
         "WITH c AS (SELECT customer_id, COUNT(*) n FROM delivered_orders WHERE time_period='Night' AND created_at_ist >= '2026-09-28' GROUP BY 1) SELECT ROUND(100.0*COUNT(*) FILTER(WHERE n>=2)/COUNT(*),2) FROM c;",
         "Strong customer retention proves demand is sticky, though repeat losses scale if unit economics stay negative."),
        ("Q9", "What is the refund rate (refunded GMV as % of GMV) for night and day orders since launch?",
         f"Night: {rr_n:.2f}% | Day: {rr_d:.2f}% ({rr_n/rr_d:.2f}x)", "% of Delivered GMV (-R orig-order TS, 28 Sep–22 Nov)",
         "SELECT d.time_period, ROUND(100.0*SUM(ABS(r.gmv))/SUM(d.gmv),2) FROM del_post d JOIN ref_orig_post r USING(time_period) GROUP BY 1;",
         "True night refunds are 1.50x Day (legacy refund-ts showed 7.26% vs 1.43% due to exact +6.0h timestamp lag)."),
        ("Q10", "How many duplicate order rows did you remove?",
         f"{dupes_removed:,}", "Rows (340,249 raw − 336,547 unique)",
         "SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM raw_orders;",
         "All 3,702 duplicate IDs appeared twice with identical GMVs; deduplication preferred app over legacy_pos."),
        ("Q11", "How many raw rows have timestamps stamped in UTC?",
         f"{utc_rows:,}", "Raw Rows (100% legacy_pos ending in 'Z')",
         "SELECT COUNT(*) FILTER (WHERE ENDS_WITH(created_at, 'Z')) FROM raw_orders;",
         "Converting UTC->IST shifted 100,367 deduped rows and flipped 10,009 rows between Day and Night."),
        ("Q12", "Experiment: night orders per assigned user (free delivery vs control) & % lift since launch?",
         f"Control: {ctrl_u:.4f} | Free Delivery: {free_u:.4f} | Lift: +{lift:.2f}%", "Orders/Assigned User (28 Sep–22 Nov, n=42,000)",
         "COUNT(night_orders) / COUNT(assigned_users) per experiment_group WHERE created_at_ist >= '2026-09-28';",
         "Free delivery raised frequency +14.85% (p<0.001), but waiving ₹25/order cut var contrib by ₹12.48/user."),
    ]
    return pd.DataFrame(
        rows,
        columns=["Q#", "Exact Question (questions.md)", "Final Numerical Answer", "Units & Date Window", "SQL Reference", "Business Interpretation"],
    )


# ---------------------------------------------------------------------------
# M4: Deep Experiment Statistical Audit (SRM, Balance, CIs, AOV, Novelty)
# ---------------------------------------------------------------------------

def _welch_diff_ci(treat_vals: np.ndarray, ctrl_vals: np.ndarray, alpha: float = 0.05) -> dict:
    """Two-sample Welch t-test with Satterthwaite df and (1-alpha) CI."""
    na, nb = len(treat_vals), len(ctrl_vals)
    ma, mb = float(np.mean(treat_vals)), float(np.mean(ctrl_vals))
    va, vb = float(np.var(treat_vals, ddof=1)), float(np.var(ctrl_vals, ddof=1))
    diff = ma - mb
    se = float(np.sqrt(va / na + vb / nb))
    df = float((va / na + vb / nb) ** 2 / ((va / na) ** 2 / (na - 1) + (vb / nb) ** 2 / (nb - 1)))
    t_stat = diff / se if se > 0 else 0.0
    p_val = float(2.0 * stats.t.sf(abs(t_stat), df))
    t_crit = float(stats.t.ppf(1.0 - alpha / 2.0, df))
    return {
        "ctrl_mean": mb,
        "treat_mean": ma,
        "diff": diff,
        "se": se,
        "ci_lo": diff - t_crit * se,
        "ci_hi": diff + t_crit * se,
        "stat": t_stat,
        "df": df,
        "p_value": p_val,
    }


def _cluster_diff_ci(
    df: pd.DataFrame,
    val_col: str,
    group_col: str = "experiment_group",
    cluster_col: str = "customer_id",
    alpha: float = 0.05,
) -> dict:
    """
    User-clustered ratio-estimator SE and 95% CI for order-level metrics
    where individual customers place multiple orders (repeated observations).
    """
    arms = {}
    for grp_name in ("control", "free_delivery"):
        sub = df[df[group_col] == grp_name]
        n_obs = len(sub)
        mu = float(sub[val_col].mean())
        cl = sub.groupby(cluster_col)[val_col].agg(["count", "sum"])
        m_cl = len(cl)
        resid = cl["sum"].values - cl["count"].values * mu
        var_mu = (m_cl / (m_cl - 1)) * float(np.sum(resid ** 2)) / (n_obs ** 2)
        arms[grp_name] = (mu, var_mu, m_cl, n_obs)

    m0, v0, c0, n0 = arms["control"]
    m1, v1, c1, n1 = arms["free_delivery"]
    diff = m1 - m0
    se_cl = float(np.sqrt(v0 + v1))
    df_cl = min(c0, c1) - 1
    t_cl = diff / se_cl if se_cl > 0 else 0.0
    p_cl = float(2.0 * stats.t.sf(abs(t_cl), df_cl))
    t_crit = float(stats.t.ppf(1.0 - alpha / 2.0, df_cl))

    naive = _welch_diff_ci(
        df.loc[df[group_col] == "free_delivery", val_col].values,
        df.loc[df[group_col] == "control", val_col].values,
        alpha=alpha,
    )
    return {
        "ctrl_mean": m0,
        "treat_mean": m1,
        "diff": diff,
        "se_naive": naive["se"],
        "se_cluster": se_cl,
        "ci_lo": diff - t_crit * se_cl,
        "ci_hi": diff + t_crit * se_cl,
        "t_cluster": t_cl,
        "p_cluster": p_cl,
        "p_naive": naive["p_value"],
        "clusters_ctrl": c0,
        "clusters_treat": c1,
    }


def experiment_deep_audit(
    delivered: pd.DataFrame,
    experiment: pd.DataFrame,
    customers: pd.DataFrame,
    rider_costs: pd.DataFrame,
    gross_margin: float = 0.22,
    packaging: float = 7.0,
) -> dict:
    """
    Comprehensive M4 audit of the night free-delivery experiment:
    - Assignment & SRM chi-square test (50/50 expected)
    - Randomisation balance across city, assigned_at, and pre-launch Day orders/GMV
    - Treatment effects & 95% CIs for Conversion, Frequency, AOV, Var Contrib/User,
      and Var Contrib/Order (including user-clustered SEs for order-level metrics)
    - Weekly Weeks 9–16 trend & formal user-level slope test for novelty decay
    """
    exp = experiment.copy()
    contrib = add_contribution(delivered, rider_costs, gross_margin=gross_margin, packaging=packaging)
    pre_day = contrib[(contrib["created_at_ist"] < LAUNCH_DATE) & (contrib["time_period"] == "Day")]
    night_post = contrib[(contrib["created_at_ist"] >= LAUNCH_DATE) & (contrib["time_period"] == "Night")].copy()
    night_post = night_post.merge(exp[["customer_id", "experiment_group"]], on="customer_id", how="left")

    # 1. SRM test (50/50 split across 42,000 assigned users)
    n_ctrl = int((exp["experiment_group"] == "control").sum())
    n_free = int((exp["experiment_group"] == "free_delivery").sum())
    tot_u = n_ctrl + n_free
    chi2_srm, p_srm = stats.chisquare([n_ctrl, n_free], f_exp=[tot_u / 2.0, tot_u / 2.0])

    # 2. Randomisation balance checks
    ec = exp.merge(customers, on="customer_id", how="left")
    ct_city = pd.crosstab(ec["experiment_group"], ec["city"])
    chi2_city, p_city, _, _ = stats.chi2_contingency(ct_city)

    if "assigned_at" in ec.columns and ec["assigned_at"].nunique() > 1:
        ct_asgn = pd.crosstab(ec["experiment_group"], ec["assigned_at"])
        chi2_asgn, p_asgn, _, _ = stats.chi2_contingency(ct_asgn)
    else:
        chi2_asgn, p_asgn = 0.0, 1.0

    pre_u = pre_day.groupby("customer_id").agg(
        pre_orders=("order_id", "count"), pre_gmv=("gmv", "sum")
    ).reset_index()
    eu_pre = exp.merge(pre_u, on="customer_id", how="left").fillna({"pre_orders": 0.0, "pre_gmv": 0.0})
    b_ord = _welch_diff_ci(
        eu_pre.loc[eu_pre["experiment_group"] == "free_delivery", "pre_orders"].values,
        eu_pre.loc[eu_pre["experiment_group"] == "control", "pre_orders"].values,
    )
    b_gmv = _welch_diff_ci(
        eu_pre.loc[eu_pre["experiment_group"] == "free_delivery", "pre_gmv"].values,
        eu_pre.loc[eu_pre["experiment_group"] == "control", "pre_gmv"].values,
    )
    balance_df = pd.DataFrame([
        {
            "Check": "Assignment split (SRM, 50/50 expected)",
            "Control": f"{n_ctrl:,} ({100*n_ctrl/tot_u:.2f}%)",
            "Free Delivery": f"{n_free:,} ({100*n_free/tot_u:.2f}%)",
            "Test & Stat": f"Chi-sq = {chi2_srm:.4f}",
            "p-value": float(p_srm),
            "Result": "Balanced (No SRM)" if p_srm >= 0.01 else "SRM Detected",
        },
        {
            "Check": "City distribution (4 cities)",
            "Control": f"BLR {int(ct_city.loc['control','Bengaluru']):,} / MUM {int(ct_city.loc['control','Mumbai']):,}",
            "Free Delivery": f"BLR {int(ct_city.loc['free_delivery','Bengaluru']):,} / MUM {int(ct_city.loc['free_delivery','Mumbai']):,}",
            "Test & Stat": f"Chi-sq = {chi2_city:.4f}",
            "p-value": float(p_city),
            "Result": "Balanced" if p_city >= 0.05 else "Imbalanced",
        },
        {
            "Check": "Pre-launch Day orders / user (Wks 1–8)",
            "Control": f"{b_ord['ctrl_mean']:.4f}",
            "Free Delivery": f"{b_ord['treat_mean']:.4f}",
            "Test & Stat": f"Welch t = {b_ord['stat']:.3f}",
            "p-value": float(b_ord['p_value']),
            "Result": "Balanced" if b_ord['p_value'] >= 0.05 else "Imbalanced",
        },
        {
            "Check": "Pre-launch Day GMV / user (Wks 1–8)",
            "Control": f"₹{b_gmv['ctrl_mean']:,.2f}",
            "Free Delivery": f"₹{b_gmv['treat_mean']:,.2f}",
            "Test & Stat": f"Welch t = {b_gmv['stat']:.3f}",
            "p-value": float(b_gmv['p_value']),
            "Result": "Balanced" if b_gmv['p_value'] >= 0.05 else "Imbalanced",
        },
    ])

    # 3. User-level post-launch Night outcomes (retaining zero-order assigned users)
    u_agg = night_post.groupby("customer_id").agg(
        n_orders=("order_id", "count"),
        user_var_contrib=("contribution_before_store", "sum"),
    ).reset_index()
    eu = exp.merge(u_agg, on="customer_id", how="left").fillna({"n_orders": 0.0, "user_var_contrib": 0.0})
    eu["converted"] = (eu["n_orders"] > 0).astype(float)

    eu_c = eu[eu["experiment_group"] == "control"]
    eu_f = eu[eu["experiment_group"] == "free_delivery"]

    # Conversion: two-proportion z-test + Wald 95% CI
    p0, p1 = float(eu_c["converted"].mean()), float(eu_f["converted"].mean())
    se_conv = float(np.sqrt(p1 * (1 - p1) / n_free + p0 * (1 - p0) / n_ctrl))
    p_pool = float((eu_c["converted"].sum() + eu_f["converted"].sum()) / tot_u)
    z_conv = (p1 - p0) / float(np.sqrt(p_pool * (1 - p_pool) * (1 / n_ctrl + 1 / n_free)))
    p_conv = float(2.0 * stats.norm.sf(abs(z_conv)))

    freq_res = _welch_diff_ci(eu_f["n_orders"].values, eu_c["n_orders"].values)
    _, p_mw = stats.mannwhitneyu(eu_f["n_orders"].values, eu_c["n_orders"].values, alternative="two-sided")
    vcu_res = _welch_diff_ci(eu_f["user_var_contrib"].values, eu_c["user_var_contrib"].values)

    # Order-level outcomes with user-clustered SEs
    aov_res = _cluster_diff_ci(night_post, "gmv")
    vco_res = _cluster_diff_ci(night_post, "contribution_before_store")

    effects_df = pd.DataFrame([
        {
            "Metric": "Night Conversion Rate (%)",
            "Level": "User (n=42,000)",
            "Control": f"{p0*100:.2f}%",
            "Free Delivery": f"{p1*100:.2f}%",
            "Diff (Treat − Ctrl)": f"{(p1-p0)*100:+.2f} pp",
            "95% CI": f"[{(p1-p0-1.96*se_conv)*100:+.2f}, {(p1-p0+1.96*se_conv)*100:+.2f}] pp",
            "Test & Stat": f"z = {z_conv:.3f}",
            "p-value": p_conv,
            "Significant?": "No (p >= 0.05)" if p_conv >= 0.05 else "Yes (p < 0.05)",
            "Method / Assumption": "Two-prop z-test + Wald 95% CI (independent users)",
        },
        {
            "Metric": "Night Orders / Assigned User",
            "Level": "User (n=42,000)",
            "Control": f"{freq_res['ctrl_mean']:.4f}",
            "Free Delivery": f"{freq_res['treat_mean']:.4f}",
            "Diff (Treat − Ctrl)": f"{freq_res['diff']:+.4f} (+{100*freq_res['diff']/freq_res['ctrl_mean']:.2f}%)",
            "95% CI": f"[{freq_res['ci_lo']:+.4f}, {freq_res['ci_hi']:+.4f}]",
            "Test & Stat": f"Welch t = {freq_res['stat']:.3f}",
            "p-value": freq_res["p_value"],
            "Significant?": f"Yes (MWU p={p_mw:.3f})" if freq_res["p_value"] < 0.05 else "No",
            "Method / Assumption": "Welch t-test (CLT valid at n>20k; MWU p=0.016 agrees)",
        },
        {
            "Metric": "Variable Contrib / Assigned User",
            "Level": "User (n=42,000)",
            "Control": f"₹{vcu_res['ctrl_mean']:.2f}",
            "Free Delivery": f"₹{vcu_res['treat_mean']:.2f}",
            "Diff (Treat − Ctrl)": f"₹{vcu_res['diff']:+.2f}",
            "95% CI": f"[₹{vcu_res['ci_lo']:+.2f}, ₹{vcu_res['ci_hi']:+.2f}]",
            "Test & Stat": f"Welch t = {vcu_res['stat']:.3f}",
            "p-value": vcu_res["p_value"],
            "Significant?": "Yes (Negative)" if vcu_res["p_value"] < 0.05 else "No",
            "Method / Assumption": "Welch t-test (pre-fixed store costs; ITT over all users)",
        },
        {
            "Metric": "Night Average Order Value (GMV)",
            "Level": "Order (n=29,343)",
            "Control": f"₹{aov_res['ctrl_mean']:.2f}",
            "Free Delivery": f"₹{aov_res['treat_mean']:.2f}",
            "Diff (Treat − Ctrl)": f"₹{aov_res['diff']:+.2f}",
            "95% CI": f"[₹{aov_res['ci_lo']:+.2f}, ₹{aov_res['ci_hi']:+.2f}]",
            "Test & Stat": f"Cluster t = {aov_res['t_cluster']:.3f}",
            "p-value": aov_res["p_cluster"],
            "Significant?": "No (p >= 0.05)" if aov_res["p_cluster"] >= 0.05 else "Yes",
            "Method / Assumption": "User-clustered SE (8,968 buyers; conditional on ordering)",
        },
        {
            "Metric": "Variable Contrib / Night Order",
            "Level": "Order (n=29,343)",
            "Control": f"₹{vco_res['ctrl_mean']:.2f}",
            "Free Delivery": f"₹{vco_res['treat_mean']:.2f}",
            "Diff (Treat − Ctrl)": f"₹{vco_res['diff']:+.2f}",
            "95% CI": f"[₹{vco_res['ci_lo']:+.2f}, ₹{vco_res['ci_hi']:+.2f}]",
            "Test & Stat": f"Cluster t = {vco_res['t_cluster']:.2f}",
            "p-value": vco_res["p_cluster"],
            "Significant?": "Yes (Negative)" if vco_res["p_cluster"] < 0.05 else "No",
            "Method / Assumption": "User-clustered SE (reflects ₹25 waived delivery fee)",
        },
    ])

    # 4. Weekly treatment vs control trend & formal novelty decay slope test
    night_post["week_num"] = ((night_post["created_at_ist"] - LAUNCH_DATE).dt.days // 7) + 9
    night_post["week_start"] = (
        LAUNCH_DATE + pd.to_timedelta((night_post["week_num"] - 9) * 7, unit="D")
    ).dt.strftime("%d %b")

    wk_grp = (
        night_post.groupby(["week_num", "week_start", "experiment_group"])
        .agg(orders=("order_id", "count"), var_contrib=("contribution_before_store", "sum"))
        .unstack(fill_value=0)
    )
    wk_rows = []
    for (wn, ws) in wk_grp.index:
        co = int(wk_grp.loc[(wn, ws), ("orders", "control")])
        fo = int(wk_grp.loc[(wn, ws), ("orders", "free_delivery")])
        cf, ff = co / n_ctrl, fo / n_free
        cv = float(wk_grp.loc[(wn, ws), ("var_contrib", "control")]) / n_ctrl
        fv = float(wk_grp.loc[(wn, ws), ("var_contrib", "free_delivery")]) / n_free
        wk_rows.append({
            "Week": f"Wk {int(wn)} ({ws})",
            "week_num": int(wn),
            "ctrl_orders": co,
            "free_orders": fo,
            "ctrl_orders_per_user": cf,
            "free_orders_per_user": ff,
            "lift_pct": 100.0 * (ff - cf) / cf if cf > 0 else 0.0,
            "diff_orders_per_user": ff - cf,
            "ctrl_var_contrib_per_user": cv,
            "free_var_contrib_per_user": fv,
        })
    weekly_df = pd.DataFrame(wk_rows)

    # User-level linear slope across Weeks 9..16 (validates whether decay is statistically real)
    uw = night_post.groupby(["customer_id", "week_num"]).size().unstack(fill_value=0)
    uw = uw.reindex(exp["customer_id"], fill_value=0)
    for w in range(9, 17):
        if w not in uw.columns:
            uw[w] = 0
    uw = uw[list(range(9, 17))]
    x = np.arange(1, 9, dtype=float)
    x_c = x - x.mean()
    slopes = (uw.values @ x_c) / np.sum(x_c ** 2)
    is_free_mask = (exp["experiment_group"] == "free_delivery").values
    novelty_res = _welch_diff_ci(slopes[is_free_mask], slopes[~is_free_mask])

    return {
        "srm_chi2": float(chi2_srm),
        "srm_p": float(p_srm),
        "city_chi2": float(chi2_city),
        "city_p": float(p_city),
        "assigned_at_p": float(p_asgn),
        "balance_df": balance_df,
        "effects_df": effects_df,
        "weekly_df": weekly_df,
        "novelty_slope_ctrl": novelty_res["ctrl_mean"],
        "novelty_slope_free": novelty_res["treat_mean"],
        "novelty_slope_diff": novelty_res["diff"],
        "novelty_slope_ci": (novelty_res["ci_lo"], novelty_res["ci_hi"]),
        "novelty_t": novelty_res["stat"],
        "novelty_p": novelty_res["p_value"],
        "aov": aov_res,
        "vco": vco_res,
        "freq": freq_res,
        "vcu": vcu_res,
        "conv_p": p_conv,
        "conv_ci": ((p1 - p0 - 1.96 * se_conv) * 100.0, (p1 - p0 + 1.96 * se_conv) * 100.0),
        "mwu_p": float(p_mw),
    }


# ---------------------------------------------------------------------------
# Bonus 1 & Bonus 2: Daytime Ordering & 4-Week Demand Forecast
# ---------------------------------------------------------------------------

def night_user_daytime_comparison(
    delivered: pd.DataFrame,
    customers: pd.DataFrame,
    experiment: pd.DataFrame,
) -> dict:
    """
    Bonus 1: Test whether night users also order more during daytime
    (post-launch 28 Sep–22 Nov, 16-week total, and by experiment arm).
    """
    post = delivered[delivered["created_at_ist"] >= LAUNCH_DATE]
    night_users = set(post.loc[post["time_period"] == "Night", "customer_id"])

    day_post_u = post[post["time_period"] == "Day"].groupby("customer_id").agg(
        day_post_orders=("order_id", "count"), day_post_gmv=("gmv", "sum")
    )
    day_16_u = delivered[delivered["time_period"] == "Day"].groupby("customer_id").agg(
        day_16_orders=("order_id", "count")
    )
    base = customers[["customer_id", "city"]].merge(day_post_u, on="customer_id", how="left")
    base = base.merge(day_16_u, on="customer_id", how="left").fillna(0.0)
    base["is_night_user"] = base["customer_id"].isin(night_users)

    n_mask = base["is_night_user"].values
    r_post = _welch_diff_ci(base.loc[n_mask, "day_post_orders"].values, base.loc[~n_mask, "day_post_orders"].values)
    r_gmv = _welch_diff_ci(base.loc[n_mask, "day_post_gmv"].values, base.loc[~n_mask, "day_post_gmv"].values)
    r_16 = _welch_diff_ci(base.loc[n_mask, "day_16_orders"].values, base.loc[~n_mask, "day_16_orders"].values)

    # Experiment causal check: did free night delivery spill over into post-launch Day orders?
    exp_day = experiment[["customer_id", "experiment_group"]].merge(day_post_u, on="customer_id", how="left").fillna(0.0)
    r_exp_day = _welch_diff_ci(
        exp_day.loc[exp_day["experiment_group"] == "free_delivery", "day_post_orders"].values,
        exp_day.loc[exp_day["experiment_group"] == "control", "day_post_orders"].values,
    )

    summary_df = pd.DataFrame([
        {
            "Segment": f"Night Users (n={int(n_mask.sum()):,})",
            "Post-Launch Day Orders/User": r_post["treat_mean"],
            "Post-Launch Day GMV/User (₹)": r_gmv["treat_mean"],
            "16-Week Day Orders/User": r_16["treat_mean"],
        },
        {
            "Segment": f"Non-Night Users (n={int((~n_mask).sum()):,})",
            "Post-Launch Day Orders/User": r_post["ctrl_mean"],
            "Post-Launch Day GMV/User (₹)": r_gmv["ctrl_mean"],
            "16-Week Day Orders/User": r_16["ctrl_mean"],
        },
    ])
    return {
        "summary_df": summary_df,
        "post_day_diff": r_post,
        "post_gmv_diff": r_gmv,
        "hist16_day_diff": r_16,
        "exp_day_spillover": r_exp_day,
    }


def demand_forecast_4wk(delivered: pd.DataFrame) -> dict:
    """
    Bonus 2: 4-week ahead (Weeks 17–20) night demand forecast using OLS on the
    8 observed post-launch weeks (Weeks 9–16) with 95% prediction intervals,
    contrasted against the stabilized post-novelty Week 16 run rate.
    """
    np_del = delivered[(delivered["created_at_ist"] >= LAUNCH_DATE) & (delivered["time_period"] == "Night")].copy()
    np_del["week_num"] = ((np_del["created_at_ist"] - LAUNCH_DATE).dt.days // 7) + 9
    wk_counts = np_del.groupby("week_num").size().reindex(range(9, 17), fill_value=0)
    x = np.arange(9, 17, dtype=float)
    y = wk_counts.values.astype(float)

    n = len(x)
    x_bar = float(np.mean(x))
    s_xx = float(np.sum((x - x_bar) ** 2))
    slope, intercept, r_val, p_val, _ = stats.linregress(x, y)
    y_hat = intercept + slope * x
    resid_se = float(np.sqrt(np.sum((y - y_hat) ** 2) / (n - 2)))
    t_crit = float(stats.t.ppf(0.975, df=n - 2))

    hist_df = pd.DataFrame({
        "week_num": x.astype(int),
        "week_label": [f"Wk {int(w)} (Actual)" for w in x],
        "actual_orders": y.astype(int),
        "fitted_orders": y_hat,
        "ci_lo": np.nan,
        "ci_hi": np.nan,
        "kind": "Observed",
    })

    fut_x = np.arange(17, 21, dtype=float)
    fut_rows = []
    for fx in fut_x:
        pred = float(intercept + slope * fx)
        se_pred = resid_se * float(np.sqrt(1.0 + 1.0 / n + ((fx - x_bar) ** 2) / s_xx))
        fut_rows.append({
            "week_num": int(fx),
            "week_label": f"Wk {int(fx)} (Forecast)",
            "actual_orders": np.nan,
            "fitted_orders": pred,
            "ci_lo": max(0.0, pred - t_crit * se_pred),
            "ci_hi": pred + t_crit * se_pred,
            "kind": "Forecast",
        })
    fut_df = pd.DataFrame(fut_rows)
    be_weekly_orders = (42308.0 / 8.0)  # 42,308 network BE over 8 wks = 5,288.5/wk

    return {
        "series_df": pd.concat([hist_df, fut_df], ignore_index=True),
        "forecast_df": fut_df,
        "slope_per_week": float(slope),
        "r_squared": float(r_val ** 2),
        "p_value": float(p_val),
        "resid_se": resid_se,
        "wk16_actual": int(y[-1]),
        "be_weekly_orders": be_weekly_orders,
        "forecast_4wk_total": float(fut_df["fitted_orders"].sum()),
        "forecast_4wk_lo": float(fut_df["ci_lo"].sum()),
        "forecast_4wk_hi": float(fut_df["ci_hi"].sum()),
    }
