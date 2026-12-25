"""
Validation script — Option A primary methodology + M1-M4 rubric checks.
Run from project root: python validate.py
"""
import sys
from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from src.cleaning import LAUNCH_DATE
from src.data_loader import load_all
from src.metrics import (
    add_contribution,
    break_even_summary,
    business_questions_table,
    city_night_contribution,
    city_period_contribution,
    contribution_summary,
    conversion_diff,
    data_quality_audit,
    demand_forecast_4wk,
    experiment_deep_audit,
    experiment_profitability,
    experiment_summary,
    fixed_cost_reconciliation,
    frequency_lift,
    hour_band_contribution,
    link_refunds_to_orders,
    night_repeat_customers,
    night_store_fixed_cost,
    night_user_daytime_comparison,
    ontime_rate,
    refund_rate,
    refund_rate_reconciliation,
)

# ── 1. Python (src.metrics) validation ────────────────────────────────────────
d = load_all()
contrib = add_contribution(d["delivered"], d["rider_costs"])
contrib_post = contrib[contrib["created_at_ist"] >= LAUNCH_DATE]
fixed_56 = night_store_fixed_cost(d["orders_raw"], d["stores"], mode="operational_56")

summary_16 = contribution_summary(contrib, fixed_56)
summary_post = contribution_summary(contrib_post, fixed_56)
city_56 = city_night_contribution(contrib_post, fixed_56)
city_period = city_period_contribution(contrib_post, fixed_56)
hb_post = hour_band_contribution(contrib_post, fixed_56)
fc_rec = fixed_cost_reconciliation(d["orders_raw"], d["stores"], contrib)
be_56 = break_even_summary(contrib_post, fixed_56)

dq_tbl = data_quality_audit(d["orders_raw"], ROOT / "data" / "raw" / "orders.csv")
q_tbl = business_questions_table(d)

rr_primary = refund_rate(d["delivered"], d["refunds"], mode="original_order", since_launch_only=True)
rr_rec = refund_rate_reconciliation(d["delivered"], d["refunds"])
linked = link_refunds_to_orders(d["delivered"], d["refunds"])

ot_16 = ontime_rate(d["delivered"])
ot_post = ontime_rate(contrib_post)
rep_post = night_repeat_customers(contrib_post)
exp = experiment_summary(d["delivered"], d["experiment"])
exp_p = experiment_profitability(d["delivered"], d["experiment"], d["rider_costs"])
exp_deep = experiment_deep_audit(d["delivered"], d["experiment"], d["customers"], d["rider_costs"])
b1 = night_user_daytime_comparison(d["delivered"], d["customers"], d["experiment"])
b2 = demand_forecast_4wk(d["delivered"])

py_day_16 = summary_16[summary_16["time_period"] == "Day"].iloc[0]
py_day_post = summary_post[summary_post["time_period"] == "Day"].iloc[0]
py_night = summary_post[summary_post["time_period"] == "Night"].iloc[0]
py_rr_d = rr_primary[rr_primary["time_period"] == "Day"].iloc[0]["refund_rate_pct"]
py_rr_n = rr_primary[rr_primary["time_period"] == "Night"].iloc[0]["refund_rate_pct"]
py_ot_d_16 = ot_16[ot_16["time_period"] == "Day"].iloc[0]["on_time_pct"]
py_ot_d_post = ot_post[ot_post["time_period"] == "Day"].iloc[0]["on_time_pct"]
py_ot_n = ot_post[ot_post["time_period"] == "Night"].iloc[0]["on_time_pct"]
fc_57 = fc_rec[fc_rec["mode"] == "post_launch_57"].iloc[0]
fc_113 = fc_rec[fc_rec["mode"] == "all_113"].iloc[0]
rr_leg = rr_rec[(rr_rec["mode"] == "refund_timestamp") & (~rr_rec["since_launch_only"])].iloc[0]

# Q2 Python check (-R orig-order since launch)
del_c = contrib_post.groupby("city")["gmv"].sum()
ref_c = linked[linked["orig_created_at_ist"] >= LAUNCH_DATE].groupby("orig_city")["gmv"].sum()
py_q2_net = del_c.add(ref_c, fill_value=0.0).to_dict()

# ── 2. DuckDB SQL execution check (same file: sql/business_questions.sql) ────
con = duckdb.connect()
sql_text = (ROOT / "sql" / "business_questions.sql").read_text(encoding="utf-8")
con.execute(sql_text)

sql_del = con.execute("SELECT COUNT(*) FROM delivered_orders").fetchone()[0]
sql_night = con.execute("SELECT COUNT(*) FROM delivered_orders WHERE time_period='Night'").fetchone()[0]
sql_post_share = con.execute("""
    SELECT ROUND(100.0 * COUNT(*) FILTER (WHERE time_period='Night') / COUNT(*), 2)
    FROM delivered_orders WHERE created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
""").fetchone()[0]
sql_q2 = dict(con.execute("""
    WITH dp AS (SELECT city, SUM(gmv) AS dg FROM delivered_orders WHERE created_at_ist >= TIMESTAMP '2026-09-28 00:00:00' GROUP BY 1),
         rp AS (SELECT orig_city AS city, SUM(gmv) AS rg FROM refund_orders WHERE orig_created_at_ist >= TIMESTAMP '2026-09-28 00:00:00' GROUP BY 1)
    SELECT dp.city, ROUND(dp.dg + COALESCE(rp.rg, 0), 2) FROM dp LEFT JOIN rp USING(city)
""").fetchall())
sql_aov_post = dict(con.execute("""
    SELECT time_period, ROUND(AVG(gmv), 2) FROM delivered_orders
    WHERE created_at_ist >= TIMESTAMP '2026-09-28 00:00:00' GROUP BY 1
""").fetchall())
sql_ot_post = dict(con.execute("""
    SELECT time_period, ROUND(100.0 * COUNT(*) FILTER (WHERE delivered_minutes <= promised_minutes) / COUNT(*), 2)
    FROM delivered_orders
    WHERE created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
      AND delivered_minutes IS NOT NULL AND promised_minutes IS NOT NULL
    GROUP BY 1
""").fetchall())
sql_nights = con.execute("SELECT calendar_nights FROM night_store_fixed_cost LIMIT 1").fetchone()[0]
sql_fixed = con.execute("SELECT SUM(fixed_night_store_cost) FROM night_store_fixed_cost").fetchone()[0]
sql_cpo_night = con.execute("""
    SELECT ROUND((SUM(contribution_before_store_cost) -
           (SELECT SUM(fixed_night_store_cost) FROM night_store_fixed_cost)) / COUNT(*), 2)
    FROM order_contribution WHERE time_period='Night' AND created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
""").fetchone()[0]
sql_cpo_day_post = con.execute("""
    SELECT ROUND(AVG(contribution_before_store_cost), 2)
    FROM order_contribution WHERE time_period='Day' AND created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
""").fetchone()[0]
sql_cpo_day_16 = con.execute("""
    SELECT ROUND(AVG(contribution_before_store_cost), 2)
    FROM order_contribution WHERE time_period='Day'
""").fetchone()[0]
sql_rep_post = con.execute("""
    WITH c AS (SELECT customer_id, COUNT(*) AS n FROM delivered_orders
               WHERE time_period='Night' AND created_at_ist >= TIMESTAMP '2026-09-28 00:00:00' GROUP BY 1)
    SELECT ROUND(100.0 * COUNT(*) FILTER (WHERE n >= 2) / COUNT(*), 2) FROM c
""").fetchone()[0]
sql_rr_orig = dict(con.execute("""
    WITH d AS (SELECT time_period, SUM(gmv) AS dg FROM delivered_orders WHERE created_at_ist >= TIMESTAMP '2026-09-28 00:00:00' GROUP BY 1),
         r AS (SELECT orig_time_period AS time_period, SUM(ABS(gmv)) AS rg FROM refund_orders WHERE orig_created_at_ist >= TIMESTAMP '2026-09-28 00:00:00' GROUP BY 1)
    SELECT d.time_period, ROUND(100.0 * r.rg / d.dg, 2) FROM d JOIN r USING(time_period)
""").fetchall())
sql_dupes = con.execute("SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM raw_orders").fetchone()[0]
sql_utc = con.execute("SELECT COUNT(*) FILTER (WHERE ENDS_WITH(created_at, 'Z')) FROM raw_orders").fetchone()[0]
sql_exp = con.execute("""
    WITH grp AS (SELECT experiment_group, COUNT(*) AS u FROM raw_experiment GROUP BY 1),
    ne AS (
        SELECT e.experiment_group, COUNT(*) AS n, AVG(d.delivery_fee) AS fee
        FROM delivered_orders d JOIN raw_experiment e ON d.customer_id=e.customer_id
        WHERE d.time_period='Night' AND d.created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
        GROUP BY 1
    )
    SELECT g.experiment_group, CAST(ne.n AS DOUBLE)/g.u, ne.fee
    FROM grp g JOIN ne USING(experiment_group) ORDER BY 1
""").fetchall()
sql_ctrl_avg, sql_ctrl_fee = sql_exp[0][1], sql_exp[0][2]
sql_free_avg, sql_free_fee = sql_exp[1][1], sql_exp[1][2]
sql_lift = round((sql_free_avg - sql_ctrl_avg) / sql_ctrl_avg * 100, 2)

# ── 3. Assertions (Option A + Q1-Q12 SQL Parity + M1/M2/M4 + Bonus) ──────────
checks = [
    # Q1, Q3, Q10, Q11
    ("Q1 Delivered orders (Python == SQL)", len(d["delivered"]), sql_del, 0),
    ("Q1 Delivered orders (316,981)", len(d["delivered"]), 316981, 0),
    ("Night orders (Python == SQL)", int(py_night["delivered_orders"]), sql_night, 0),
    ("Night orders (29,343)", int(py_night["delivered_orders"]), 29343, 0),
    ("Night share % (16 wks)", round(100 * 29343 / 316981, 2), 9.26, 0.01),
    ("Q3 Night share % since launch (Py == SQL)", round(100 * 29343 / len(contrib_post), 2), sql_post_share, 0.01),
    ("Q3 Night share % since launch (16.89%)", sql_post_share, 16.89, 0.01),
    ("Q10 Duplicates removed (SQL == 3,702)", sql_dupes, 3702, 0),
    ("Q11 UTC-stamped raw rows (SQL == 102,224)", sql_utc, 102224, 0),
    # Q2 Net GMV by city since launch
    ("Q2 Bengaluru Net GMV (Py == SQL)", round(py_q2_net["Bengaluru"], 2), sql_q2["Bengaluru"], 0.01),
    ("Q2 Mumbai Net GMV (Py == SQL)", round(py_q2_net["Mumbai"], 2), sql_q2["Mumbai"], 0.01),
    ("Q2 Gurugram Net GMV (Py == SQL)", round(py_q2_net["Gurugram"], 2), sql_q2["Gurugram"], 0.01),
    ("Q2 Hyderabad Net GMV (Py == SQL)", round(py_q2_net["Hyderabad"], 2), sql_q2["Hyderabad"], 0.01),
    # Q4 AOV since launch
    ("Q4 Day AOV since launch (Py == SQL)", round(float(contrib_post.loc[contrib_post["time_period"] == "Day", "gmv"].mean()), 2), sql_aov_post["Day"], 0.01),
    ("Q4 Night AOV since launch (Py == SQL)", round(float(contrib_post.loc[contrib_post["time_period"] == "Night", "gmv"].mean()), 2), sql_aov_post["Night"], 0.01),
    # Q5 On-time since launch + 16-wk Day
    ("Q5 Day on-time % since launch (Py == SQL)", round(py_ot_d_post, 2), sql_ot_post["Day"], 0.01),
    ("Q5 Night on-time % since launch (Py == SQL)", round(py_ot_n, 2), sql_ot_post["Night"], 0.01),
    ("Day on-time % 16-wk hist (66.55%)", round(py_ot_d_16, 2), 66.55, 0.01),
    # Q6, Q7 Fixed costs & Contribution
    ("Primary calendar nights (Python == SQL)", be_56["calendar_nights"], sql_nights, 0),
    ("Primary store-nights (896)", be_56["store_nights"], 896, 0),
    ("Primary night fixed cost (Python == SQL)", be_56["total_fixed_cost"], sql_fixed, 0.01),
    ("Primary night fixed cost (₹20,60,800)", be_56["total_fixed_cost"], 2060800.0, 0.01),
    ("Night var contrib/order (₹48.71)", round(be_56["var_contrib_per_order"], 4), 48.7096, 0.001),
    ("Q6 Day contrib/order post-launch (Py == SQL)", round(py_day_post["contribution_per_order"], 2), sql_cpo_day_post, 0.01),
    ("Q6 Day contrib/order post-launch (₹97.17)", round(py_day_post["contribution_per_order"], 2), 97.17, 0.01),
    ("Day contrib/order 16-wk hist (Py == SQL)", round(py_day_16["contribution_per_order"], 2), sql_cpo_day_16, 0.01),
    ("Day contrib/order 16-wk hist (₹97.33)", round(py_day_16["contribution_per_order"], 2), 97.33, 0.01),
    ("Q6 Night contrib/order 56n (Py == SQL)", round(py_night["contribution_per_order"], 2), sql_cpo_night, 0.01),
    ("Q6 Night contrib/order 56n (−₹21.52)", round(py_night["contribution_per_order"], 2), -21.52, 0.01),
    ("Q7 Worst night city Hyderabad (−₹52.14)", round(float(city_56.iloc[0]["contribution_per_order"]), 2), -52.14, 0.01),
    ("Per-store-night break-even (47.22)", round(be_56["be_orders_per_store_night"], 2), 47.22, 0.01),
    ("Avg orders/store-night 56n (32.75)", round(be_56["current_orders_per_store_night"], 2), 32.75, 0.01),
    ("Network BE orders 56n (42,308)", round(be_56["network_be_orders"], 0), 42308, 1),
    # M2 Hour bands & City-Period checks
    ("M2 Hour bands total == post-launch orders", int(hb_post["orders"].sum()), len(contrib_post), 0),
    ("M2 City-period rows == 8 (4 cities x 2)", len(city_period), 8, 0),
    # Fixed-cost reconciliations
    ("Reconcil 57d fixed cost (₹20,97,600)", fc_57["fixed_cost"], 2097600.0, 0.01),
    ("Reconcil 57d contrib/order (−₹22.78)", round(fc_57["contribution_per_order"], 2), -22.78, 0.01),
    ("Reconcil 113d fixed cost (₹41,58,400)", fc_113["fixed_cost"], 4158400.0, 0.01),
    ("Reconcil 113d contrib/order (−₹93.01)", round(fc_113["contribution_per_order"], 2), -93.01, 0.01),
    # Q8 Repeat rate
    ("Q8 Night repeat rate since launch (Py == SQL)", rep_post["repeat_pct"], sql_rep_post, 0.01),
    ("Q8 Night repeat rate (85.72%)", rep_post["repeat_pct"], 85.72, 0.01),
    # Q9 Refund rate + forensic linkage
    ("Q9 Primary Day refund rate % (Py == SQL)", round(py_rr_d, 2), sql_rr_orig["Day"], 0.01),
    ("Q9 Primary Day refund rate % (1.81%)", round(py_rr_d, 2), 1.81, 0.01),
    ("Q9 Primary Night refund rate % (Py == SQL)", round(py_rr_n, 2), sql_rr_orig["Night"], 0.01),
    ("Q9 Primary Night refund rate % (2.72%)", round(py_rr_n, 2), 2.72, 0.01),
    ("Refunds linked to delivered (10,005)", int(linked["orig_period"].notna().sum()), 10005, 0),
    ("Refund delta_hours min==max==6.0", float(linked["delta_hours"].min()), 6.0, 0.001),
    ("Legacy Day/Night refund rate (1.43% / 7.26%)", round(rr_leg["night_refund_rate_pct"], 2), 7.26, 0.01),
    # M1 & M3 table completeness
    ("M1 data quality audit rows == 6", len(dq_tbl), 6, 0),
    ("M3 business questions rows == 12", len(q_tbl), 12, 0),
    # Q12 & M4 Deep Experiment Checks
    ("Q12 Experiment lift % (Py == SQL)", frequency_lift(exp), sql_lift, 0.01),
    ("Q12 Experiment lift % (14.85%)", frequency_lift(exp), 14.85, 0.01),
    ("Q12 Experiment conv diff pp (0.35)", conversion_diff(exp), 0.35, 0.01),
    ("M4 Night control delivery fee (Py == SQL)", exp_p["control_avg_fee"], sql_ctrl_fee, 0.01),
    ("M4 Night waived fee ₹25/order", exp_p["waived_fee_per_order"], 25.0, 0.01),
    ("M4 SRM p-value (0.3389 >= 0.01)", round(exp_deep["srm_p"], 4), 0.3389, 0.001),
    ("M4 Var contrib/user ctrl ₹40.30", round(exp_deep["vcu"]["ctrl_mean"], 2), 40.30, 0.01),
    ("M4 Var contrib/user free ₹27.82", round(exp_deep["vcu"]["treat_mean"], 2), 27.82, 0.01),
    ("M4 Cluster AOV diff +₹0.99", round(exp_deep["aov"]["diff"], 2), 0.99, 0.02),
    ("M4 Novelty slope diff p < 0.001", 1.0 if exp_deep["novelty_p"] < 1e-10 else 0.0, 1.0, 0.0),
    ("M4 Weekly table has 8 post-launch weeks", len(exp_deep["weekly_df"]), 8, 0),
    # Bonus checks
    ("Bonus 1 daytime comparison rows == 2", len(b1["summary_df"]), 2, 0),
    ("Bonus 2 4-wk forecast rows == 12 (8+4)", len(b2["series_df"]), 12, 0),
]

print("\n=== OPTION A + M1-M4 + Q1-Q12 PARITY VALIDATION ===")
print(f"{'Check':<46} {'Got':>12} {'Expected':>12} {'OK?':>5}")
print("-" * 79)
all_ok = True
for name, got, expected, tol in checks:
    ok = abs(float(got) - float(expected)) <= tol
    if not ok:
        all_ok = False
    print(f"{name:<46} {str(got):>12} {str(expected):>12} {'OK' if ok else 'FAIL':>5}")

print("\n=== M2 HOUR BAND BREAKDOWN (POST-LAUNCH 28 SEP–22 NOV 2026) ===")
print(hb_post[["hour_band", "orders", "aov", "var_contrib_per_order", "fixed_cost", "net_contrib_per_order"]].round(2).to_string(index=False))

print("\n=== M4 EXPERIMENT EFFECTS (95% CIs & CLUSTERED SEs) ===")
print(exp_deep["effects_df"][["Metric", "Control", "Free Delivery", "Diff (Treat − Ctrl)", "95% CI", "p-value", "Significant?"]].to_string(index=False))

print()
if all_ok:
    print(f"ALL {len(checks)} CHECKS PASSED.")
else:
    print("SOME CHECKS FAILED — investigate before proceeding.")
    sys.exit(1)
