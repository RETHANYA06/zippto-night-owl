"""
Data cleaning for Zippto Night Owl.

Timestamp rules
---------------
- app records have no Z suffix → already IST, parse as-is.
- legacy_pos records end with Z → UTC, convert to IST.

Deduplication
-------------
- Keep one row per order_id, preferring app over legacy_pos.

Exclusions
----------
- Remove is_test == True rows before any analysis.
"""

import pandas as pd

CITY_MAP = {
    "bengaluru": "Bengaluru",
    "bengaluru ": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyderabad ": "Hyderabad",
    "hyd": "Hyderabad",
}

IST = "Asia/Kolkata"
LAUNCH_DATE = pd.Timestamp("2026-09-28", tz=IST)


def _parse_timestamps(df: pd.DataFrame) -> pd.Series:
    """Return a tz-aware IST Series from mixed UTC/IST created_at strings."""
    raw = df["created_at"].astype(str)

    # UTC rows (legacy_pos): end with Z
    utc_mask = raw.str.endswith("Z")

    utc_ts = pd.to_datetime(
        raw.where(utc_mask), utc=True, errors="coerce"
    ).dt.tz_convert(IST)

    ist_ts = pd.to_datetime(
        raw.where(~utc_mask), errors="coerce"
    ).dt.tz_localize(IST, ambiguous="NaT", nonexistent="NaT")

    return utc_ts.combine_first(ist_ts)


def clean_orders(df: pd.DataFrame) -> pd.DataFrame:
    """
    Apply full cleaning pipeline and return a deduplicated,
    IST-timestamped DataFrame with numeric columns cast.
    """
    df = df.copy()

    # Normalise city
    df["city"] = df["city"].astype(str).str.strip().str.lower().map(CITY_MAP)

    # Parse timestamps → IST
    df["created_at_ist"] = _parse_timestamps(df)
    df["hour"] = df["created_at_ist"].dt.hour

    # Cast numerics
    for col in ("gmv", "discount", "delivery_fee",
                "promised_minutes", "delivered_minutes"):
        df[col] = pd.to_numeric(df[col], errors="coerce")

    # Cast is_test
    df["is_test"] = df["is_test"].astype(str).str.lower().eq("true")

    # Deduplicate: prefer app over legacy_pos
    df["_src_rank"] = df["source_system"].map({"app": 0, "legacy_pos": 1}).fillna(2)
    df = (
        df.sort_values("_src_rank")
        .drop_duplicates(subset="order_id", keep="first")
        .drop(columns="_src_rank")
        .reset_index(drop=True)
    )

    return df


def add_time_period(df: pd.DataFrame) -> pd.DataFrame:
    """Add time_period column: Night = 00:00–03:59 IST, else Day."""
    df = df.copy()
    df["time_period"] = df["hour"].apply(
        lambda h: "Night" if 0 <= h <= 3 else "Day"
    )
    return df


def get_delivered(df: pd.DataFrame) -> pd.DataFrame:
    """Return non-test DELIVERED orders with time_period column."""
    mask = (~df["is_test"]) & (df["status"] == "DELIVERED")
    return add_time_period(df[mask].copy())


def get_refunds(df: pd.DataFrame) -> pd.DataFrame:
    """Return non-test REFUNDED orders with time_period column."""
    mask = (~df["is_test"]) & (df["status"] == "REFUNDED")
    return add_time_period(df[mask].copy())


def since_launch(df: pd.DataFrame) -> pd.DataFrame:
    """Filter to orders on or after the night-delivery launch date."""
    return df[df["created_at_ist"] >= LAUNCH_DATE].copy()
