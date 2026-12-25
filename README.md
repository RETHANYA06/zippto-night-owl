# Zippto Night Owl: Are Late-Night Orders Making or Losing Money?

End-to-end data cleaning, DuckDB SQL analysis, Python statistical modeling, and an interactive Streamlit BI dashboard evaluating Zippto’s late-night delivery programme (`00:00–03:59 IST`) across four Indian cities (`Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad`).

---

## Executive Decision & Headline Findings

> **Recommendation:** **Do not expand the current late-night footprint yet.** Optimise store utilisation, improve unit economics, and investigate night-time refund drivers before considering expansion.

| Metric | Day (Post-Launch `28 Sep–22 Nov`) | Night (Post-Launch `56` Nights) | Historical 16-Wk Day (`03 Aug–22 Nov`) |
|---|---:|---:|---:|
| **Delivered Orders** | `144,383` | `29,343` (`16.89%` post-launch · `9.26%` 16-wk) | `287,638` *(Total: `316,981`)* |
| **Average Order Value (GMV)** | `₹575.30` | `₹475.08` (`−₹100.22`) | `₹576.04` |
| **Variable Contrib / Order (Pre-Fixed)** | `+₹97.17` | `+₹48.71` (`₹58` rider, `₹7` pkg) | `+₹97.33` |
| **Fixed Night-Store Cost (`₹2,300`/store-night)** | `₹0` | `₹20,60,800` (`16` stores × `56` nights) | `₹0` |
| **Net Contribution / Order** | **`+₹97.17`** | **`−₹21.52`** (`−₹6,31,513` total) | `+₹97.33` |
| **On-Time Delivery %** | `66.58%` | `80.31%` (`+13.73 pp`) | `66.55%` |
| **Refund Rate (% GMV, `-R` orig-order TS)** | `1.81%` | `2.72%` (`1.50×` Day) | `1.81%` |
| **Night Repeat Customer Rate (`≥2` orders)** | — | `85.72%` (`7,687 / 8,968`, avg `3.27`) | — |
| **Break-Even Volume** | — | `47.22` orders/store-night (actual: `32.75`) | — |

### City-Wise Night Economics (`56` Operational Nights · `₹5,15,200` Fixed/City)
- **Hyderabad:** `5,061` orders · `22.59`/store-night · `−₹2,63,896` total · **`−₹52.14/order`**
- **Gurugram:** `5,239` orders · `23.39`/store-night · `−₹2,65,380` total · **`−₹50.65/order`**
- **Mumbai:** `8,973` orders · `40.06`/store-night · `−₹84,422` total · **`−₹9.41/order`**
- **Bengaluru:** `10,070` orders · `44.96`/store-night · `−₹17,816` total · **`−₹1.77/order`**

### Free-Delivery Experiment (`n = 42,000` Assigned Users)
- **No SRM (`p = 0.3389`)** and balanced pre-launch covariates (`p > 0.49`).
- **Orders / Assigned User:** `0.6501` (control, `n = 20,902`) vs `0.7467` (free delivery, `n = 21,098`) → **`+14.85%` lift** (`p = 1.66e-10`), while conversion (`+0.35 pp`, `p = 0.377`) and AOV (`+₹0.99`, clustered `p = 0.708`) were non-significant.
- **Unit-Economics Impact:** Waiving the **`₹25.00` night delivery fee** reduced pre-fixed variable contribution from **`₹40.30` to `₹27.82` per assigned user** (`−₹12.48/user`, `p = 5.50e-48`).
- **Novelty Decay:** Lift declined from `+36.57%` in Week 9 to `−0.03%` in Week 16 (user-level linear slope `Δ = −0.00338/wk`, `p = 5.48e-14`).

---

## Primary Methodology & Reconciliations

1. **56 Operational Post-Launch Nights (`28 Sep – 22 Nov 2026`):** Matches `cost_sheet.json` (*"every night since launch"*) and `README.md` (`16` weeks = `8` pre-launch + `8` post-launch). Excludes `56` pre-launch nights (zero night orders) and `23 Nov 2026` (`0` delivered/cancelled orders; only `36` `+6.0h` refund spillover rows). Legacy reconciliations (`57` dates = `−₹22.78/order`; `113` cleaned dates = `−₹93.01/order`) are preserved transparently across reports and the dashboard.
2. **Original-Order Refund Linkage (`-R`):** All `10,005` refund rows match a `DELIVERED` parent order with an exact `+6.0h` timestamp lag (`min = max = 6.0h`). Linking `-R` removes `2,946` dinner-peak (`18:00–21:59`) Day refunds (including `1,461` pre-launch) from Night (`7.26%` legacy → `2.72%` true Night rate).

---

## Project Structure

```text
zippto-night-owl/
├── dashboard/app.py                       # Interactive 13-section Streamlit BI dashboard + Bonus Extensions
├── src/
│   ├── cleaning.py                        # Timestamp UTC->IST conversion, city mapping, deduplication
│   ├── data_loader.py                     # Raw CSV/JSON ingestion
│   └── metrics.py                         # Unit economics, M1-M4 audits, reconciliations & statistical tests
├── sql/business_questions.sql             # DuckDB SQL pipeline for Q1-Q12 & reconciliations
├── reports/
│   ├── business_questions_answers.md      # Unified Q1-Q12 answer table
│   ├── cfo_memo.md                        # One-page CFO decision memo
│   └── ai_judgment.md                     # Evidence-based AI judgment & error audit
├── notebooks/01_data_exploration.ipynb    # Initial exploratory notebook (historical reference)
├── validate.py                            # 63-check Python == DuckDB SQL parity & stats validator
└── requirements.txt                       # Python dependencies
```

*(Note: Raw datasets in `data/raw/` and local virtual environments are excluded from Git via `.gitignore`.)*

---

## How to Reproduce & Run

```powershell
# 1. Install dependencies (inside your virtual environment)
pip install -r requirements.txt

# 2. Run full Python + DuckDB SQL validation (63 checks)
python validate.py

# 3. Launch the Streamlit dashboard
streamlit run dashboard/app.py
```
