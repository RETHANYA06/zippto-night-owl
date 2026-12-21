
-- ============================================================
-- ZIPPTO NIGHT OWL: BUSINESS QUESTIONS
-- SQL analysis using DuckDB
-- Run commands from the project root directory.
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


-- Refund orders

CREATE OR REPLACE VIEW refund_orders AS
SELECT *
FROM analysis_orders
WHERE status = 'REFUNDED';


-- Cancelled orders

CREATE OR REPLACE VIEW cancelled_orders AS
SELECT *
FROM analysis_orders
WHERE status = 'CANCELLED';


-- ============================================================
-- BUSINESS QUESTION 1: TOTAL DELIVERED ORDERS
-- ============================================================

SELECT COUNT(*) AS total_delivered_orders
FROM delivered_orders;


-- ============================================================
-- BUSINESS QUESTION 2: NET GMV BY CITY
-- Net GMV = Delivered GMV + Negative Refund GMV
-- Cancelled orders excluded.
-- ============================================================

SELECT
    city,
    ROUND(SUM(gmv), 2) AS net_gmv,
    ROUND(SUM(gmv) FILTER (WHERE status = 'DELIVERED'), 2)
        AS delivered_gmv,
    ROUND(SUM(gmv) FILTER (WHERE status = 'REFUNDED'), 2)
        AS refunded_gmv
FROM analysis_orders
WHERE status IN ('DELIVERED', 'REFUNDED')
GROUP BY city
ORDER BY net_gmv DESC;


-- ============================================================
-- BUSINESS QUESTION 3: NIGHT ORDER SHARE
-- Night = 00:00 to 03:59 IST
-- ============================================================

SELECT
    COUNT(*) AS total_delivered_orders,
    COUNT(*) FILTER (WHERE time_period = 'Night') AS night_orders,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE time_period = 'Night')
        / COUNT(*),
        2
    ) AS night_order_share_percentage
FROM delivered_orders;


-- ============================================================
-- BUSINESS QUESTION 4: AVERAGE ORDER VALUE
-- ============================================================

SELECT
    time_period,
    COUNT(*) AS delivered_orders,
    ROUND(AVG(gmv), 2) AS average_order_value
FROM delivered_orders
GROUP BY time_period
ORDER BY time_period;


-- ============================================================
-- BUSINESS QUESTION 5: ON-TIME DELIVERY RATE
-- ============================================================

SELECT
    time_period,
    COUNT(*) AS eligible_orders,
    COUNT(*) FILTER (
        WHERE delivered_minutes <= promised_minutes
    ) AS on_time_orders,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE delivered_minutes <= promised_minutes
        ) / COUNT(*),
        2
    ) AS on_time_percentage
FROM delivered_orders
WHERE delivered_minutes IS NOT NULL
  AND promised_minutes IS NOT NULL
GROUP BY time_period
ORDER BY time_period;


-- ============================================================
-- BUSINESS QUESTION 6: CONTRIBUTION MARGIN BY DAY / NIGHT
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

    0.22 * (d.gmv - d.discount) + d.delivery_fee
        AS net_revenue,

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


-- Fixed night-store costs
-- Date range is inclusive: 3 Aug to 23 Nov 2026.

CREATE OR REPLACE VIEW night_store_fixed_cost AS

WITH calendar AS (
    SELECT
        COUNT(DISTINCT CAST(created_at_ist AS DATE)) AS calendar_nights
    FROM cleaned_orders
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
    s.night_enabled_stores * c.calendar_nights * 2300.0
        AS fixed_night_store_cost

FROM night_stores s
CROSS JOIN calendar c;


-- Day vs Night contribution margin

SELECT
    time_period,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(net_revenue), 2) AS net_revenue,
    ROUND(SUM(rider_cost), 2) AS rider_cost,
    ROUND(SUM(packaging_cost), 2) AS packaging_cost,

    ROUND(SUM(contribution_before_store_cost), 2)
        AS contribution_before_store_cost,

    ROUND(
        CASE
            WHEN time_period = 'Night'
            THEN (SELECT SUM(fixed_night_store_cost)
                  FROM night_store_fixed_cost)
            ELSE 0
        END,
        2
    ) AS night_store_cost,

    ROUND(
        SUM(contribution_before_store_cost)
        -
        CASE
            WHEN time_period = 'Night'
            THEN (SELECT SUM(fixed_night_store_cost)
                  FROM night_store_fixed_cost)
            ELSE 0
        END,
        2
    ) AS total_contribution,

    ROUND(
        (
            SUM(contribution_before_store_cost)
            -
            CASE
                WHEN time_period = 'Night'
                THEN (SELECT SUM(fixed_night_store_cost)
                      FROM night_store_fixed_cost)
                ELSE 0
            END
        ) / COUNT(*),
        2
    ) AS contribution_per_order

FROM order_contribution
GROUP BY time_period
ORDER BY time_period;


-- ============================================================
-- BUSINESS QUESTION 7: NIGHT PROFITABILITY BY CITY
-- ============================================================

SELECT
    o.city,

    COUNT(*) AS night_orders,

    ROUND(SUM(o.net_revenue), 2) AS net_revenue,

    ROUND(SUM(o.rider_cost), 2) AS rider_cost,

    ROUND(SUM(o.packaging_cost), 2) AS packaging_cost,

    ROUND(SUM(o.contribution_before_store_cost), 2)
        AS contribution_before_store_cost,

    ROUND(f.fixed_night_store_cost, 2)
        AS fixed_store_cost,

    ROUND(
        SUM(o.contribution_before_store_cost)
        - f.fixed_night_store_cost,
        2
    ) AS total_contribution,

    ROUND(
        (
            SUM(o.contribution_before_store_cost)
            - f.fixed_night_store_cost
        ) / COUNT(*),
        2
    ) AS contribution_per_order

FROM order_contribution o

JOIN night_store_fixed_cost f
    ON o.city = f.city

WHERE o.time_period = 'Night'

GROUP BY
    o.city,
    f.fixed_night_store_cost

ORDER BY contribution_per_order DESC;


-- ============================================================
-- BUSINESS QUESTION 8: NIGHT REPEAT CUSTOMERS
-- ============================================================

WITH customer_night_orders AS (
    SELECT
        customer_id,
        COUNT(*) AS night_orders
    FROM delivered_orders
    WHERE time_period = 'Night'
    GROUP BY customer_id
)

SELECT
    COUNT(*) AS night_customers,

    COUNT(*) FILTER (
        WHERE night_orders = 1
    ) AS one_time_customers,

    COUNT(*) FILTER (
        WHERE night_orders >= 2
    ) AS repeat_customers,

    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE night_orders >= 2
        ) / COUNT(*),
        2
    ) AS repeat_customer_percentage,

    ROUND(AVG(night_orders), 2)
        AS average_night_orders_per_customer

FROM customer_night_orders;


-- ============================================================
-- BUSINESS QUESTION 9: REFUND RATE BY DAY / NIGHT
-- Refunds classified by their own record timestamp.
-- ============================================================

WITH delivered_gmv AS (
    SELECT
        CASE
            WHEN EXTRACT(HOUR FROM created_at_ist) BETWEEN 0 AND 3
                THEN 'Night'
            ELSE 'Day'
        END AS time_period,
        SUM(gmv) AS delivered_gmv
    FROM delivered_orders
    GROUP BY 1
),

refund_summary AS (
    SELECT
        CASE
            WHEN EXTRACT(HOUR FROM created_at_ist) BETWEEN 0 AND 3
                THEN 'Night'
            ELSE 'Day'
        END AS time_period,
        COUNT(*) AS refund_orders,
        SUM(ABS(gmv)) AS refund_gmv
    FROM refund_orders
    GROUP BY 1
)

SELECT
    r.time_period,
    r.refund_orders,
    ROUND(r.refund_gmv, 2) AS refund_gmv,
    ROUND(d.delivered_gmv, 2) AS delivered_gmv,
    ROUND(
        100.0 * r.refund_gmv / d.delivered_gmv,
        2
    ) AS refund_rate_percentage

FROM refund_summary r
JOIN delivered_gmv d USING (time_period)
ORDER BY r.time_period;


-- ============================================================
-- BUSINESS QUESTION 10: DUPLICATE ORDER ROWS REMOVED
-- ============================================================

SELECT
    COUNT(*) AS raw_rows,
    COUNT(DISTINCT order_id) AS unique_order_ids,
    COUNT(*) - COUNT(DISTINCT order_id)
        AS duplicate_order_rows_removed
FROM raw_orders;


-- ============================================================
-- BUSINESS QUESTION 11: UTC-STAMPED RAW ROWS
-- ============================================================

SELECT
    COUNT(*) FILTER (
        WHERE ENDS_WITH(created_at, 'Z')
    ) AS utc_stamped_rows
FROM raw_orders;
