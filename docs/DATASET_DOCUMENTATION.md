# Dataset Documentation & Provenance Specification

**Project:** AI-Driven Smart Inventory and Supply Chain Agent  
**Module:** Module 1 — Inventory & Sales Data Management  
**Current Status:** Ingestion & Preprocessing Phase Complete (Empirically Verified)

---

## 1. Selected Public Dataset & Verification

To establish a reproducible, realistic retail demand foundation without paid APIs or synthetic sales fabrication, we evaluated public retail transaction candidates and selected the **UCI Machine Learning Repository — Online Retail Dataset**.

### 1.1 Dataset Metadata Card
* **Dataset Name:** Online Retail Dataset
* **Original Publishers / Authors:** Dr. Daqing Chen (London South Bank University), Sai Liang Sain, Kun Guo
* **Original Publisher / Host:** UCI Machine Learning Repository
* **Canonical Citation / DOI:** [DOI: 10.24432/C5BW33](https://doi.org/10.24432/C5BW33) (Archive: [UCI Online Retail](https://archive.ics.uci.edu/dataset/352/online+retail))
* **Verified Canonical Source Mirror:** `https://raw.githubusercontent.com/guipsamora/pandas_exercises/master/07_Visualization/Online_Retail/Online_Retail.csv`
* **Date Accessed & Verified:** 2026-10-12
* **License / Terms of Use:** Creative Commons Attribution 4.0 International (CC BY 4.0) — Open for academic and commercial use with attribution.
* **Domain:** E-commerce / Gift & Homeware Retail
* **Raw File Size:** 43,954,909 bytes (~43.95 MB)
* **Raw Transaction Count:** 541,909 records
* **Verified Date Coverage:** 2010-12-01 to 2011-12-09 (374 calendar days)
* **Verified Number of Valid SKUs:** 3,934 unique physical product SKUs

---

## 2. Source-to-Canonical Schema Mapping

The raw transaction records are ingested and transformed into a canonical schema matching [`docs/ARCHITECTURE.md`](file:///Users/sachinshaileshwar/Final%20year%20project/docs/ARCHITECTURE.md) Section 9.

### 2.1 Raw Source Schema Definition
The raw CSV file contains 8 attributes:
1. `InvoiceNo` (object): 6-digit integer per transaction. Invoices starting with the letter 'C' indicate cancellations/returns.
2. `StockCode` (object): 5- or 6-character product/item identifier, or administrative code.
3. `Description` (object): Nominal product description.
4. `Quantity` (int64): The quantities of each product (item) per transaction.
5. `InvoiceDate` (object): Transaction timestamp (`MM/DD/YY HH:MM` or `YYYY-MM-DD HH:MM:SS`).
6. `UnitPrice` (float64): Product price per unit in Sterling (£).
7. `CustomerID` (float64): 5-digit integral customer identifier (may contain missing values).
8. `Country` (object): Country where customer resides.

### 2.2 Canonical Field Mapping Table

| Raw Column | Canonical Field | Canonical Data Type | Transformation & Validation Rules |
| :--- | :--- | :--- | :--- |
| `StockCode` | `sku_id` | `VARCHAR(64)` | Cast to uppercase string, whitespace trimmed. Filter non-product codes (e.g., `POST`, `D`, `DOT`, `M`, `BANK CHARGES`). |
| `InvoiceDate` | `sale_date` | `DATE` | Parsed strictly via ISO/datetime parser. Extracted as `YYYY-MM-DD` calendar date. Invalid dates raise `ValueError`. |
| `Quantity` | `units_sold` | `FLOAT` | Aggregated sum of positive purchase quantities on that calendar date. Must satisfy $\text{units\_sold} \ge 0$. |
| `UnitPrice` | `unit_price` | `FLOAT` | Weighted average unit price per day (or last observed price). Must satisfy $\text{unit\_price} > 0$. |
| *(Derived)* | `is_imputed_zero`| `BOOLEAN` | Set to `False` for observed sales days; set to `True` for calendar-regularized non-trading days. |
| *(Derived)* | `is_censored` | `BOOLEAN` | Set to `False` by default (censored demand flag when stockouts are proven). |

---

## 3. Data Cleaning & Validation Protocol

### 3.1 Auditing Returns and Negative Quantities
- **Rule:** Never silently convert negative quantities to zero.
- **Handling Policy:** In the UCI dataset, invoices starting with 'C' or transactions with negative `Quantity` represent customer returns or order cancellations (reverse logistics).
- **Audit Findings:**
  - Ingestion identified **10,042 return records** totaling **478,989 returned units**.
  - Treating returns as negative daily demand would corrupt forward-looking customer purchasing models (producing negative sales or distorted variance).
  - Therefore, return records are audited in the ingestion summary and segregated from the forward customer sales ledger.

### 3.2 Filtering Administrative Non-Inventory Codes
- The raw dataset contains accounting adjustments and postage fees coded as StockCodes.
- The pipeline filters out non-inventory codes:
  `['POST', 'D', 'DOT', 'M', 'BANK CHARGES', 'AMAZONFEE', 'CRUK', 'PADS', 'S']`.
- Exactly **2,765 administrative records** were audited and filtered out to preserve physical SKU inventory integrity.

### 3.3 Daily Transaction Aggregation
- Multiple intra-day customer transactions for the same SKU are summed to produce exactly **one row per SKU per calendar day**:
  $$\text{units\_sold}_{i, t} = \sum_{k \in \text{transactions}_{i, t}} \text{quantity}_k$$
- **Empirical Ingestion Result:**
  - Raw valid transactions: 524,845 records.
  - Aggregated daily records: **276,154 unique SKU-date observations** across **3,934 SKUs**.
  - Output file: `data/processed/daily_sales.csv`.

---

## 4. Calendar Regularization & Zero-Demand Imputation

E-commerce databases only record transactions when a sale occurs. Missing calendar dates within an active product's commercial lifespan represent zero sales days.

### 4.1 Regularization Protocol & Lifecycle Boundaries
1. **Lifecycle Bounds:** For each SKU $i$, determine:
   $$t_{\text{start}, i} = \min(\text{sale\_date}_i), \quad t_{\text{end}, i} = \max(\text{sale\_date}_i)$$
   A complete continuous daily sequence is constructed strictly between $t_{\text{start}, i}$ and $t_{\text{end}, i}$.
2. **Zero Demand Rule:** Dates within $[t_{\text{start}, i}, t_{\text{end}, i}]$ with no recorded sales are filled with:
   $$\text{units\_sold} = 0.0, \quad \text{is\_imputed\_zero} = \text{True}$$
3. **No Pre/Post Imputation:** Zero sales are **never imputed** prior to $t_{\text{start}, i}$ (product introduction) or after $t_{\text{end}, i}$ (product discontinuation), preventing artificial deflation of historical demand statistics.

### 4.2 Empirical Preprocessing Summary (`data/processed/data_quality_report.json`)

| Metric | Empirical Value |
| :--- | :--- |
| **Observed Daily SKU Records** | 276,154 |
| **Imputed Zero-Sales Days** | 799,916 |
| **Total Regularized Records** | 1,076,070 |
| **Unique SKUs Processed** | 3,934 |
| **Imputed Zero Ratio** | **74.34%** |
| **Mean Daily Units (Observed Days Only)** | 20.44 units |
| **Mean Daily Units (Regularized Series)** | 5.25 units |
| **Earliest Observation Date** | 2010-12-01 |
| **Latest Observation Date** | 2011-12-09 |

---

## 5. Known Limitations & Research Assumptions

1. **Unobserved Stockouts (Censored Demand):**
   - The public UCI dataset does not include warehouse on-hand stock records or replenishment purchase orders.
   - *Limitation:* We cannot distinguish whether a zero-sales day was caused by lack of customer interest or an out-of-stock condition.
   - *Academic Assumption:* All missing dates within an active SKU's lifecycle are treated as genuine zero demand. In our discrete-event simulator (Module 4), synthetic controlled stockout tracking will evaluate policy resilience under known ground truth.
2. **Operating Hours and Store Calendars:**
   - E-commerce websites operate 24/7, but UK warehouse dispatch centers may close on Sundays and bank holidays.
   - *Limitation:* Without warehouse operating schedules, Sunday zeros are treated as normal zero sales.
3. **Absence of Supplier Lead-Time Records:**
   - The sales dataset records outgoing customer transactions only. It contains no supplier shipment lead times, purchase orders, or logistics communications.
   - *Integration Strategy:* In accordance with `ARCHITECTURE.md` §11.1, supplier risk analysis (Module 3) will be evaluated using realistic synthetic supplier messages generated under documented distributions.

---

## 6. Reproducibility & Pipeline Execution

To ingest and preprocess the dataset from scratch:

```bash
# 1. Ingest raw transactions and aggregate daily sales (with opt-in download)
python -m src.data.ingest --download

# 2. Run calendar regularization and generate data quality report
python -m src.data.preprocessor

# 3. Verify data foundation unit tests
pytest tests/test_data_ingest.py tests/test_data_preprocessor.py tests/test_data_db.py -v
```

---

## 7. Synthetic Supplier Messages: Generation & Provenance Specification

### 7.1 Research Context and Academic Integrity
Public transactional sales datasets (including UCI Online Retail) record outgoing customer purchases but do not include incoming supplier communications, delivery exception emails, or carrier tracking notes. To evaluate Policy C without claiming access to proprietary enterprise inboxes:
1. All supplier risk messages used in comparative research simulations are generated via `src/supplier_risk/synthetic_generator.py`.
2. Every generated record explicitly carries `is_synthetic = True` and is badged as `[SIMULATION ASSUMPTION]`.
3. They are never portrayed as real corporate correspondence.

### 7.2 Stochastic Generation Protocol
The generator follows the distribution design documented in `docs/ARCHITECTURE.md` §13.3:
- **Disruption Occurrence Probability:** $p_{\text{event}} = 0.15$ (15% chance of an alert per order/review event).
- **Notice Category Splitting:**
  - With probability $p_{\text{explicit}} = 0.60$, emits a `CONFIRMED_DELAY` message with explicit delay $\Delta L_{\text{true}} \sim \text{DiscreteUniform}(1, 4)$ days.
  - With probability $1 - p_{\text{explicit}} = 0.40$, emits a `POTENTIAL_DISRUPTION` qualitative warning message.
- **Normal Operations:** With probability $1 - p_{\text{event}} = 0.85$, emits a `NORMAL_STATUS` dispatch/transit message ($\Delta L = 0$).

### 7.3 Information Barrier: Latent Simulation Truth vs. Parser Input
For qualitative warnings (`POTENTIAL_DISRUPTION`), the simulator assigns a latent true delay from $\Delta L_{\text{true}} \sim \text{TruncatedPoisson}(\lambda=2.0, \max=6)$. Crucially:
- The text visible to the parser contains **no numerical delay values** (e.g., *"Port congestion may affect shipment schedules this week."*).
- The parser outputs `reported_delay_days = None` and `is_delay_confirmed = False`.
- The latent ground-truth delay is stored strictly in `ground_truth_delay_days` in the database / simulation log and is never accessible to the parser.

### 7.4 Generating Synthetic Research Datasets
```bash
# Generate 50 reproducible synthetic messages using random seed 42:
python -m src.supplier_risk.synthetic_generator --count 50 --seed 42 --output data/synthetic/synthetic_supplier_messages.csv
```
