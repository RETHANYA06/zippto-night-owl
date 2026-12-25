# CFO Memorandum — Zippto Night Owl Late-Night Delivery Programme

**To:** Chief Financial Officer, Zippto  
**From:** Data Analytics (Round 2 Assessment)  
**Subject:** Financial Viability Review & Footprint Decision — Night Owl (`00:00–03:59 IST`)  
**Evaluation Window:** Post-Launch Operational Period (`28 September – 22 November 2026`, 56 operational nights; 16-week context `03 August – 22 November 2026`)

---

## 1. Executive Decision

**Do NOT expand the Night Owl footprint.** Hold new city and store launches until unit economics and store utilisation clear the break-even threshold. Customer demand (`29,343` orders; `85.72%` repeat rate) and delivery execution (`80.31%` on-time vs `66.58%` daytime) demonstrate genuine product-market fit, **but all four cities lose money after fixed night-store costs (`−₹21.52/order`, `−₹6,31,513` net contribution over 56 operational nights)**.

---

## 2. Three Quantified Pieces of Evidence

1. **Positive Variable Margin Is Overwhelmed by Fixed Store Costs Across Every City:**
   - Each night order generates **`₹48.71`** in variable contribution before fixed costs (`₹113.71` net revenue `−` `₹58.00` rider cost `−` `₹7.00` packaging), driven by `₹100.22` smaller baskets (`₹475.08` Night vs `₹575.30` Day AOV) and higher late-night rider payouts (`₹58` vs `₹34` daytime).
   - Keeping `16` night-enabled stores open across `56` operational nights (`896` store-nights × `₹2,300`) adds **`₹20,60,800`** (`₹70.23/order`), pulling net contribution to **`−₹21.52/order`** vs **`+₹97.17/order`** daytime (`144,383` orders, `+₹1,40,30,314`) over the same 56-day post-launch window *(16-week Day baseline: `+₹97.33/order` across `287,638` orders)*.
   - Stores average **`32.75` orders/store-night** against a **`47.22`** break-even threshold (`₹2,300 ÷ ₹48.71`), leaving a `12,965`-order (`+44.2%`) network gap. All four cities lose money: **Hyderabad `−₹52.14/order`** (`−₹2,63,896`; `22.59`/store-night), **Gurugram `−₹50.65/order`** (`−₹2,65,380`; `23.39`), **Mumbai `−₹9.41/order`** (`−₹84,422`; `40.06`), and **Bengaluru `−₹1.77/order`** (`−₹17,816`; `44.96`).

2. **Free-Delivery Subsidies Drive Unprofitable Volume That Decays Over Time (`n = 42,000` RCT):**
   - Free delivery lifted night order frequency by **`+14.85%`** (`0.7467` vs `0.6501` orders/user, Welch `p = 1.66e-10`), while conversion (`+0.35 pp`, `p = 0.377`) and AOV (`+₹0.99`, clustered `p = 0.708`) showed no statistically significant change.
   - Waiving the **`₹25.00` night delivery fee** cut pre-fixed variable contribution from **`₹40.30` to `₹27.82` per assigned user** (`−₹12.48/user`, 95% CI `[−₹14.16, −₹10.80]`, `p = 5.50e-48`) and from `₹61.99` to `₹37.26` per order.
   - Moreover, weekly lift exhibited statistically significant **novelty decay**: falling from `+36.57%` in Week 9 to `−0.03%` by Week 16 (user-level slope `Δ = −0.00338` orders/user/wk, `p = 5.48e-14`), as control demand stayed flat.

3. **Operational Strengths Coexist With a Persistent Night Refund Premium:**
   - Night SLA performance (`80.31%` on-time) beats post-launch Day (`66.58%`) by `+13.73 pp`, and `85.72%` (`7,687 / 8,968`) of night buyers placed `≥2` night orders (avg `3.27`).
   - Forensic `-R` parent-order linkage eliminates a deterministic `+6.0h` refund timestamp lag (which artificially inflated legacy night refunds to `7.26%`), revealing a true night refund rate of **`2.72%`** of GMV (`₹3,78,998`) vs **`1.81%`** Day — still **`1.50×`** higher (`₹1,26,626` excess refunded GMV).

---

## 3. Recommended Actions & Financial Implications

| Priority | Action | Financial Implication (Modelled / Observed) |
|---|---|---|
| **1 (Immediate)** | **Hold expansion; freeze free-delivery rollout** | Avoids scaling `−₹21.52/order` losses and saves `₹25/order` in margin-destroying fee waivers (`₹12.48/assigned user`). |
| **2 (Pilot)** | **Test store consolidation (`4 → 2` stores/city) in Hyderabad & Gurugram first** | Halving all 16 stores cuts fixed cost by `₹10,30,400` over 56 nights (`₹2,57,600/city`) and lowers network break-even from `42,308` to `21,154` orders. *Simulation only:* assumes `100%` demand transfer (`+₹3.99 L` net at 4 cities); per-store break-even **remains `47.22`**, so actual retention and SLA impact must be piloted first. |
| **3 (Unit Econ)** | **Test night MOV (`₹600–₹700`) & audit refund causes** | Closing half the `₹100` AOV gap adds `~₹11/order` in goods margin; aligning night refunds (`2.72%`) to Day (`1.81%`) recovers `~₹1.27 L` in gross refunded GMV *(not direct net profit)*. |

---

## 4. Main Risks & Limitations

- **Consolidation Leakage Risk:** Closing half of night stores saves `₹2,300/store-night` immediately, but catchment distance may erode orders or the `80.31%` on-time SLA and raise rider payouts (`₹58` fixed assumption).
- **Cost-Sheet Simplifications:** Rider cost (`₹58` at night) is a flat hourly tier rather than distance/drop-time based; fixed store cost (`₹2,300/store-night`) is uniform across all 4 cities; and `cost_sheet.json` excludes refunded GMV from `net_revenue` (`22% × (gmv − discount) + delivery_fee`).
- **Scope & Reconciliation Transparency:** Charging fixed store costs over `57` dates (including the refund-only `23 Nov` spillover day) gives `−₹22.78/order` (`₹20,97,600`); charging across all `113` cleaned dates (including `56` pre-launch nights) gave the legacy `−₹93.01/order` (`₹41,58,400`) figure. All definitions confirm the same verdict: **optimise before expanding.**
