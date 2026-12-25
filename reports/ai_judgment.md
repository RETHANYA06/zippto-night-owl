# AI Judgment & Critical Verification Report — Zippto Night Owl

This document records where AI tools accelerated development on the Zippto Night Owl Data Analyst Challenge, which outputs were independently verified, **four concrete errors caught in earlier AI-assisted iterations**, the exact code/data evidence used to correct them, and the analytical decisions kept strictly under human judgment.

---

## 1. Where AI Helped During the Project

- **Pipeline & SQL Scaffolding:** AI helped draft the initial mixed UTC/IST timestamp parser (`src/cleaning.py`), city-name normalization map (`CITY_MAP`), and DuckDB view definitions (`sql/business_questions.sql`), cutting boilerplate setup time significantly.
- **Dashboard & Statistical Implementation:** AI accelerated building the 13-section dark-themed Streamlit dashboard (`dashboard/app.py`), Plotly waterfall/break-even visuals, interactive What-If Simulator callbacks, and SciPy statistical test wrappers (`src/metrics.py`).
- **Automated Regression Testing:** AI helped construct `validate.py` (63 Python/DuckDB SQL parity and statistical assertions) and `AppTest` verification scripts to test filter states, preset buttons, and export integrity without manual repetition.

---

## 2. Which Outputs Were Independently Checked

Every headline figure and script output was independently recomputed directly from `data/raw/` using standalone Python verification scripts and DuckDB SQL queries:

1. **Data cleaning counts (`orders.csv` `340,249` raw rows):** Checked raw row counts, `order_id` uniqueness (`336,547`), duplicate multiplicity (`3,702` pairs with `0` differing GMVs), `102,224` `Z`-suffixed UTC timestamps, `900` deduped `is_test == True` rows, and zero missing timestamps/cities after cleaning (`316,981` delivered orders).
2. **Cost-sheet parameters & unit economics:** Cross-checked `cost_sheet.json` (`0.22` margin, `₹7` packaging, `₹2,300` store-night) and `cost_rider_by_hour.csv` (`₹58` `00–03`, `₹42` `04–05`/`22–23`, `₹34` `06–21`) against every order row and store status (`16` night-enabled stores in `stores.csv`).
3. **Refund linkage & timestamp offsets:** Checked all `10,005` `REFUNDED` rows against `DELIVERED` orders via `-R` `order_id` stripping.
4. **Experiment assignment & delivery fee telemetry:** Checked `42,000` user assignments (`20,902` control vs `21,098` free_delivery), zero-order retention (`16,476` and `16,556`), actual `delivery_fee` values per group, weekly trends (`Weeks 9–16`), and user-clustered standard errors for order-level metrics.

---

## 3. Concrete Examples Where AI Gave Incorrect or Misleading Outputs

### Example 1 (Primary Case): Over-Allocation of Night Fixed Costs Across 113 Dates (`−₹93.01` vs `−₹21.52`)
- **What AI originally produced:** In the initial exploration notebook (`notebooks/01_data_exploration.ipynb`, Cell 20), earlier `sql/business_questions.sql`, and initial `dashboard/app.py`, the fixed-cost query ran `COUNT(DISTINCT CAST(created_at_ist AS DATE))` across the **entire cleaned table**, returning **`113` calendar nights** (`1,808` store-nights × `₹2,300` = **`₹41,58,400`**) and **`−₹93.01/order`**.
- **How it was discovered:** Reading `cost_sheet.json` (*"every night since launch"*) and `questions.md` (*"since launch = 28 September 2026"*) alongside checking daily night order counts before `2026-09-28` and on `2026-11-23`.
- **Exact evidence used to correct it:**
  - From `2026-08-03` to `2026-09-27` (**56 pre-launch dates**), delivered and cancelled night orders are **strictly `0`** (Night Owl did not exist).
  - On `2026-11-23` (**date #113**), non-test `DELIVERED` = **`0`**, `CANCELLED` = **`0`**, `is_test` = **`0`**; only `36` refund rows (`00:00–05:03 IST`) appeared from `2026-11-22` evening spillover.
  - Corrected to **56 operational post-launch nights (`28 Sep – 22 Nov 2026`)** = `896` store-nights, **`₹20,60,800`** fixed cost, and **`−₹21.52/order`**, while retaining `57`-date (`−₹22.78/order`) and `113`-date (`−₹93.01/order`) figures in transparent reconciliation tables.

### Example 2: Misattribution of `2,946` Daytime Dinner Refunds into Night (`7.26%` vs `2.72%`)
- **What AI originally produced:** Grouping `REFUNDED` rows by their own `created_at_ist` hour produced a **`7.26%` Night refund rate** (`1.43%` Day, `5.08×` ratio), triggering an alarming recommendation about a "5× night refund crisis."
- **How it was discovered:** Checking pre-launch `REFUNDED` rows revealed **`1,461` "Night" refund rows dated `2026-08-04` to `2026-09-27` — before night delivery even existed**, while `questions.md` explicitly stated *"Refunds are separate negative rows linked by `order_id`."*
- **Exact evidence used to correct it:** Joining all `10,005` refund rows (`<order_id>-R`) to their parent `DELIVERED` orders proved **`delta_hours = refund_ts − orig_ts = 6.0` hours for every single row (`min = 6.0, max = 6.0, std = 0.0`)**. All `2,946` refund rows stamped `00:00–03:59 IST` came from `18:00–21:59` Day orders, while all `1,357` true Night refunds were stamped `06:00–09:59 IST` and misclassified as Day. True original-order refund rates since launch are **`2.72%` Night vs `1.81%` Day (`1.50×`)**.

### Example 3: Incorrect Waived Delivery Fee (`₹15` vs `₹25`) & Apples-to-Oranges Window in P&L
- **What AI originally produced:** Earlier `dashboard/app.py` prose stated the free-delivery experiment waived **"₹15 per order"**, and the primary P&L table compared **16-week Day (`287,638` orders, `₹97.33/order`)** against **56-night Night (`29,343` orders, `−₹21.52/order`)**. Earlier `sql/business_questions.sql` Q2/Q4/Q5/Q6 also omitted the `>= 2026-09-28` filter.
- **Exact evidence used to correct it:** Inspecting `delivered["delivery_fee"]` by period and `experiment_group` showed Day fees = `₹15.00` (`287,638` orders), Night control = **`₹25.00`** (`13,589` orders), and Night free_delivery = **`₹0.00`** (`15,754` orders) — proving **`₹25.00/order`** was waived. Aligning Day to `>= 2026-09-28` gave the apples-to-apples post-launch benchmark (`144,383` orders, **`₹97.17/order`**).

### Example 4: False Formula Descriptions & Buggy Charts in Initial Dashboard
- Earlier `dashboard/app.py` Section 12 showed wrong text formulas (`Net Revenue = GMV − delivery_fee_waived − discount`, `Rider Cost = hourly_rate × hours_on_shift`), Section 10 parsed un-converted `created_at` UTC timestamps and mixed count-based vs GMV-based refund rates, and the What-If simulator truncated `₹113.71` net revenue to `int(113)`. All were identified via line-by-line code inspection and fixed.

---

## 4. Decisions Remaining Under Human Judgment

1. **Primary Methodology Choice (Option A):** Choosing **56 operational nights** and **original-order `-R` linkage** as primary while preserving `57`/`113`-night and legacy refund reconciliations (rather than hiding earlier figures).
2. **Strategic Recommendation:** Deciding to **hold expansion** despite strong retention (`85.72%`) and SLA (`80.31%`), and refusing to extrapolate simulated `4 → 2` store consolidation savings (`+₹3.99 L`) as guaranteed profit without piloting demand retention and rider SLA elasticity.
3. **Experiment Interpretation & Guardrails:** Rejecting `+14.85%` frequency lift as a launch signal after confirming `−₹12.48/assigned user` variable margin loss and `p = 5.48e-14` novelty decay from Week 9 (`+36.6%`) to Week 16 (`−0.03%`), and reporting both user-clustered and naive SEs for repeated-user order metrics.
4. **Data Limitations Scope:** Explicitly flagging what the dataset cannot prove (no SKU/refund reason codes, flat hourly rider rates, uniform `₹2,300` store fixed cost, no catchment overlap data).
