# AI-Driven Smart Inventory and Supply Chain Agent
### Integrating Demand Forecasting and Supplier Risk Analysis for Intelligent Inventory Optimization

---

## 1. Project Overview & Problem Statement
In modern retail and supply chain management, inventory managers face a persistent dilemma:
* **Understocking (Stockouts):** Lost revenue, customer churn, and penalized service-level agreements.
* **Overstocking:** Idle working capital, elevated holding and warehousing costs, and risks of product spoilage or obsolescence.

Traditional enterprise replenishment policies typically rely on static reorder points ($s, S$) and fixed nominal supplier lead times. However, in volatile commercial environments:
1. **Customer demand is non-stationary:** Seasonality, weekday fluctuations, and promotional trends render static averages inadequate.
2. **Supplier lead times are stochastic:** Upstream logistical bottlenecks, weather events, and production delays frequently delay shipments. When replenishments arrive late, safety stock is rapidly depleted, triggering stockouts.

This project designs and implements an **explainable, AI-driven inventory decision-support system** that combines machine learning demand forecasting, text-based supplier delivery risk analysis, and dynamic inventory optimization to recommend intelligent, auditable replenishment decisions.

---

## 2. Research Question & Policy Benchmarks
This project investigates the following primary research question:

> **"Does incorporating supplier-delay information into forecast-driven inventory replenishment improve inventory performance compared with a fixed-threshold policy and a forecast-only policy?"**

To answer this question impartially, the system benchmarks three replenishment policies across identical historical demand sequences and operating conditions:

| Policy | Demand Driver | Lead Time Driver | Safety Stock Formulation |
| :--- | :--- | :--- | :--- |
| **Policy A (Fixed-Threshold)** | Static historical mean demand $\bar{D}_{\text{hist}}$ | Constant nominal lead time $L_0$ | $SS_A = Z \sqrt{L_0} \sigma_D$ (raw demand variance) |
| **Policy B (Forecast-Driven)** | Dynamic 7-day ML forecast $\hat{\mathbf{y}}_{t+1:t+7}$ | Constant nominal lead time $L_0$ | $SS_B = Z \sqrt{L_0} \sigma_e$ (forecast error variance) |
| **Policy C (Proposed System)** | Dynamic 7-day ML forecast $\hat{\mathbf{y}}_{t+1:t+7}$ | **Dynamically adjusted lead time & risk status** | **Confirmed:** $SS_C = Z \sqrt{L_0 + \Delta L}\sigma_e$<br/>**Disruption:** $SS_C = Z \sqrt{L_0 \sigma_e^2 + \bar{d}^2 \sigma_L^2}$ |

---

## 3. Planned System Architecture
The system architecture (detailed in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)) is organized into six decoupled modules:
* **Module 1 (Inventory & Sales Data Management):** SQLite database persistence, schema migrations, calendar regularization, and zero-demand imputation auditing.
* **Module 2 (Demand Forecasting):** Naive and 7-day Moving Average baselines alongside a regularized tabular ML model (Ridge Regression / LightGBM) evaluated chronologically with MAE, RMSE, and Filtered MAPE.
* **Module 3 (Supplier Risk Analysis):** Fast, zero-cost, offline regex and keyword parsing classifying messages into `CONFIRMED_DELAY`, `POTENTIAL_DISRUPTION`, `NORMAL_STATUS`, or `UNCLASSIFIED` with exact clause-level evidence preservation.
* **Module 4 (Inventory Optimization):** Dynamic Safety Stock ($SS$), Reorder Point ($ROP$), and Economic Order Quantity ($Q^*$) calculations, paired with a multi-day discrete event simulation engine.
* **Module 5 (Explainable Decision Agent):** Deterministic rules engine that generates auditable replenishment recommendations with step-by-step mathematical justifications.
* **Module 6 (Interactive Dashboard):** Streamlit web interface featuring inventory KPIs, forecast visualizations (Plotly), risk feeds, decision audit cards, and side-by-side policy benchmarks.

---

## 4. Current Implementation Status
> **Current Status: Demand Forecasting, Supplier Risk, Inventory Optimization, Pipeline, and Streamlit Dashboard Complete.**  
> Modules 1 (Data Management & Preprocessing), 2 (Demand Forecasting Engine), 3 (Supplier Risk Analysis Engine), 4 (Inventory Optimization Engine), and 6 (Interactive Streamlit Dashboard) are fully operational and verified:
> 1. Ingestion, calendar regularization, and zero-demand imputation auditing.
> 2. Naive, 7-day Moving Average (MA7), and recursive Ridge Regression forecasters evaluated chronologically without data leakage.
> 3. Deterministic rule-based supplier message parser classifying messages into `CONFIRMED_DELAY`, `POTENTIAL_DISRUPTION`, `NORMAL_STATUS`, and `UNCLASSIFIED`, extracting explicit delay durations, maintaining clause-level evidence, selecting lead-time variance ($\sigma_L^2$), and persisting signals in SQLite.
> 4. Controlled synthetic message generator with truncated Poisson sampling and strict separation between visible text and hidden simulation ground truth.
> 5. Analytical inventory optimization engine calculating average daily demand, effective lead time, dynamic safety stock (Policies A, B, C), reorder point (ROP), economic order quantity (EOQ), and recommended replenishment quantity with full provenance and explanation.
> 6. Single unified end-to-end backend application entry point (`python -m src.pipeline`) executing ingestion, database persistence, forecasting, risk analysis, and inventory optimization across benchmark SKUs with JSON export and SQLite logging.
> 7. Modern enterprise SaaS Streamlit web dashboard (`streamlit run src/dashboard/app.py`) providing 5 responsive pages with live SKU filtering, interactive Plotly time series forecasting with $\pm 1.96 \sigma_e$ confidence bands, supplier disruption risk feed with an interactive NLP sandbox, and detailed step-by-step mathematical replenishment audit proofs.
> 
> Downstream multi-day discrete event policy simulation loop (Policy A vs B vs C 365-day backtest) **will be constructed in the subsequent research phase**.

---

## 5. Prerequisites & Environment Setup

### Prerequisites
* **Python 3.9+** (Python 3.9, 3.10, 3.11, or 3.12 supported).
* **Git** installed and configured.
* Standard operating systems supported: macOS, Linux, Windows.

---

## 6. Virtual Environment Creation & Activation

### On macOS / Linux:
```bash
# Navigate to the project root
cd "Final year project"

# Create a virtual environment named .venv
python3 -m venv .venv

# Activate the virtual environment
source .venv/bin/activate
```

### On Windows (Command Prompt / PowerShell):
```powershell
# In PowerShell:
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# In Command Prompt (cmd.exe):
.\.venv\Scripts\activate.bat
```

---

## 7. Dependency Installation
Once the virtual environment is activated, install the required packages:

```bash
# Upgrade pip to latest version
pip install --upgrade pip

# Install dependencies from requirements.txt
pip install -r requirements.txt
```

Alternatively, install in editable development mode:
```bash
pip install -e ".[dev]"
```

---

## 8. Running Tests
Run the complete automated test suite using `pytest`:

```bash
# Run all backend & research tests (Python + FastAPI)
pytest tests backend/tests -v

# Run React + TypeScript frontend tests & production build
cd frontend && npm run test && npm run build

# Run dashboard and pipeline integration tests
pytest tests/test_dashboard.py tests/test_pipeline.py -v

# Run inventory optimization and calculator tests
pytest tests/test_optimization_models.py tests/test_optimization_calculator.py tests/test_optimization_service.py -v

# Run only supplier delivery risk analysis and parsing tests
pytest tests/test_supplier_risk_parser.py tests/test_supplier_risk_classifier.py tests/test_supplier_risk_generator.py -v

# Run only demand forecasting and temporal leakage tests
pytest tests/test_forecasting.py tests/test_forecasting_leakage.py -v

# Run only data ingestion, preprocessing, and database tests
pytest tests/test_data_ingest.py tests/test_data_preprocessor.py tests/test_data_db.py -v
```

---

## 9. Application Entry Points & Pipeline Execution

### Available Operational Pipelines
* **Full-Stack React + FastAPI Application (Primary Enterprise Web App):**
  Starts the FastAPI REST API (`backend/app/main.py`) wrapping the Python backend and the React + TypeScript + Vite frontend (`frontend/`):
  ```bash
  # Terminal 1 — Backend API (FastAPI + Uvicorn):
  source .venv/bin/activate
  uvicorn backend.app.main:app --reload --port 8000

  # Terminal 2 — React + TypeScript Frontend (Vite):
  cd frontend
  npm install   # first time only
  npm run dev
  ```
  - React Dashboard: `http://localhost:5173`
  - FastAPI Interactive API Docs (Swagger): `http://127.0.0.1:8000/docs`

* **Original Streamlit Web Dashboard (Legacy Fallback):**
  Preserved as a standalone Python fallback UI:
  ```bash
  source .venv/bin/activate
  streamlit run app.py
  ```
* **Three-Policy Inventory Simulation (CLI):**
  Runs the controlled chronological 5-phase simulation comparing Policy A, Policy B, and Policy C and saves comparison CSV/JSON artifacts to `experiments/simulation/results/`:
  ```bash
  python -m src.simulation.service --skus 5
  ```
* **End-to-End Smart Inventory Pipeline (Unified CLI):**
  Loads regularized sales data, syncs products into SQLite, selects high-density benchmark SKUs, computes chronological demand forecasts, attaches supplier risk signals, calculates dynamic safety stock, ROP, EOQ, and recommended order quantities under Policy C (or Policies A / B), logs recommendations to SQLite, and writes JSON structured outputs:
  ```bash
  # Execute pipeline on top 5 SKUs using Policy C:
  python -m src.pipeline --skus 5 --policy "Policy C"

  # Run with custom service level (e.g. 99%) and base lead time (10 days):
  python -m src.pipeline --skus 10 --policy "Policy C" --service-level 0.99 --lead-time 10
  ```
* **Data Ingestion (CLI):**
  Accepts a local raw CSV or downloads the verified UCI Online Retail dataset on demand:
  ```bash
  # Ingest from local raw file:
  python -m src.data.ingest --raw-path data/raw/online_retail.csv

  # Or opt-in download and ingest from canonical source:
  python -m src.data.ingest --download
  ```
* **Calendar Regularization & Quality Report (CLI):**
  Fills non-trading days with zero sales strictly within each SKU's active lifespan, outputting `data/processed/data_quality_report.json`:
  ```bash
  python -m src.data.preprocessor
  ```
* **Demand Forecasting Benchmark (CLI):**
  Executes chronological expanding-window backtesting across representative retail SKUs, comparing Naive, MA7, and Ridge regression models and generating evaluation tables in `experiments/results/`:
  ```bash
  python -m src.forecasting.train --top-n-skus 10
  ```
* **Supplier Risk Message Parsing (CLI):**
  Parses raw logistics correspondence, extracting risk status, explicit delay duration, and sentence evidence:
  ```bash
  python -m src.supplier_risk.parser --text "Notice: Shipment delayed by 3 days due to carrier rescheduling."
  ```
* **Synthetic Supplier Message Generation (CLI):**
  Generates reproducible synthetic supplier message batches for research experiments:
  ```bash
  python -m src.supplier_risk.synthetic_generator --count 20 --seed 42
  ```

* **Research Evaluation Benchmark Suite (CLI):**
  Executes comparative evaluation across forecasting accuracy, supplier risk classification, procurement policy performance, and runtime latency:
  ```bash
  python -m experiments.evaluation.runner
  ```

---

## 10. Data Provenance & Transparency Principles
1. **Zero Fabrication:** The team will never invent datasets, sales observations, or experimental findings.
2. **Immutability of Raw Data:** `data/raw/` is strictly read-only. Cleaned outputs write to `data/processed/` or the SQLite database.
3. **Explicit Synthetic Labeling:** Because public sales datasets lack supplier email correspondence, synthetic supplier disruption logs are generated under controlled stochastic distributions and explicitly tagged with `is_synthetic = True` and badge `[SIMULATION ASSUMPTION]`.
4. **Censored Demand Integrity:** Days where sales were zero due to stockouts are distinguished from genuine zero consumer demand to prevent the forecasting model from entering a "stockout death spiral."
5. **Deterministic Rule-Based NLP (Zero API Cost):** The supplier message parser operates purely through compiled regular expressions and keyword matching, ensuring deterministic reproducibility, sub-millisecond execution, and zero cloud API dependency. Unstructured statements containing completely unmodeled vocabulary are classified as `UNCLASSIFIED` (with positive fallback lead-time variance $\sigma_L^2 = 4.0$ to prevent downstream algorithms from dangerously assuming zero risk). Clause-level negation and resolution analysis prevents negation in one clause from suppressing valid delay detections in another.
6. **Confirmed Delays vs. Potential Disruptions:** Confirmed delays strictly require an explicit positive integer duration ($\Delta L > 0$), extending lead time to $L_{\text{eff}} = L_0 + \Delta L$. Potential disruptions represent qualitative alerts; the system strictly refuses to invent an arbitrary 2- or 3-day delay, instead adapting safety stock via lead-time variance $\sigma_L^2$.
7. **Empirical Variance vs. Experimental Risk Tiers:** Lead-time variance is computed from historical deliveries when $N \ge 5$ records exist (`"EMPIRICAL_HISTORICAL"`). When historical data is unavailable ($N < 5$), a configured experimental tier (`"CONFIGURED_EXPERIMENTAL_TIER"`) is applied and flagged transparently as an assumption.
8. **Simulation Ground Truth Isolation:** For potential disruption simulation scenarios, latent true delays are maintained in `ground_truth_delay_days` exclusively for simulator accounting and are strictly withheld from the message parser.

---

## 11. Project Directory Guide
```text
Final year project/
├── .gitignore                      # Git ignore rules for caches, venvs, and generated files
├── README.md                       # This project guide and setup manual
├── requirements.txt                # Pinned production and test dependencies
├── pyproject.toml                  # Package metadata and pytest configuration
├── .streamlit/
│   └── config.toml                 # Streamlit light theme (Forest & Warm Ivory)
├── app.py                          # Root Streamlit application entry point
├── docs/
│   ├── ARCHITECTURE.md             # Authoritative system architecture & math specification
│   ├── project_demo_guide.md       # 5-7 minute live demonstration script
│   ├── RESEARCH_PAPER_OUTLINE.md   # Academic conference paper draft outline
│   └── DATASET_DOCUMENTATION.md    # Public dataset evaluation, licensing, and schema cards
├── data/
│   ├── raw/                        # Read-only source datasets (with README.md guidance)
│   ├── processed/                  # Cleaned, calendar-regularized datasets (.gitkeep)
│   ├── synthetic/                  # Controlled synthetic supplier messages (.gitkeep)
│   └── database/                   # SQLite database directory (inventory.db) (.gitkeep)
├── src/
│   ├── __init__.py                 # Root package initializer
│   ├── config.py                   # Paths, seed (42), forecast horizon (7), and default params
│   ├── pipeline.py                 # End-to-end backend CLI pipeline
│   ├── data/                       # Module 1: Ingestion, schema, and SQLite repository
│   ├── forecasting/                # Module 2: Demand baselines, ML model, and evaluation
│   ├── supplier_risk/              # Module 3: Deterministic NLP parser, classifier, synthetic gen
│   ├── optimization/               # Module 4: Safety stock, ROP, EOQ, and recommendations
│   ├── simulation/                 # Module 5: Chronological 3-policy discrete-event simulator
│   ├── agent/                      # Module 6: Centralized SupplyChainAgentService orchestrator
│   └── dashboard/                  # Module 7: Streamlit multi-page operations platform
├── experiments/
│   ├── configs/                    # Simulation and experiment configuration files
│   ├── evaluation/                 # Research benchmark evaluation scripts
│   ├── results/                    # Pipeline & forecast JSON/CSV outputs
│   └── simulation/results/         # 3-policy comparison CSV & reproducibility JSON
└── tests/                          # 253 unit, integration, and dashboard regression tests
```

---

## 12. Deployment & Known Limitations

### Deployment Notes (Local / Streamlit Community Cloud / Docker)
1. **Dependencies:** All required runtime packages (`pandas`, `numpy`, `scikit-learn`, `plotly`, `streamlit`) are pinned in `requirements.txt`.
2. **Offline Execution (No External LLM Keys Required):** Supplier message classification runs locally via deterministic rule-based NLP (`src/supplier_risk/parser.py`). No external API keys or LLM credentials are required.
3. **Database Initialization & Persistence Caveat:**
   - SQLite (`data/database/inventory.db`) is initialized automatically by `init_database()` on first run.
   - **Cloud Hosting Warning:** Ephemeral container filesystems (e.g., Streamlit Community Cloud) reset local SQLite files and generated `data/processed/` files on container restart. For persistent cloud deployments, mount a persistent volume at `data/` or initialize `daily_sales_regularized.csv` and `inventory.db` at startup via `python -m src.data.ingest --download && python -m src.data.preprocessor`.
4. **Launch Command:**
   ```bash
   streamlit run app.py --server.port 8501 --server.address 0.0.0.0
   ```

### Known Limitations
- **Synthetic Supplier Messages:** Public retail sales datasets lack real supplier email archives; demonstration communications are generated via `SyntheticSupplierMessageGenerator` (seed `42`) and clearly tagged `Simulated Scenario`.
- **39-Day Test Horizon:** The chronological test split (`2011-11-01` to `2011-12-09`) spans `39` days, limiting the number of multi-cycle replenishment events where Policy C can differentiate fill rate from Policy B.
- **Advisory Recommendations Only:** Restocking suggestions are decision-support outputs and do not transmit automated purchase orders to ERP/supplier systems.

---

## 13. Research Integrity & Conference Policy
* **Target Submission:** Intended for submission to an accredited academic conference in AI, Operations Research, or Systems Engineering before November 2026.
* **Verification Mandate:** Research results, comparative performance claims, and conference acceptance status will only be claimed once experiments have been executed reproducibly and peer review has occurred.
* **No Presumption of Superiority:** We do not presuppose that Policy C will outperform Policies A or B; empirical simulation results will determine all scientific conclusions.
