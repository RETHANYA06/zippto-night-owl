# Zippto Night Owl — Unified 12 Business Questions Answer Table

Reference brief: [data/raw/questions.md](../data/raw/questions.md)  
Primary methodology (**Option A**):
- **Night window:** `00:00–03:59 IST` (`hour` 0–3 inclusive); Day = `04:00–23:59 IST` (active orders occur `06:00–23:59 IST`).
- **Since launch:** `created_at_ist >= 2026-09-28 00:00:00 IST` (`56` operational post-launch nights `28 Sep – 22 Nov 2026`; `23 Nov 2026` excluded as it contains `0` delivered, `0` cancelled, and `36` `+6.0h` refund spillover rows).
- **Refund attribution:** Negative `REFUNDED` rows linked back to their parent `DELIVERED` order by stripping `-R` from `order_id` (`10,005 / 10,005` matched).
- **Verification:** Reproducible end-to-end via `python validate.py` (`63/63` Python == DuckDB SQL checks passing) against [sql/business_questions.sql](../sql/business_questions.sql) and [src/metrics.py](../src/metrics.py).

---

## Answer Summary Table (Q1–Q12)

| Q# | Exact Question (`questions.md`) | Final Numerical Answer | Units & Date Window | SQL Reference (`sql/business_questions.sql`) | Business Interpretation |
|---:|---|---|---|---|---|
| **Q1** | How many **delivered orders** are there after cleaning (all 16 weeks)? | **316,981** | Orders (`03 Aug – 22 Nov 2026`) | `SELECT COUNT(*) FROM delivered_orders;` | `94.4%` of `335,647` non-test cleaned orders were successfully delivered (`10,005` refunded, `8,661` cancelled). |
| **Q2** | What is the **net GMV** (GMV minus refunds) by city since launch? Rank the cities. | **1. Bengaluru:** `₹3,21,23,771.74`<br>**2. Mumbai:** `₹2,91,64,027.49`<br>**3. Gurugram:** `₹1,70,17,372.66`<br>**4. Hyderabad:** `₹1,68,15,852.52` | INR (`28 Sep – 22 Nov 2026` · `-R` linked) | `del_post` + `refund_orders` (`orig_created_at_ist >= '2026-09-28'`) `GROUP BY city ORDER BY net_gmv DESC;` | Bengaluru and Mumbai drive `64.4%` of post-launch net GMV (`₹9.51 Cr` total); Gurugram and Hyderabad are roughly half as large. |
| **Q3** | What **share of orders** since launch are night orders (%)? | **16.89%** (`29,343 / 173,726`) | % of Delivered Orders (`28 Sep – 22 Nov 2026`) | `SELECT ROUND(100.0 * COUNT(*) FILTER (WHERE time_period='Night') / COUNT(*), 2) FROM delivered_orders WHERE created_at_ist >= '2026-09-28';` | Night accounts for `16.89%` of post-launch demand (`9.26%` across the full 16-week dataset including pre-launch Weeks 1–8). |
| **Q4** | What is the **average order value** (GMV) of night orders and of day orders since launch? | **Night:** `₹475.08`<br>**Day:** `₹575.30` | INR GMV/order (`28 Sep – 22 Nov 2026`) | `SELECT time_period, ROUND(AVG(gmv), 2) FROM delivered_orders WHERE created_at_ist >= '2026-09-28' GROUP BY 1;` | Night baskets are `₹100.22` smaller than post-launch Day baskets, reducing `22%` goods gross margin by `~₹22/order`. |
| **Q5** | What is the **on-time %** (delivered within promised minutes) for night and for day orders since launch? | **Night:** `80.31%`<br>**Day:** `66.58%` | % of Orders (`28 Sep – 22 Nov 2026`) | `SELECT time_period, ROUND(100.0 * COUNT(*) FILTER (WHERE delivered_minutes <= promised_minutes) / COUNT(*), 2) FROM delivered_orders WHERE created_at_ist >= '2026-09-28' GROUP BY 1;` | Night beats Day SLA by `+13.73 pp` due to lighter midnight traffic and lower per-store order queues. |
| **Q6** | What is the **contribution margin per order** for night and for day orders since launch? | **Night:** `−₹21.52`<br>**Day:** `₹97.17` | INR/order (`56` operational nights: `28 Sep – 22 Nov 2026`) | `(SUM(contribution_before_store_cost) - SUM(fixed_night_store_cost)) / COUNT(*)` (`>= '2026-09-28'`) | Night earns `+₹48.71/order` variable contribution before fixed costs, but `₹20,60,800` store staffing (`₹70.23/order`) turns net margin negative. |
| **Q7** | Which **city** has the most negative contribution margin per night order? | **Hyderabad** (`−₹52.14/order`) | INR/order (`56` operational nights) | `SELECT city, ROUND((SUM(var)-fixed)/COUNT(*), 2) FROM order_contribution JOIN night_store_fixed_cost WHERE time_period='Night' GROUP BY city ORDER BY 2 ASC LIMIT 1;` | Hyderabad spreads `₹5,15,200` fixed store cost across only `5,061` night orders (`22.59`/store-night vs `47.22` break-even; Gurugram is close at `−₹50.65`). |
| **Q8** | What is the **night repeat rate**: of customers with at least one night order since launch, what % placed 2 or more? | **85.72%** (`7,687 / 8,968`; avg `3.27`) | % of Night Customers (`28 Sep – 22 Nov 2026`) | `WITH c AS (SELECT customer_id, COUNT(*) n FROM delivered_orders WHERE time_period='Night' AND created_at_ist >= '2026-09-28' GROUP BY 1) SELECT ROUND(100.0*COUNT(*) FILTER(WHERE n>=2)/COUNT(*), 2) FROM c;` | High repeat usage confirms genuine customer demand, but repeat orders amplify total losses while unit economics remain negative. |
| **Q9** | What is the **refund rate** (refunded GMV as % of GMV) for night and for day orders since launch? | **Night:** `2.72%`<br>**Day:** `1.81%` (`1.50×`) | % of Delivered GMV (`-R` orig-order TS, `28 Sep – 22 Nov 2026`) | `SELECT d.time_period, ROUND(100.0*SUM(ABS(r.gmv))/SUM(d.gmv), 2) FROM del_post d JOIN ref_orig_post r USING(time_period) GROUP BY 1;` | True night refunds are `1.50×` Day (`₹3.79 L` vs `₹15.04 L`); the legacy `7.26%` figure stemmed from a deterministic `+6.0h` refund timestamp offset. |
| **Q10** | How many **duplicate order rows** did you remove? | **3,702** | Rows (`340,249 raw − 336,547 unique`) | `SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM raw_orders;` | `3,702` order IDs appeared twice (`1,547` cross-source, `2,155` same-source, `0` GMV discrepancies); `app` records were retained over `legacy_pos`. |
| **Q11** | How many **raw rows** have timestamps stamped in UTC? | **102,224** | Raw Rows (`100%` `legacy_pos` ending in `Z`) | `SELECT COUNT(*) FILTER (WHERE ENDS_WITH(created_at, 'Z')) FROM raw_orders;` | Converting `Z` timestamps from UTC to IST shifted `100,367` deduplicated rows and flipped `10,009` rows between Day and Night. |
| **Q12** | Experiment: how many **night orders per assigned user** did the free-delivery group and control group place since launch, and what is the % lift? | **Control:** `0.6501` (`13,589 / 20,902`)<br>**Free Delivery:** `0.7467` (`15,754 / 21,098`)<br>**Lift:** `+14.85%` | Orders/Assigned User (`28 Sep – 22 Nov 2026`, `n = 42,000`) | `COUNT(night_orders) / COUNT(assigned_users)` per `experiment_group` (`>= '2026-09-28'`) | Free delivery raised frequency by `+14.85%` (`p = 1.66e-10`), but waiving the `₹25` night delivery fee reduced variable contribution from `₹40.30` to `₹27.82` per assigned user. |

---

## Reconciliation Notes (Secondary Benchmarks Preserved for Transparency)

- **Q2 Row-Timestamp Since-Launch Check (`created_at_ist >= '2026-09-28'`):** Bengaluru `₹3,21,19,888.75`, Mumbai `₹2,91,61,024.59`, Gurugram `₹1,70,13,914.02`, Hyderabad `₹1,68,12,980.89` (identical ranking; difference is `~₹3K–₹3.9K/city` from `27 Sep` evening orders refunded in early hours of `28 Sep`).
- **Historical 16-Week Day Context (`03 Aug – 22 Nov 2026`):** `287,638` Day orders, AOV `₹576.04`, On-Time `66.55%`, Contribution/Order `₹97.33`.
- **Fixed-Cost Window Reconciliations:**
  - `56` operational nights (Primary): `896` store-nights, `₹20,60,800` fixed cost, **`−₹21.52/order`**, `32.75` orders/store-night.
  - `57` post-launch dates (incl. `23 Nov` spillover): `912` store-nights, `₹20,97,600` fixed cost, **`−₹22.78/order`**, `32.17` orders/store-night.
  - `113` cleaned dates (legacy baseline incl. `56` pre-launch nights): `1,808` store-nights, `₹41,58,400` fixed cost, **`−₹93.01/order`**, `16.23` orders/store-night.
  - Per-store-night break-even is **`47.22` orders/store-night** across all three definitions.
- **Legacy Refund-Record Timestamp (`16` weeks):** Day `1.43%` vs Night `7.26%` (`5.09×` unrounded).
