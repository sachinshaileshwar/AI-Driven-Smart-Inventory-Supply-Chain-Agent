# Project Demonstration Guide (5–7 Minutes)
**Project:** AI-Driven Smart Inventory & Supply Chain Agent  
**Entry Point:** `streamlit run app.py`

---

## Pre-Demo Checklist (30 Seconds Before Presenting)
1. Activate the virtual environment and launch the app:
   ```bash
   cd "/Users/sachinshaileshwar/Final year project"
   source .venv/bin/activate
   streamlit run app.py
   ```
2. Confirm the sidebar **Active Settings** card shows `Forecast + Supplier-Aware · 5 products · 95% availability · 7d delivery`.

---

## Step 1 — Introduce the Smart Inventory Agent (~45 sec)
- **What to click:** Start on **Inventory Command Centre** (default landing page).
- **What the audience sees:** Clean dark-forest & warm-ivory interface with the sidebar navigation (`7` business workspaces) and `Operations Live` status pill.
- **What to explain:**
  - Traditional restocking relies on static historical averages and assumes suppliers always deliver on time.
  - Our platform combines **7-day demand forecasting**, **rule-based supplier message analysis**, and **dynamic restocking optimization** into one decision-support workspace for store and inventory managers.

---

## Step 2 — Executive Overview (~45 sec)
- **What to click:** Stay on **Inventory Command Centre**.
- **What the audience sees:**
  - Top summary strip: `Products Tracked (5)`, `Total Stock Available`, `Products to Restock`, and `Supplier Issues`.
  - **Inventory Health Overview** (horizontal stacked bar), **Supplier Message Distribution** (pie chart), and **Historical & Expected Daily Sales** (line chart).
  - **Needs Attention** table at the bottom.
- **What to explain:**
  - Managers immediately see how many products are healthy vs. running low vs. needing restock, alongside active supplier issues, without reading any formulas.
- **Demonstrated functionality:** End-to-end integration of SQLite inventory state, forecasts, and supplier alerts on one screen.

---

## Step 3 — Inspect Product Inventory (~45 sec)
- **What to click:** Click **Product Inventory** in the sidebar $\rightarrow$ select `SMALL POPCORN HOLDER (22197)` in **Product Detail View**.
- **What the audience sees:**
  - Searchable catalogue table with `Available Stock`, `Average Daily Sales`, `Supplier`, `Expected Delivery Time`, and `Stock Condition` (`Restocking Needed`).
  - Product Detail View card + **Last 30 Days Sales Trend** bar chart.
- **What to explain:**
  - Every product has a live stock condition badge, supplier mapping (`SUP_22197`), and 30-day sales trend, plus one-click CSV export.

---

## Step 4 — Show the Sales Forecast (~45 sec)
- **What to click:** Click **Sales Forecast** in the sidebar $\rightarrow$ keep `SMALL POPCORN HOLDER (22197)` or switch to `MEDIUM CERAMIC TOP STORAGE JAR (23166)`.
- **What the audience sees:**
  - Large time-series chart distinguishing **Historical Sales** (dark green) from **Expected Sales (Next 7 Days)** (copper dashed line with shaded expected range).
  - Summary strip showing `Forecast Period (Next 7 Days)`, `Recent Daily Sales`, `Expected Next 7 Days`, and `Forecast Reliability`.
- **What to explain:**
  - Forecasts are generated chronologically with zero future-data leakage.
  - Mention that technical metrics (`MAE`, `RMSE`, model comparison) are available in the collapsed **Technical Details** section without cluttering the business view.

---

## Step 5 — Supplier Control Centre & Confirmed Delay (~60 sec)
- **What to click:**
  1. Click **Supplier Control Centre** in the sidebar.
  2. In **Needs Your Attention**, click **Open Message** on the red **Confirmed Delay** card for `SUP_22197` (`SMALL POPCORN HOLDER`).
- **What the audience sees:**
  - Top status strip (`Confirmed Delays` in red, `Possible Problems` in amber, `Normal Updates` in green, `Needs Review` in grey) + **Supplier Message Breakdown** pie chart.
  - **Supplier Inbox** on the left and **Message Inspector** on the right showing:
    - Original verbatim message: *"Shipment delayed by 2 days due to customs inspection."* (with highlighted evidence).
    - Key Information cards: `Confirmed Delivery Delay`, `2 days`, `Customs inspection`.
    - **What this means** and **Suggested attention**.
    - Clear `Simulated Scenario` badge for synthetic demonstration records.
- **What to explain:**
  - Our deterministic local NLP classifier extracts explicit delay durations (`+2 days`) when stated, flags qualitative disruptions in amber *without* inventing delay days, and flags ambiguous messages as `Needs Review` in grey.
- **Optional live demo:** Open **Check a Custom Supplier Message** at the bottom and click **Check Message** to show instant classification.

---

## Step 6 — Restocking Assistant (~45 sec)
- **What to click:** Click **Restocking Assistant** in the sidebar $\rightarrow$ select `SMALL POPCORN HOLDER (22197)`.
- **What the audience sees:**
  - Plain-language alert banner: **Restocking is recommended** + **Supplier delivery issue detected** (expected delivery time adjusted to `9 days` instead of `7 days`).
  - Horizontal bar chart comparing `Current Stock`, `Extra Safety Buffer`, `Restock Warning Level`, and `Suggested Order Size`.
- **What to explain:**
  - Because `SUP_22197` reported a 2-day delay, the system automatically increases the expected delivery time (`7d -> 9d`) and expands the safety buffer and restock warning level.

---

## Step 7 — Restocking Suggestions (~30 sec)
- **What to click:** Click **Restocking Suggestions** in the sidebar.
- **What the audience sees:**
  - Advisory banner clearly stating these are **restocking suggestions, not placed purchase orders**.
  - Prioritized table sorted by urgency (`Urgent`, `High`, `No Action`), with plain-English `Reason for Suggestion`, `Suggested Order Quantity`, and `Estimated Order Cost`.
- **What to explain:**
  - Store managers get an auditable, prioritized order list while keeping full human approval before issuing POs.

---

## Step 8 — Compare Policies A, B, and C (~60 sec)
- **What to click:** Click **Restocking Strategy Comparison** in the sidebar.
- **What the audience sees:**
  - Side-by-side comparison across the identical `39`-day test window (`2011-11-01` $\rightarrow$ `2011-12-09`, `38,208` total demand units):
    - **Traditional Restocking (Policy A):** `89.91%` demand fulfilled (`3,855` unfulfilled, `8` shortage days, `$12,851.15` total cost).
    - **Forecast-Based Restocking (Policy B):** `92.58%` demand fulfilled (`2,836` unfulfilled, `5` shortage days, `$11,164.61` total cost).
    - **Forecast & Supplier-Aware (Policy C):** `92.58%` demand fulfilled (`2,836` unfulfilled, `5` shortage days, `$11,262.72` total cost, higher `51,248` avg stock buffer).
- **What to explain:**
  - Forecast-driven restocking (Policies B & C) reduced unfulfilled sales by `1,019` units and cut shortage days from `8` to `5` compared to Traditional Restocking (Policy A).
  - Policy C transparently shows the trade-off of holding larger safety buffers (`+$98.11` holding cost over 39 days) when supplier delays/disruptions occur.

---

## Step 9 — Conclude with Business Value (~30 sec)
- Summarize:
  1. **Accessible UX:** Designed for everyday store/inventory managers without exposing complex math.
  2. **Zero-Leakage & Reproducible:** Deterministic NLP, chronological backtesting, SQLite persistence, and `253` automated tests passing.
  3. **Decision Support:** Turns raw sales history and supplier updates into clear, auditable restocking actions.

