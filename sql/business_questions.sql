-- ============================================================
-- ZIPPTO NIGHT OWL: BUSINESS QUESTIONS (OPTION A — PRIMARY)
-- SQL analysis using DuckDB
-- Run from the project root directory.
--
-- Primary methodology:
--   1. Night fixed costs: 56 operational post-launch nights
--      (28 Sep – 22 Nov 2026 IST). Excludes 56 pre-launch nights
--      (zero night orders) and excludes 23 Nov 2026 (zero delivered,
--      cancelled, or test orders; 36 +6h refund spillover rows only).
--   2. Refund rate: Original-order timestamp attribution via `-R`
--      order_id linkage to the parent delivered order.
-- Reconciliation queries also report:
--   - 57-date post-launch fixed-cost scenario
--   - 113-date legacy fixed-cost scenario
--   - Refund-record timestamp methodology (1.43% Day vs 7.26% Night)
-- ============================================================

-- 1. Load source datasets

CREATE OR REPLACE VIEW raw_orders AS
SELECT *
FROM read_csv_auto('data/raw/orders.csv', all_varchar = true);

CREATE OR REPLACE VIEW raw_customers AS
SELECT *
FROM read_csv_auto('data/raw/customers.csv', all_varchar = true);

CREATE OR REPLACE VIEW raw_stores AS
SELECT *
FROM read_csv_auto('data/raw/stores.csv', all_varchar = true);

CREATE OR REPLACE VIEW raw_riders AS
SELECT *
FROM read_csv_auto('data/raw/riders.csv', all_varchar = true);

CREATE OR REPLACE VIEW raw_experiment AS
SELECT *
FROM read_csv_auto('data/raw/experiment_assignment.csv', all_varchar = true);

CREATE OR REPLACE VIEW raw_rider_cost AS
SELECT *
FROM read_csv_auto('data/raw/cost_rider_by_hour.csv', all_varchar = true);

-- 2. Inspect raw dataset

SELECT
    COUNT(*) AS total_rows,
    COUNT(DISTINCT order_id) AS unique_order_ids,
    COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_order_rows
FROM raw_orders;

-- 3. Inspect source timestamp formats

SELECT
    source_system,
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (WHERE ends_with(created_at, 'Z')) AS utc_suffix_rows
FROM raw_orders
GROUP BY source_system
ORDER BY source_system;

-- ============================================================
-- 4. DATA CLEANING AND STANDARDISATION
-- ============================================================

CREATE OR REPLACE VIEW cleaned_orders AS

WITH prepared AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY
                CASE
                    WHEN source_system = 'app' THEN 1
                    ELSE 2
                END
        ) AS row_num,

        CASE
            WHEN LOWER(TRIM(city)) IN ('bengaluru', 'bangalore', 'blr')
                THEN 'Bengaluru'
            WHEN LOWER(TRIM(city)) IN ('mumbai', 'bombay')
                THEN 'Mumbai'
            WHEN LOWER(TRIM(city)) IN ('gurugram', 'gurgaon')
                THEN 'Gurugram'
            WHEN LOWER(TRIM(city)) IN ('hyderabad', 'hyd')
                THEN 'Hyderabad'
            ELSE TRIM(city)
        END AS normalized_city,

        CASE
            WHEN ENDS_WITH(created_at, 'Z')
                THEN CAST(
                    CAST(created_at AS TIMESTAMPTZ)
                    AT TIME ZONE 'Asia/Kolkata'
                    AS TIMESTAMP
                )
            ELSE CAST(created_at AS TIMESTAMP)
        END AS created_at_ist

    FROM raw_orders
),

deduplicated AS (
    SELECT *
    FROM prepared
    WHERE row_num = 1
)

SELECT
    order_id,
    customer_id,
    store_id,
    rider_id,
    normalized_city AS city,
    created_at_ist,
    source_system,
    status,
    CAST(gmv AS DOUBLE) AS gmv,
    CAST(discount AS DOUBLE) AS discount,
    CAST(delivery_fee AS DOUBLE) AS delivery_fee,
    promo_code,
    CAST(promised_minutes AS DOUBLE) AS promised_minutes,
    CAST(delivered_minutes AS DOUBLE) AS delivered_minutes,
    CAST(is_test AS BOOLEAN) AS is_test

FROM deduplicated;


-- ============================================================
-- 5. VALIDATE CLEANING
-- ============================================================

SELECT
    COUNT(*) AS cleaned_rows,
    COUNT(DISTINCT order_id) AS unique_orders,
    COUNT(*) FILTER (WHERE is_test) AS test_orders,
    COUNT(*) FILTER (WHERE created_at_ist IS NULL) AS missing_timestamps
FROM cleaned_orders;


-- ============================================================
-- 6. ANALYSIS DATASET
-- ============================================================

CREATE OR REPLACE VIEW analysis_orders AS
SELECT *
FROM cleaned_orders
WHERE is_test = FALSE;


-- Delivered orders
CREATE OR REPLACE VIEW delivered_orders AS
SELECT
    *,
    EXTRACT(HOUR FROM created_at_ist) AS hour_ist,
    CASE
        WHEN EXTRACT(HOUR FROM created_at_ist) BETWEEN 0 AND 3
            THEN 'Night'
        ELSE 'Day'
    END AS time_period
FROM analysis_orders
WHERE status = 'DELIVERED';


-- Refund orders (linked back to parent delivered order via -R suffix)
CREATE OR REPLACE VIEW refund_orders AS
SELECT
    r.*,
    REGEXP_REPLACE(r.order_id, '-R$', '') AS base_order_id,
    EXTRACT(HOUR FROM r.created_at_ist) AS refund_hour_ist,
    CASE
        WHEN EXTRACT(HOUR FROM r.created_at_ist) BETWEEN 0 AND 3
            THEN 'Night'
        ELSE 'Day'
    END AS refund_time_period,
    d.created_at_ist AS orig_created_at_ist,
    d.time_period AS orig_time_period,
    d.city AS orig_city,
    DATE_DIFF('second', d.created_at_ist, r.created_at_ist) / 3600.0 AS delta_hours
FROM analysis_orders r
LEFT JOIN delivered_orders d
    ON REGEXP_REPLACE(r.order_id, '-R$', '') = d.order_id
WHERE r.status = 'REFUNDED';


-- Cancelled orders
CREATE OR REPLACE VIEW cancelled_orders AS
SELECT *
FROM analysis_orders
WHERE status = 'CANCELLED';


-- ============================================================
-- BUSINESS QUESTION 1: TOTAL DELIVERED ORDERS (ALL 16 WEEKS)
-- ============================================================

SELECT COUNT(*) AS total_delivered_orders
FROM delivered_orders;


-- ============================================================
-- BUSINESS QUESTION 2: NET GMV BY CITY SINCE LAUNCH (>= 28 SEP 2026)
-- Net GMV = Delivered GMV (>= launch) + Negative Refund GMV (linked via -R
-- to parent delivered orders >= launch). Cancelled orders excluded.
-- Also includes row-timestamp since-launch & 16-week historical figures.
-- ============================================================

-- Primary (Option A: refunds attributed to parent order >= 2026-09-28)
WITH del_post AS (
    SELECT city, SUM(gmv) AS delivered_gmv
    FROM delivered_orders
    WHERE created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
    GROUP BY city
),
ref_post AS (
    SELECT orig_city AS city, SUM(gmv) AS refunded_gmv
    FROM refund_orders
    WHERE orig_created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
    GROUP BY orig_city
)
SELECT
    ROW_NUMBER() OVER (ORDER BY (d.delivered_gmv + COALESCE(r.refunded_gmv, 0)) DESC) AS rank,
    d.city,
    ROUND(d.delivered_gmv + COALESCE(r.refunded_gmv, 0), 2) AS net_gmv,
    ROUND(d.delivered_gmv, 2) AS delivered_gmv,
    ROUND(COALESCE(r.refunded_gmv, 0), 2) AS refunded_gmv
FROM del_post d
LEFT JOIN ref_post r USING (city)
ORDER BY net_gmv DESC;

-- Secondary reconciliation: row-timestamp >= 2026-09-28 & Historical 16-week Net GMV
SELECT
    'Since Launch (Row Timestamp)' AS window_label,
    city,
    ROUND(SUM(gmv), 2) AS net_gmv,
    ROUND(SUM(gmv) FILTER (WHERE status = 'DELIVERED'), 2) AS delivered_gmv,
    ROUND(SUM(gmv) FILTER (WHERE status = 'REFUNDED'), 2) AS refunded_gmv
FROM analysis_orders
WHERE status IN ('DELIVERED', 'REFUNDED')
  AND created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
GROUP BY city
UNION ALL
SELECT
    'Historical All 16 Weeks' AS window_label,
    city,
    ROUND(SUM(gmv), 2) AS net_gmv,
    ROUND(SUM(gmv) FILTER (WHERE status = 'DELIVERED'), 2) AS delivered_gmv,
    ROUND(SUM(gmv) FILTER (WHERE status = 'REFUNDED'), 2) AS refunded_gmv
FROM analysis_orders
WHERE status IN ('DELIVERED', 'REFUNDED')
GROUP BY city
ORDER BY window_label, net_gmv DESC;


-- ============================================================
-- BUSINESS QUESTION 3: NIGHT ORDER SHARE
-- Night = 00:00 to 03:59 IST
-- Shows both full 16-week share (9.26%) and since-launch share (16.89%).
-- ============================================================

SELECT
    'All 16 Weeks' AS window_label,
    COUNT(*) AS total_delivered_orders,
    COUNT(*) FILTER (WHERE time_period = 'Night') AS night_orders,
    ROUND(100.0 * COUNT(*) FILTER (WHERE time_period = 'Night') / COUNT(*), 2) AS night_order_share_pct
FROM delivered_orders
UNION ALL
SELECT
    'Since Launch (>= 2026-09-28)' AS window_label,
    COUNT(*),
    COUNT(*) FILTER (WHERE time_period = 'Night'),
    ROUND(100.0 * COUNT(*) FILTER (WHERE time_period = 'Night') / COUNT(*), 2)
FROM delivered_orders
WHERE created_at_ist >= TIMESTAMP '2026-09-28 00:00:00';


-- ============================================================
-- BUSINESS QUESTION 4: AVERAGE ORDER VALUE SINCE LAUNCH (>= 28 SEP 2026)
-- ============================================================

SELECT
    'Since Launch (>= 2026-09-28)' AS window_label,
    time_period,
    COUNT(*) AS delivered_orders,
    ROUND(AVG(gmv), 2) AS average_order_value
FROM delivered_orders
WHERE created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
GROUP BY time_period
UNION ALL
SELECT
    'Historical All 16 Weeks' AS window_label,
    time_period,
    COUNT(*) AS delivered_orders,
    ROUND(AVG(gmv), 2) AS average_order_value
FROM delivered_orders
GROUP BY time_period
ORDER BY window_label DESC, time_period;


-- ============================================================
-- BUSINESS QUESTION 5: ON-TIME DELIVERY RATE SINCE LAUNCH (>= 28 SEP 2026)
-- ============================================================

SELECT
    'Since Launch (>= 2026-09-28)' AS window_label,
    time_period,
    COUNT(*) AS eligible_orders,
    COUNT(*) FILTER (WHERE delivered_minutes <= promised_minutes) AS on_time_orders,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE delivered_minutes <= promised_minutes) / COUNT(*),
        2
    ) AS on_time_percentage
FROM delivered_orders
WHERE created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
  AND delivered_minutes IS NOT NULL
  AND promised_minutes IS NOT NULL
GROUP BY time_period
UNION ALL
SELECT
    'Historical All 16 Weeks' AS window_label,
    time_period,
    COUNT(*) AS eligible_orders,
    COUNT(*) FILTER (WHERE delivered_minutes <= promised_minutes) AS on_time_orders,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE delivered_minutes <= promised_minutes) / COUNT(*),
        2
    ) AS on_time_percentage
FROM delivered_orders
WHERE delivered_minutes IS NOT NULL
  AND promised_minutes IS NOT NULL
GROUP BY time_period
ORDER BY window_label DESC, time_period;


-- ============================================================
-- BUSINESS QUESTION 6: CONTRIBUTION MARGIN BY DAY / NIGHT
-- PRIMARY: 56 operational post-launch nights (28 Sep – 22 Nov 2026 IST)
-- ============================================================

CREATE OR REPLACE VIEW rider_costs AS
SELECT
    CAST(hour AS INTEGER) AS hour,
    CAST(rider_cost_per_order AS DOUBLE) AS rider_cost_per_order
FROM raw_rider_cost;


CREATE OR REPLACE VIEW order_contribution AS
SELECT
    d.*,
    r.rider_cost_per_order,
    0.22 * (d.gmv - d.discount) + d.delivery_fee AS net_revenue,
    r.rider_cost_per_order AS rider_cost,
    7.0 AS packaging_cost,
    (
        0.22 * (d.gmv - d.discount)
        + d.delivery_fee
        - r.rider_cost_per_order
        - 7.0
    ) AS contribution_before_store_cost
FROM delivered_orders d
LEFT JOIN rider_costs r
    ON d.hour_ist = r.hour;


-- PRIMARY fixed night-store costs (56 operational post-launch nights: 28 Sep – 22 Nov 2026)
CREATE OR REPLACE VIEW night_store_fixed_cost AS
WITH calendar AS (
    SELECT
        COUNT(DISTINCT CAST(created_at_ist AS DATE)) AS calendar_nights
    FROM delivered_orders
    WHERE created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
),
night_stores AS (
    SELECT
        city,
        COUNT(*) AS night_enabled_stores
    FROM raw_stores
    WHERE LOWER(CAST(night_enabled AS VARCHAR)) = 'true'
    GROUP BY city
)
SELECT
    s.city,
    s.night_enabled_stores,
    c.calendar_nights,
    s.night_enabled_stores * c.calendar_nights AS store_nights,
    s.night_enabled_stores * c.calendar_nights * 2300.0 AS fixed_night_store_cost
FROM night_stores s
CROSS JOIN calendar c;


-- Primary Day vs Night contribution margin (SINCE LAUNCH: 28 Sep – 22 Nov 2026, apples-to-apples)
SELECT
    'Since Launch (56 Days/Nights — Primary)' AS window_label,
    time_period,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(net_revenue), 2) AS net_revenue,
    ROUND(SUM(rider_cost), 2) AS rider_cost,
    ROUND(SUM(packaging_cost), 2) AS packaging_cost,
    ROUND(SUM(contribution_before_store_cost), 2) AS contribution_before_store_cost,
    ROUND(
        CASE
            WHEN time_period = 'Night'
            THEN (SELECT SUM(fixed_night_store_cost) FROM night_store_fixed_cost)
            ELSE 0
        END,
        2
    ) AS night_store_cost,
    ROUND(
        SUM(contribution_before_store_cost)
        - CASE
            WHEN time_period = 'Night'
            THEN (SELECT SUM(fixed_night_store_cost) FROM night_store_fixed_cost)
            ELSE 0
          END,
        2
    ) AS total_contribution,
    ROUND(
        (
            SUM(contribution_before_store_cost)
            - CASE
                WHEN time_period = 'Night'
                THEN (SELECT SUM(fixed_night_store_cost) FROM night_store_fixed_cost)
                ELSE 0
              END
        ) / COUNT(*),
        2
    ) AS contribution_per_order
FROM order_contribution
WHERE created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
GROUP BY time_period
UNION ALL
SELECT
    'Historical All 16 Weeks (Day Context)' AS window_label,
    time_period,
    COUNT(*),
    ROUND(SUM(net_revenue), 2),
    ROUND(SUM(rider_cost), 2),
    ROUND(SUM(packaging_cost), 2),
    ROUND(SUM(contribution_before_store_cost), 2),
    0.0 AS night_store_cost,
    ROUND(SUM(contribution_before_store_cost), 2),
    ROUND(AVG(contribution_before_store_cost), 2)
FROM order_contribution
WHERE time_period = 'Day'
GROUP BY time_period
ORDER BY window_label DESC, time_period;


-- M2 Hour-Band Contribution Breakdown (Since Launch: 28 Sep – 22 Nov 2026)
SELECT
    CASE
        WHEN hour_ist BETWEEN 0 AND 3 THEN '00-03 Night (Rs 58 rider)'
        WHEN hour_ist BETWEEN 4 AND 5 THEN '04-05 Early AM (Rs 42 rider)'
        WHEN hour_ist BETWEEN 6 AND 21 THEN '06-21 Daytime (Rs 34 rider)'
        ELSE '22-23 Late Evening (Rs 42 rider)'
    END AS hour_band,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(net_revenue), 2) AS net_revenue,
    ROUND(SUM(rider_cost), 2) AS rider_cost,
    ROUND(SUM(packaging_cost), 2) AS packaging_cost,
    ROUND(AVG(contribution_before_store_cost), 2) AS var_contrib_per_order,
    ROUND(CASE WHEN MIN(hour_ist) BETWEEN 0 AND 3
               THEN (SELECT SUM(fixed_night_store_cost) FROM night_store_fixed_cost)
               ELSE 0 END, 2) AS fixed_store_cost,
    ROUND((SUM(contribution_before_store_cost) -
           CASE WHEN MIN(hour_ist) BETWEEN 0 AND 3
                THEN (SELECT SUM(fixed_night_store_cost) FROM night_store_fixed_cost)
                ELSE 0 END) / COUNT(*), 2) AS net_contrib_per_order
FROM order_contribution
WHERE created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
GROUP BY 1
ORDER BY 1;


-- Fixed-cost reconciliation: 56 operational nights vs 57 post-launch dates vs 113 legacy dates
WITH night_base AS (
    SELECT
        COUNT(*) AS night_orders,
        SUM(contribution_before_store_cost) AS var_total,
        AVG(contribution_before_store_cost) AS var_per_order
    FROM order_contribution
    WHERE time_period = 'Night'
),
scenarios AS (
    SELECT 'operational_56' AS mode,
           (SELECT COUNT(DISTINCT CAST(created_at_ist AS DATE))
            FROM delivered_orders
            WHERE created_at_ist >= TIMESTAMP '2026-09-28 00:00:00') AS calendar_nights
    UNION ALL
    SELECT 'post_launch_57',
           (SELECT COUNT(DISTINCT CAST(created_at_ist AS DATE))
            FROM analysis_orders
            WHERE created_at_ist >= TIMESTAMP '2026-09-28 00:00:00')
    UNION ALL
    SELECT 'all_113',
           (SELECT COUNT(DISTINCT CAST(created_at_ist AS DATE))
            FROM cleaned_orders)
),
stores_cnt AS (
    SELECT COUNT(*) AS night_stores
    FROM raw_stores
    WHERE LOWER(CAST(night_enabled AS VARCHAR)) = 'true'
)
SELECT
    sc.mode,
    sc.calendar_nights,
    st.night_stores * sc.calendar_nights AS store_nights,
    ROUND(st.night_stores * sc.calendar_nights * 2300.0, 2) AS fixed_cost,
    ROUND(nb.var_total - st.night_stores * sc.calendar_nights * 2300.0, 2) AS total_contribution,
    ROUND((nb.var_total - st.night_stores * sc.calendar_nights * 2300.0) / nb.night_orders, 2) AS contrib_per_order,
    ROUND(CAST(nb.night_orders AS DOUBLE) / (st.night_stores * sc.calendar_nights), 2) AS avg_orders_per_store_night,
    ROUND(2300.0 / nb.var_per_order, 2) AS be_orders_per_store_night,
    ROUND((st.night_stores * sc.calendar_nights * 2300.0) / nb.var_per_order, 0) AS network_be_orders
FROM scenarios sc
CROSS JOIN stores_cnt st
CROSS JOIN night_base nb;


-- ============================================================
-- BUSINESS QUESTION 7: NIGHT PROFITABILITY BY CITY (PRIMARY: 56 NIGHTS)
-- ============================================================

SELECT
    o.city,
    COUNT(*) AS night_orders,
    ROUND(SUM(o.net_revenue), 2) AS net_revenue,
    ROUND(SUM(o.rider_cost), 2) AS rider_cost,
    ROUND(SUM(o.packaging_cost), 2) AS packaging_cost,
    ROUND(SUM(o.contribution_before_store_cost), 2) AS contribution_before_store_cost,
    ROUND(f.fixed_night_store_cost, 2) AS fixed_store_cost,
    ROUND(SUM(o.contribution_before_store_cost) - f.fixed_night_store_cost, 2) AS total_contribution,
    ROUND((SUM(o.contribution_before_store_cost) - f.fixed_night_store_cost) / COUNT(*), 2) AS contribution_per_order,
    ROUND(CAST(COUNT(*) AS DOUBLE) / f.store_nights, 2) AS avg_orders_per_store_night
FROM order_contribution o
JOIN night_store_fixed_cost f
    ON o.city = f.city
WHERE o.time_period = 'Night'
GROUP BY
    o.city,
    f.fixed_night_store_cost,
    f.store_nights
ORDER BY contribution_per_order ASC;


-- ============================================================
-- BUSINESS QUESTION 8: NIGHT REPEAT CUSTOMERS (SINCE LAUNCH >= 28 SEP 2026)
-- ============================================================

WITH customer_night_orders AS (
    SELECT
        customer_id,
        COUNT(*) AS night_orders
    FROM delivered_orders
    WHERE time_period = 'Night'
      AND created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS night_customers,
    COUNT(*) FILTER (WHERE night_orders = 1) AS one_time_customers,
    COUNT(*) FILTER (WHERE night_orders >= 2) AS repeat_customers,
    ROUND(100.0 * COUNT(*) FILTER (WHERE night_orders >= 2) / COUNT(*), 2) AS repeat_customer_percentage,
    ROUND(AVG(night_orders), 2) AS average_night_orders_per_customer
FROM customer_night_orders;


-- ============================================================
-- BUSINESS QUESTION 9: REFUND RATE BY DAY / NIGHT
-- PRIMARY: Original-order timestamp via `-R` order_id linkage
-- (Since Launch >= 2026-09-28; Day=1.81%, Night=2.72%, Ratio=1.50x)
-- ============================================================

WITH del_all AS (
    SELECT time_period, SUM(gmv) AS delivered_gmv
    FROM delivered_orders
    GROUP BY 1
),
del_post AS (
    SELECT time_period, SUM(gmv) AS delivered_gmv
    FROM delivered_orders
    WHERE created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
    GROUP BY 1
),
ref_orig_all AS (
    SELECT orig_time_period AS time_period, COUNT(*) AS refund_orders, SUM(ABS(gmv)) AS refund_gmv
    FROM refund_orders
    GROUP BY 1
),
ref_orig_post AS (
    SELECT orig_time_period AS time_period, COUNT(*) AS refund_orders, SUM(ABS(gmv)) AS refund_gmv
    FROM refund_orders
    WHERE orig_created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
    GROUP BY 1
),
ref_ts_all AS (
    SELECT refund_time_period AS time_period, COUNT(*) AS refund_orders, SUM(ABS(gmv)) AS refund_gmv
    FROM refund_orders
    GROUP BY 1
)
SELECT 'original_order_since_launch (primary)' AS method,
       d.time_period, r.refund_orders, ROUND(r.refund_gmv, 2) AS refund_gmv,
       ROUND(d.delivered_gmv, 2) AS delivered_gmv,
       ROUND(100.0 * r.refund_gmv / d.delivered_gmv, 2) AS refund_rate_pct
FROM del_post d JOIN ref_orig_post r USING (time_period)
UNION ALL
SELECT 'original_order_all_16_wks',
       d.time_period, r.refund_orders, ROUND(r.refund_gmv, 2),
       ROUND(d.delivered_gmv, 2),
       ROUND(100.0 * r.refund_gmv / d.delivered_gmv, 2)
FROM del_all d JOIN ref_orig_all r USING (time_period)
UNION ALL
SELECT 'refund_record_ts_all_16_wks (legacy)',
       d.time_period, r.refund_orders, ROUND(r.refund_gmv, 2),
       ROUND(d.delivered_gmv, 2),
       ROUND(100.0 * r.refund_gmv / d.delivered_gmv, 2)
FROM del_all d JOIN ref_ts_all r USING (time_period)
ORDER BY method, time_period;


-- Forensic check: prove exact +6.0h refund timestamp lag
SELECT
    COUNT(*) AS total_refund_rows,
    COUNT(orig_created_at_ist) AS matched_to_delivered,
    MIN(delta_hours) AS min_delta_hours,
    MAX(delta_hours) AS max_delta_hours,
    COUNT(*) FILTER (WHERE refund_time_period = 'Night' AND orig_time_period = 'Day') AS night_ts_linked_to_day,
    COUNT(*) FILTER (WHERE refund_time_period = 'Night' AND created_at_ist < TIMESTAMP '2026-09-28 00:00:00') AS night_ts_pre_launch,
    COUNT(*) FILTER (WHERE refund_time_period = 'Day' AND orig_time_period = 'Night') AS day_ts_linked_to_night
FROM refund_orders;


-- ============================================================
-- BUSINESS QUESTION 10: DUPLICATE ORDER ROWS REMOVED
-- ============================================================

SELECT
    COUNT(*) AS raw_rows,
    COUNT(DISTINCT order_id) AS unique_order_ids,
    COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_order_rows_removed
FROM raw_orders;


-- ============================================================
-- BUSINESS QUESTION 11: UTC-STAMPED RAW ROWS
-- ============================================================

SELECT
    COUNT(*) FILTER (WHERE ENDS_WITH(created_at, 'Z')) AS utc_stamped_rows
FROM raw_orders;


-- ============================================================
-- BUSINESS QUESTION 12: FREE-DELIVERY EXPERIMENT (SINCE LAUNCH)
-- Night control delivery fee = ₹25.00; free_delivery = ₹0.00 (₹25 waived)
-- ============================================================

WITH grp AS (
    SELECT experiment_group, COUNT(*) AS assigned_users
    FROM raw_experiment
    GROUP BY 1
),
night_exp AS (
    SELECT
        e.experiment_group,
        COUNT(*) AS night_orders,
        COUNT(DISTINCT d.customer_id) AS users_with_night_orders,
        AVG(d.delivery_fee) AS avg_delivery_fee,
        AVG(d.gmv) AS avg_gmv,
        SUM(0.22 * (d.gmv - d.discount) + d.delivery_fee - r.rider_cost_per_order - 7.0) AS total_var_contrib
    FROM delivered_orders d
    JOIN raw_experiment e
        ON d.customer_id = e.customer_id
    LEFT JOIN rider_costs r
        ON d.hour_ist = r.hour
    WHERE d.time_period = 'Night'
      AND d.created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
    GROUP BY 1
),
summary AS (
    SELECT
        g.experiment_group,
        g.assigned_users,
        n.night_orders,
        n.users_with_night_orders,
        g.assigned_users - n.users_with_night_orders AS zero_order_users,
        CAST(n.night_orders AS DOUBLE) / g.assigned_users AS avg_orders_raw,
        100.0 * n.users_with_night_orders / g.assigned_users AS conv_pct_raw,
        n.avg_delivery_fee,
        n.avg_gmv,
        n.total_var_contrib / g.assigned_users AS var_contrib_per_user,
        n.total_var_contrib / n.night_orders AS var_contrib_per_order
    FROM grp g
    JOIN night_exp n USING (experiment_group)
)
SELECT
    experiment_group,
    assigned_users,
    night_orders,
    users_with_night_orders,
    zero_order_users,
    ROUND(avg_orders_raw, 4) AS avg_night_orders_per_user,
    ROUND(conv_pct_raw, 2) AS conversion_pct,
    ROUND(avg_delivery_fee, 2) AS avg_delivery_fee_inr,
    ROUND(avg_gmv, 2) AS avg_gmv_inr,
    ROUND(var_contrib_per_user, 2) AS var_contrib_per_assigned_user,
    ROUND(var_contrib_per_order, 2) AS var_contrib_per_order,
    ROUND(
        100.0 * (
            (SELECT avg_orders_raw FROM summary WHERE experiment_group = 'free_delivery')
            - (SELECT avg_orders_raw FROM summary WHERE experiment_group = 'control')
        ) / (SELECT avg_orders_raw FROM summary WHERE experiment_group = 'control'),
        2
    ) AS frequency_lift_pct
FROM summary
ORDER BY 1;
