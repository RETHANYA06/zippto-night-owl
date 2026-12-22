"""
Loads all raw data files and returns cleaned DataFrames.
All paths are resolved relative to the project root.
"""

import json
from pathlib import Path

import pandas as pd

from src.cleaning import clean_orders, get_delivered, get_refunds

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"


def _raw(name: str, **kwargs) -> pd.DataFrame:
    return pd.read_csv(RAW / name, dtype=str, **kwargs)


def load_all():
    """
    Returns a dict with keys:
        orders_raw, delivered, refunds,
        stores, riders, customers,
        experiment, rider_costs, cost_sheet
    """
    orders_raw = clean_orders(_raw("orders.csv"))
    delivered = get_delivered(orders_raw)
    refunds = get_refunds(orders_raw)

    stores = _raw("stores.csv")
    stores["night_enabled"] = stores["night_enabled"].str.lower().eq("true")

    riders = _raw("riders.csv")
    customers = _raw("customers.csv")

    experiment = _raw("experiment_assignment.csv")

    rider_costs = _raw("cost_rider_by_hour.csv")
    rider_costs["hour"] = pd.to_numeric(rider_costs["hour"], errors="coerce").astype("Int64")
    rider_costs["rider_cost_per_order"] = pd.to_numeric(
        rider_costs["rider_cost_per_order"], errors="coerce"
    )

    with open(RAW / "cost_sheet.json") as f:
        cost_sheet = json.load(f)

    return dict(
        orders_raw=orders_raw,
        delivered=delivered,
        refunds=refunds,
        stores=stores,
        riders=riders,
        customers=customers,
        experiment=experiment,
        rider_costs=rider_costs,
        cost_sheet=cost_sheet,
    )
