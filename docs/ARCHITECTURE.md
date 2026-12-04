# System Architecture & Research Specification
## AI-Driven Smart Inventory and Supply Chain Agent: Integrating Demand Forecasting and Supplier Risk Analysis for Intelligent Inventory Optimization

**Document Version:** 1.1.0 (Refined Architecture Specification)  
**Target Completion:** 3 Weeks (Sprint-based)  
**Target Academic Milestone:** Academic Conference Submission (before November 2026)  
**Authors / Research Team:** Two-Member Undergraduate Engineering Team  

---

## 1. Project Overview and Problem Definition

### 1.1 Context and Motivation
In modern retail and supply chain operations, inventory management balances two conflicting risks:
1. **Understocking (Stockouts):** Lost revenue, customer churn, and missed service-level agreements (SLAs).
2. **Overstocking:** Tied-up working capital, elevated holding/storage costs, and risk of depreciation or obsolescence.

Traditional enterprise systems largely rely on **fixed-threshold policies** (such as static $(s, S)$ or periodic review $(R, s, S)$ models with constant assumed lead times). These policies frequently break down in volatile real-world environments because:
- **Demand is non-stationary:** Seasonality, day-of-week effects, and trends render static average demand metrics inadequate.
- **Supplier lead times are stochastic:** Upstream disruptions (logistics bottlenecks, raw material shortages, production delays) cause late shipments. When replenishment orders arrive late, fixed safety stocks are depleted, triggering stockouts.

### 1.2 Proposed System Concept
This project designs and implements an **AI-driven, explainable decision-support agent** that bridges demand forecasting, unstructured supplier delivery risk communication, and stochastic inventory replenishment optimization:

```
[Historical Sales Data]    --> Demand Forecasting Model    --> 7-Day Forecast Distribution
                                                                           |
                                                                           v
[Supplier Communication]  --> Risk/Delay Information Parser --> Lead Time Adjustment ΔL
                                                                           |
                                                                           v
                                                 [Explainable Inventory Decision Agent]
                                                                           |
                                                                           v
                                            Deterministic Replenishment Recommendation:
                                            (Order Quantity Q*, Reorder Point ROP*, Justification)
```

### 1.3 Core Research Question
> *"Does incorporating supplier-delay information into forecast-driven inventory replenishment improve inventory performance compared with a fixed-threshold policy and a forecast-only policy?"*

To address this question scientifically, three distinct policies are tested across identical historical demand sequences and operating conditions:
- **Policy A (Baseline 1 - Fixed-Threshold):** Static reorder point and fixed economic order quantity based on historical average demand and nominal lead time.
- **Policy B (Baseline 2 - Forecast-Driven):** Dynamic reorder point driven by rolling 7-day machine learning demand forecasts and nominal lead time.
- **Policy C (Proposed - Forecast-Driven with Supplier Delay Adaptation):** Dynamic reorder point combining rolling demand forecasts with dynamically adjusted lead times extracted from supplier risk signals.

### 1.4 Research Scope & Feature Prioritization (Essential vs. Optional)
Given our three-week timeline and academic submission target, the scope is governed by strict prioritization:

| Category | Priority | Scope Item | Rationale & Academic Defense |
| :--- | :--- | :--- | :--- |
| **Core (Must-Have)** | P0 | **Reproducible Policy Simulation** | Evaluates Policies A, B, and C under identical demand traces with zero future leakage. Essential for answering the research question. |
| **Core (Must-Have)** | P0 | **Mathematical Consistency in Safety Stock** | Distinct, rigorous formulations for demand variability vs. forecast error vs. lead time variance. Critical for academic validity. |
| **Core (Must-Have)** | P0 | **7-Day Forecaster + Baselines** | Naive and 7-Day Moving Average baselines alongside Ridge/LightGBM with chronological rolling evaluation (MAE, RMSE, Filtered MAPE). |
| **Core (Must-Have)** | P0 | **Deterministic Supplier Risk Parser** | Offline regex and keyword parser classifying messages into Confirmed Delay, Potential Disruption, and Normal with evidence retention. |
| **Core (Must-Have)** | P0 | **Deterministic Decision Agent & UI** | Auditable mathematical decision card and interactive Streamlit dashboard with clear data provenance flags. |
| **Core (Must-Have)** | P0 | **Behavioral Test Suite** | Automated pytest validation of formula invariance, leak prevention, and simulation parity. |
| **Optional (Nice-to-Have)** | P1 | Local LLM for text parsing (e.g. Ollama) | Regex is 100% deterministic and reproducible. Local LLMs are a stretch goal only if time permits. |
| **Optional (Deferred)** | P2 | Deep Learning Transformers (e.g. TFT) | Computationally expensive and prone to overfitting on short retail series; omitted to ensure 3-week completion. |
| **Optional (Deferred)** | P2 | Multi-Echelon Supply Chains | Single-echelon (store/warehouse to tier-1 supplier) provides standard, defensible empirical isolation. |

---

## 2. Functional Requirements

| ID | Requirement Category | Detailed Specification |
| :--- | :--- | :--- |
| **FR-01** | **Catalogue & Inventory** | System must persist SKU metadata (ID, name, category, unit cost, holding cost rate, stockout penalty) and daily on-hand inventory levels in SQLite. |
| **FR-02** | **Historical Sales Ingestion** | Ingest daily sales transactions, validate schema, handle missing dates with zero-sales imputation, and maintain chronological sequence. |
| **FR-03** | **Baseline Forecasting** | Compute 7-day ahead forecasts using Naive (persistence) and 7-day Moving Average baselines. |
| **FR-04** | **ML Demand Forecasting** | Implement at least one statistical or tabular ML forecasting model (e.g., LightGBM / Ridge Regression with lag and calendar features) to generate product-level 7-day point forecasts. |
| **FR-05** | **Forecasting Evaluation** | Evaluate forecasts chronologically using MAE and RMSE across sliding validation windows; calculate MAPE only for non-zero demand days to avoid division by zero. |
| **FR-06** | **Supplier Message Analysis** | Ingest supplier messages/emails and extract delay status: Confirmed Delay (with duration $\Delta L$ in days), Potential Disruption (uncertain delay), or Normal / No Delay. |
| **FR-07** | **Zero-API Cost Local NLP** | Implement message parsing via deterministic pattern matching / regex rule engines and optional offline local transformers (e.g., HuggingFace small model or spaCy), requiring zero paid external APIs. |
| **FR-08** | **Inventory Optimization Engine** | Compute dynamic Safety Stock ($SS$), Reorder Point ($ROP$), and Suggested Order Quantity ($Q$) using standard supply-chain cost parameters. |
| **FR-09** | **Policy Simulation Framework** | Simulate Policies A, B, and C over identical historical test horizons, tracking stockouts, holding costs, orders, and service levels. |
| **FR-10** | **Explainable Decision Agent** | Produce transparent recommendation summaries containing exact numerical audit trails (current stock, pipeline stock, lead time, forecast demand, safety buffer, formula applied). Hallucinations are strictly prohibited. |
| **FR-11** | **Interactive Web Dashboard** | Deliver a Streamlit web interface featuring: Inventory Table, Forecast Visualizations (Plotly), Supplier Risk Alert Feed, Decision Agent Recommendation Panel, and Research Benchmark Matrix. |
| **FR-12** | **Data Transparency Flags** | Clearly label every table and chart indicating whether data is real empirical observation, synthetic message data, model prediction, or simulation assumption. |

---

## 3. Non-Functional Requirements

- **NFR-01: Reproducibility & Determinism:** All data splits, model seeds, and simulation runs must be governed by fixed random seeds (`seed=42`). Given the same input data, the pipeline must produce bit-for-bit identical experiment outputs.
- **NFR-02: Local Execution & Zero Cost:** The application must run entirely on commodity consumer hardware (macOS, Linux, Windows) with standard Python 3.10+ and zero external cloud or paid API dependencies.
- **NFR-03: No Future Data Leakage:** Lag features, rolling statistics, and scaling parameters must strictly use data prior to the forecast horizon ($t \le T_{cutoff}$).
- **NFR-04: Modularity & Low Coupling:** Modules must interact solely through typed dataclasses / Pandas schemas, enabling independent unit testing with `pytest`.
- **NFR-05: Response Latency:** The Streamlit dashboard must render all summary statistics and Plotly charts within 2 seconds for a catalogue of 50 SKUs over a 1-year daily horizon.
- **NFR-06: Code Quality & Test Coverage:** Core algorithmic logic (forecasting metrics, safety stock calculation, simulation loop, decision agent) must have unit test coverage $\ge 80\%$.

---

## 4. Proposed System Architecture

The system follows a **layered, decoupled architecture** composed of five tiers:
1. **Storage Tier:** SQLite relational database storing normalized tabular data and text messages.
2. **Data Pipeline Tier:** Ingestion, cleaning, calendar alignment, and feature engineering.
3. **Analytics & Modeling Tier:** Demand Forecasting Engine + Supplier Risk Parser.
4. **Optimization & Decision Tier:** Inventory Optimization Engine + Explainable Decision Agent + Policy Simulator.
5. **Presentation Tier:** Streamlit interactive dashboard with Plotly charts.

```
+-----------------------------------------------------------------------------------+
|                            PRESENTATION TIER (Streamlit)                          |
|  [Inventory Status]  [Forecast Viewer]  [Risk Alerts]  [Agent Recoms]  [Sim Bench] |
+------------------------------------------+----------------------------------------+
                                           |
                                           v
+-----------------------------------------------------------------------------------+
|                        OPTIMIZATION & DECISION AGENT TIER                         |
|  +-----------------------------+         +-------------------------------------+  |
|  |  Explainable Decision Agent | <-----> |   Inventory Optimization Engine     |  |
|  |  (Deterministic Logic)      |         |   (Policies A, B, C; ROP, Q*, SS)   |  |
|  +-----------------------------+         +-------------------------------------+  |
|                                                          ^                        |
|                                                          |                        |
|                     +------------------------------------+                        |
|                     |                                    |                        |
+---------------------|------------------------------------|------------------------+
                      |                                    |
+---------------------v--------------------+   +-----------v------------------------+
|       DEMAND FORECASTING ENGINE          |   |       SUPPLIER RISK PARSER         |
|  - Naive & Moving Average Baselines      |   |  - Rule-based Regex / Entity Extr. |
|  - Tabular ML / Ridge / LightGBM         |   |  - Delay status: Confirmed/Warn/OK |
|  - Evaluation: MAE, RMSE, non-zero MAPE  |   |  - Extracted delay: ΔL (days)      |
+------------------------------------------+   +------------------------------------+
                      ^                                    ^
                      |                                    |
+---------------------+------------------------------------+------------------------+
|                          DATA PIPELINE & REPOSITORY TIER                          |
|  - Feature Engineering (Lags, DayOfWeek)  - Data Validation & Schema Enforcement  |
|  - Database Access Layer (Repository Pattern over SQLite)                         |
+-----------------------------------------------------------------------------------+
                                           |
                                           v
+-----------------------------------------------------------------------------------+
|                            STORAGE TIER (SQLite Database)                         |
|  [products]  [sales_daily]  [suppliers]  [supplier_messages]  [inventory_snapshots]
+-----------------------------------------------------------------------------------+
```

---

## 5. Mermaid Component Diagram

```mermaid
graph TD
    subgraph Storage ["Storage Tier (SQLite)"]
        DB[("inventory.db")]
    end

    subgraph DataPipeline ["Module 1: Data Management & Feature Pipeline"]
        Ingest[Data Ingestion & Validator]
        Repo[Data Repository Layer]
        FeatEng[Time-Series Feature Engineer]
        Ingest --> Repo
        Repo --> DB
        DB --> Repo
        Repo --> FeatEng
    end

    subgraph Forecasting ["Module 2: Demand Forecasting"]
        BaselineModel[Baseline Predictors: Naive & MA7]
        MLModel[ML Forecaster: Ridge / LightGBM]
        Evaluator[Forecast Evaluator: MAE, RMSE]
        FeatEng --> BaselineModel
        FeatEng --> MLModel
        MLModel --> Evaluator
        BaselineModel --> Evaluator
    end

    subgraph SupplierRisk ["Module 3: Supplier Risk Analysis"]
        MsgParser[Risk & Delay Message Parser]
        UncertaintyHandler[Evidence & Uncertainty Classifier]
        DB --> MsgParser
        MsgParser --> UncertaintyHandler
    end

    subgraph InventoryOpt ["Module 4: Inventory Optimization"]
        SafetyStockCalc[Safety Stock Calculator]
        PolicyEngine[Policy Simulator: Policies A, B, C]
        SafetyStockCalc --> PolicyEngine
    end

    subgraph DecisionAgent ["Module 5: Explainable Decision Agent"]
        AgentCore[Deterministic Decision Rules]
        AuditGenerator[Transparent Calculation Auditor]
        AgentCore --> AuditGenerator
    end

    subgraph UI ["Module 6: Interactive Dashboard (Streamlit)"]
        DashMain[Streamlit App]
        ForecastPlot[Plotly Forecast & Error View]
        RiskView[Supplier Risk & Delay Feed]
        RecomView[Audit Trail & Order Recommendations]
        SimView[Comparative Research Policy Benchmark]
        DashMain --> ForecastPlot
        DashMain --> RiskView
        DashMain --> RecomView
        DashMain --> SimView
    end

    %% Inter-module connections
    MLModel --> AgentCore
    MLModel --> PolicyEngine
    UncertaintyHandler --> AgentCore
    UncertaintyHandler --> PolicyEngine
    PolicyEngine --> SimView
    AgentCore --> RecomView
```

---

## 6. Mermaid End-to-End Data-Flow Diagram

```mermaid
sequenceDiagram
    autonumber
    actor User as Inventory Planner / Researcher
    participant UI as Streamlit Dashboard
    participant Agent as Explainable Decision Agent
    participant Opt as Inventory Optimization Engine
    participant FC as Demand Forecasting Engine
    participant Risk as Supplier Risk Parser
    participant DB as SQLite Database

    User->>UI: Select SKU & Target Date (t)
    UI->>DB: Query current on-hand stock, pending orders, supplier profile
    DB-->>UI: Return inventory snapshot and nominal lead time L
    
    UI->>FC: Request 7-Day Demand Forecast for SKU at t
    FC->>DB: Fetch historical sales up to date t (No future leakage)
    DB-->>FC: Sales series [t-N ... t]
    FC-->>UI: Return 7-day forecast vector [d_t+1 ... d_t+7] and historical forecast error σ_e

    UI->>Risk: Check recent supplier messages for SKU
    Risk->>DB: Fetch incoming communication logs
    DB-->>Risk: Text messages from supplier
    Risk->>Risk: Extract status (Confirmed/Disruption/OK) & Delay ΔL
    Risk-->>UI: Return Delay Evidence: status, ΔL days, confidence/source text

    UI->>Agent: Request Replenishment Recommendation
    Agent->>Opt: Calculate Reorder Point & Order Q* under Policies A, B, C
    Note over Opt: Policy A: SS = Z*sqrt(L_0)*σ_D, ROP = (D_hist*L_0) + SS<br/>Policy B: SS = Z*sqrt(L_0)*σ_e, ROP = LTD_forecast + SS<br/>Policy C: L_eff = L_0 + ΔL, SS = Z*sqrt(L_eff*σ_e^2 + d_bar^2*σ_L^2), ROP = LTD_forecast + SS
    Opt-->>Agent: Return Policy Parameters (ROP_A, ROP_B, ROP_C, Suggested Q*)

    Agent->>Agent: Construct Structured Recommendation & Deterministic Audit Trail
    Agent-->>UI: Deliver structured recommendation payload
    UI-->>User: Display interactive decision card, calculation proof, and comparison chart
```

---

## 7. Responsibilities of Each Module

### Module 1: Inventory and Sales Data Management
- **Primary Role:** Serve as the single source of truth for catalogue, inventory levels, sales histories, and supplier communication.
- **Responsibilities:**
  - Enforce data integrity (unique SKU keys, positive prices, valid timestamps).
  - Store and execute schema migrations using SQLite.
  - Impute missing sales dates with zero-demand records to preserve daily continuity.
  - Expose clean query methods preventing any query from requesting future timestamps.

### Module 2: Demand Forecasting
- **Primary Role:** Produce accurate, multi-step daily point forecasts for individual products over a 7-day forward horizon.
- **Responsibilities:**
  - Construct baseline models: Naive (forecast equals recent observed day) and 7-day Simple Moving Average ($MA_7$).
  - Build tabular feature pipeline: lagged demand ($t-1, t-2, t-7, t-14$), rolling averages ($7$-day, $14$-day mean and std), and calendar features (day of week, month, weekend flag).
  - Train a regularized machine learning regressor (e.g., Ridge Regression or LightGBM).
  - Execute chronological sliding-window backtesting (no random k-fold splits).
  - Output point forecast $\hat{d}_{t+1:t+7}$, mean daily forecast $\bar{d}$, and forecast error standard deviation $\sigma_e$.

### Module 3: Supplier Risk Analysis
- **Primary Role:** Convert unstructured supplier messages into actionable, structured delay metrics.
- **Responsibilities:**
  - Ingest communication text (emails, status notices, dispatch notes).
  - Extract reported delay durations ($\Delta L \in \{0, 1, 2, \dots, K\}$ days) using regex pattern matchers and keyword intent classification.
  - Classify communication into three strict categories:
    1. `CONFIRMED_DELAY`: Clear statement of delay with explicit or inferred duration (e.g., "shipment delayed by 3 days").
    2. `POTENTIAL_DISRUPTION`: Warning of adverse conditions without specific duration (e.g., "port congestion expected to slow logistics").
    3. `NORMAL_STATUS`: Standard confirmation or dispatch notice without reported disruption.
  - Retain verbatim source sentence as audit evidence.

### Module 4: Inventory Optimization
- **Primary Role:** Compute safety stocks, dynamic reorder thresholds, and economic replenishment orders.
- **Responsibilities:**
  - Implement classical inventory control formulas with transparent parameters (holding cost $h$, ordering cost $K$, service factor $Z$).
  - Calculate dynamic safety stock under variable lead time and variable demand.
  - Formulate execution logic for all three benchmark policies (A, B, C).
  - Provide a step-by-step historical policy simulator that steps through $T$ days, generating realistic order triggers, pipeline lead time countdowns, delivery arrivals, and stockout occurrences.

### Module 5: Explainable Decision Agent
- **Primary Role:** Synthesize inputs from forecasting, supplier risk, and optimization into auditable recommendations.
- **Responsibilities:**
  - Verify data availability and consistency before running decision rules.
  - Select appropriate policy recommendation based on planner mode.
  - Format output as an immutable Python dataclass (`InventoryRecommendation`) with explicit calculation steps.
  - Explicitly flag edge cases (e.g., negative calculated order $\rightarrow$ recommend 0; extreme delay $\rightarrow$ trigger high-risk alert).
  - Prohibit generative approximations or fabricated metrics.

### Module 6: Interactive Dashboard
- **Primary Role:** Provide an accessible, visual, and educational user interface for planners and thesis evaluators.
- **Responsibilities:**
  - Display KPI cards: Total SKUs, Current Stockouts, Pending Shipments, At-Risk SKUs.
  - Render interactive Plotly charts: historical demand vs. 7-day forecast with confidence bands.
  - Provide a live Supplier Message Log with extracted risk flags and evidence snippets.
  - Present the Decision Agent recommendation card with full mathematical derivation.
  - Display the Research Benchmark tab comparing Policies A, B, and C across stockouts, total cost, and service levels.
  - Watermark all widgets with distinct provenance badges: `[REAL DATA]`, `[MODEL PREDICTION]`, `[SIMULATED SCENARIO]`.

---

## 8. Interfaces and Data Exchanged Between Modules

To maintain loose coupling and facilitate independent unit testing, modules communicate via strictly defined Python data containers (dataclasses / Pydantic models):

### 8.1 Data Contracts

```python
from dataclasses import dataclass, field
from datetime import date
from typing import List, Optional
from enum import Enum

class RiskStatus(str, Enum):
    NORMAL = "NORMAL"
    POTENTIAL_DISRUPTION = "POTENTIAL_DISRUPTION"
    CONFIRMED_DELAY = "CONFIRMED_DELAY"
    UNCLASSIFIED = "UNCLASSIFIED"

@dataclass(frozen=True)
class ForecastResult:
    sku_id: str
    forecast_date: date
    horizon_days: int
    point_forecasts: List[float]       # Daily forecast for t+1 ... t+7
    total_forecast_demand: float      # Sum of 7-day demand
    daily_mean_demand: float          # Average daily demand
    forecast_std_error: float         # Historical RMSE / residual std
    model_name: str                   # "Naive", "MA7", "Ridge", "LightGBM"

@dataclass(frozen=True)
class SupplierRiskSignal:
    supplier_id: str
    message_id: str
    message_date: date
    status: RiskStatus
    reported_delay_days: Optional[int]    # Positive integer if CONFIRMED_DELAY; 0 if NORMAL; None if POTENTIAL_DISRUPTION or UNCLASSIFIED
    is_delay_confirmed: bool              # True strictly when a positive delay duration is explicitly confirmed; False for NORMAL, POTENTIAL_DISRUPTION, UNCLASSIFIED
    lead_time_variance: float             # In days^2 (0.0 if confirmed or normal; >0.0 if POTENTIAL_DISRUPTION or UNCLASSIFIED fallback)
    variance_source: str                  # "EMPIRICAL_HISTORICAL", "CONFIGURED_EXPERIMENTAL_TIER", or "NONE"
    evidence_text: str                    # Exact snippet extracted from message
    confidence_score: float               # 1.0 for exact regex match, <1.0 for heuristic
    is_synthetic: bool                    # True if message is from simulation generator

@dataclass(frozen=True)
class OptimizationParameters:
    unit_cost: float                  # Purchase cost per item ($/unit)
    holding_cost_rate: float          # Holding cost fraction per day or year
    stockout_cost_per_unit: float     # Penalty cost per unmet demand unit
    order_fixed_cost: float           # Fixed administrative cost per replenishment order (K)
    target_service_level: float       # E.g., 0.95 (Z = 1.645)
    nominal_lead_time_days: int       # Base lead time L_0

@dataclass(frozen=True)
class InventoryRecommendation:
    sku_id: str
    calculation_date: date
    current_on_hand: int
    pipeline_inventory: int           # Orders currently in transit
    effective_inventory: int          # on_hand + pipeline
    policy_name: str                  # "Policy A", "Policy B", or "Policy C"
    nominal_lead_time: int
    adjusted_delay_days: int
    effective_lead_time: int          # nominal + adjusted delay
    forecast_demand_during_lt: float
    safety_stock: float
    reorder_point: float
    should_reorder: bool
    recommended_order_quantity: int
    rationale: str                    # Human-readable step-by-step mathematical explanation
    risk_evidence: Optional[str] = None
```

---

## 9. Proposed Database Entities and Relationships

The database is built on standard SQLite (`inventory.db`) with normalized schema design.

```mermaid
erDiagram
    PRODUCTS ||--o{ SALES_DAILY : "has daily sales"
    PRODUCTS ||--o{ INVENTORY_SNAPSHOTS : "has stock levels"
    SUPPLIERS ||--o{ PRODUCTS : "supplies"
    SUPPLIERS ||--o{ SUPPLIER_MESSAGES : "sends"
    PRODUCTS ||--o{ RECOMMENDATION_LOGS : "receives"

    PRODUCTS {
        string sku_id PK
        string name
        string category
        float unit_cost
        float holding_cost_daily
        float stockout_cost_unit
        string supplier_id FK
        int nominal_lead_time_days
    }

    SUPPLIERS {
        string supplier_id PK
        string name
        string contact_email
        float historical_on_time_rate
        string reliability_tier
    }

    SALES_DAILY {
        int id PK
        string sku_id FK
        date sale_date
        float units_sold
        float unit_price
        boolean is_imputed_zero
    }

    INVENTORY_SNAPSHOTS {
        int id PK
        string sku_id FK
        date snapshot_date
        int on_hand_stock
        int pipeline_stock
    }

    SUPPLIER_MESSAGES {
        int id PK
        string supplier_id FK
        string sku_id FK
        date sent_date
        string message_text
        string risk_status
        int extracted_delay_days
        string evidence_snippet
        boolean is_synthetic
    }

    RECOMMENDATION_LOGS {
        int id PK
        string sku_id FK
        date log_date
        string policy_name
        int on_hand_stock
        int pipeline_stock
        float reorder_point
        int recommended_quantity
        boolean reorder_triggered
        string rationale_text
    }
```

---

## 10. Recommended Project Directory Structure

```
Final year project/
├── .gitignore
├── README.md
├── requirements.txt
├── setup.py
├── docs/
│   ├── ARCHITECTURE.md                  <- This comprehensive specification
│   ├── RESEARCH_PAPER_OUTLINE.md        <- Conference paper draft & structure
│   └── DATASET_DOCUMENTATION.md         <- Dataset source, license, and preprocessing
├── data/
│   ├── raw/                             <- Immutable public datasets (never modified directly)
│   │   └── README.md                    <- Instructions to download public datasets
│   ├── processed/                       <- Cleaned, normalized CSV / Parquet files
│   ├── synthetic/                       <- Controlled synthetic supplier messages
│   └── database/
│       └── inventory.db                 <- SQLite database
├── src/
│   ├── __init__.py
│   ├── config.py                        <- System paths, random seed, simulation defaults
│   ├── data/
│   │   ├── __init__.py
│   │   ├── db.py                        <- SQLite schema creation and connection manager
│   │   ├── repository.py                <- Typed query repository
│   │   ├── ingest.py                    <- Public dataset ingestion scripts
│   │   └── preprocessor.py              <- Zero-sales filling, calendar normalization
│   ├── forecasting/
│   │   ├── __init__.py
│   │   ├── base.py                      <- Abstract forecaster interface
│   │   ├── baselines.py                 <- Naive and 7-Day Moving Average models
│   │   ├── ml_forecaster.py             <- Ridge / LightGBM regressor with lag features
│   │   ├── feature_engineering.py       <- Lags, rolling window statistics, calendar flags
│   │   └── evaluation.py                <- MAE, RMSE, non-zero MAPE, sliding backtest
│   ├── supplier_risk/
│   │   ├── __init__.py
│   │   ├── parser.py                    <- Deterministic regex & keyword extraction engine
│   │   ├── classifier.py                <- Status classifier (Confirmed / Warning / Normal)
│   │   └── synthetic_generator.py       <- Controlled delay message generator for research
│   ├── optimization/
│   │   ├── __init__.py
│   │   ├── formulas.py                  <- Safety stock, ROP, EOQ mathematical formulas
│   │   ├── policies.py                  <- Policy A, Policy B, Policy C implementations
│   │   └── simulator.py                 <- Multi-day inventory policy simulation engine
│   ├── agent/
│   │   ├── __init__.py
│   │   ├── decision_agent.py            <- Deterministic, auditable decision-making core
│   │   └── explainer.py                 <- Human-readable mathematical step-by-step rationale
│   └── dashboard/
│       ├── app.py                       <- Streamlit main dashboard application
│       ├── components/                  <- Modular dashboard views
│       │   ├── inventory_view.py
│       │   ├── forecast_view.py
│       │   ├── risk_view.py
│       │   ├── recommendation_view.py
│       │   └── experiment_view.py
│       └── utils.py                     <- Plotly theme and UI helpers
├── experiments/
│   ├── run_benchmarks.py                <- Script executing Policy A vs B vs C simulation
│   ├── configs/                         <- Experiment hyperparameter configs (YAML/JSON)
│   └── results/                         <- Raw simulation logs, metric CSVs, paper figures
└── tests/
    ├── __init__.py
    ├── test_data_ingest.py
    ├── test_forecasting.py
    ├── test_supplier_risk.py
    ├── test_optimization.py
    ├── test_decision_agent.py
    └── test_simulation_reproducibility.py
```

---

## 11. Data Ingestion and Preprocessing Workflow

```
[Raw Public Dataset]
       |
       v
1. Schema Validation (Assert date, sku_id, sales_quantity, price exist)
       |
       v
2. Calendar Regularization (Generate continuous date grid from min_date to max_date)
       |
       v
3. Left Join Sales on Grid & Zero-Fill Missing Days (Sale = 0 on non-trading/zero days)
       |
       v
4. Outlier & Negative Quantity Audit (Assert sales >= 0; handle returns transparently)
       |
       v
5. Catalogue & Supplier Metadata Linkage (Assign nominal lead time L_0, costs h, K, p)
       |
       v
6. Ingest into SQLite (Table: products, sales_daily, inventory_snapshots)
```

### 11.1 Data Integrity Rules & Separation
- **Strict Separation:** The `data/raw/` directory remains immutable and read-only. Cleaned outputs write to `data/processed/` and the SQLite database.
- **Traceable Transformations:** Every preprocessing transformation is logged with record counts and date ranges before and after cleaning.

### 11.2 Calendar Regularization, Zero Imputation, and Data Quality Boundaries
In retail transaction logs, missing dates are common because point-of-sale (POS) systems only log events when a purchase occurs. However, naively filling all missing dates with zero sales can introduce severe systematic errors. The system explicitly distinguishes between legitimate zero imputation and error-inducing conditions:

#### A. Legitimate Zero-Demand Imputation
- **Condition:** The SKU was active, the store was open and operating, and on-hand inventory was strictly greater than zero ($\text{on\_hand} > 0$), but zero customer transactions were registered.
- **Justification:** Truly represents zero customer demand. Restoring these explicit zero entries is vital for the forecasting model to learn intermittent, slow-moving, or weekday-specific demand patterns without inflating average sales.
- **System Action:** Fill missing date with `units_sold = 0` and set `is_imputed_zero = True`.

#### B. Conditions Where Zero Imputation Introduces Systematic Errors
1. **Censored Demand during Stockout Periods:**
   - *Failure Mode:* The store was open and customer demand was positive ($d_t > 0$), but on-hand stock was zero ($\text{on\_hand}_t = 0$). Observed sales were zero strictly due to lack of supply.
   - *Impact:* Treating this as zero demand causes the forecasting model to systematically underestimate true latent demand. In subsequent replenishment cycles, the agent recommends lower reorder quantities, inducing a self-reinforcing "stockout death spiral."
   - *Mitigation in Architecture:* Where historical inventory snapshots or stockout logs are available, days with zero stock are flagged as `censored_demand`. In the baseline ML model, these days are either masked from loss calculation during training or imputed with recent unconstrained rolling averages rather than raw zero.
2. **Store Closures and Trading Holidays:**
   - *Failure Mode:* The retail location or fulfillment center was closed (e.g., public holidays, inventory count days, emergency closures).
   - *Impact:* Sales were zero because consumers had no access to purchase, not because demand dropped to zero.
   - *Mitigation in Architecture:* Ingest store calendar metadata (`is_store_open`). Dates where the facility was closed are not imputed as zero demand days; they are explicitly excluded or modeled with a `store_closed` calendar binary feature.
3. **Pre-Introduction and Post-Discontinuation Dates:**
   - *Failure Mode:* Imputing zeros prior to an item's product launch date or following its permanent delisting.
   - *Impact:* Heavily dilutes historical mean demand and artificially inflates demand variance ($\sigma_D$).
   - *Mitigation in Architecture:* Calendar regularization is strictly bounded between the SKU's first observed sale date ($\text{first\_sale\_date}$) and last active date ($\text{last\_sale\_date}$).

---

## 12. Demand Forecasting and Model Evaluation Workflow

### 12.1 Target and Horizon
- **Target:** Product-level daily units sold $y_t$.
- **Forecast Horizon:** Rolling 7-day multi-step forecast $\hat{\mathbf{y}}_{t+1:t+7} = [\hat{y}_{t+1}, \hat{y}_{t+2}, \dots, \hat{y}_{t+7}]$.

### 12.2 Models Implemented
1. **Naive Baseline:** $\hat{y}_{t+k} = y_{t}$ (or seasonal naive $\hat{y}_{t+k} = y_{t+k-7}$).
2. **Moving Average Baseline ($MA_7$):** $\hat{y}_{t+k} = \frac{1}{7} \sum_{i=0}^{6} y_{t-i}$.
3. **Tabular Machine Learning Model:** Ridge Regression or LightGBM regressor using:
   - Autoregressive lags: $y_{t-1}, y_{t-2}, y_{t-3}, y_{t-7}, y_{t-14}, y_{t-21}$.
   - Rolling window stats: 7-day rolling mean, 7-day rolling standard deviation, 14-day rolling mean.
   - Calendar features: Day of week ($0 \dots 6$), is_weekend ($0 / 1$), day of month ($1 \dots 31$), month ($1 \dots 12$).

### 12.3 Chronological Validation (Leakage Prevention)
Randomized k-fold cross-validation is **strictly prohibited** for time-series data because it leaks future trends into past predictions. The system uses **Chronological Expanding / Rolling Window Splits**:
```
Fold 1: Train [Month 1 - 6]   --> Validate [Month 7]
Fold 2: Train [Month 1 - 7]   --> Validate [Month 8]
Test:   Train [Month 1 - 10]  --> Final Out-of-Sample Test [Month 11 - 12]
```

### 12.4 Evaluation Metrics
Let $y_i$ be true demand and $\hat{y}_i$ be predicted demand for $i = 1, \dots, N$:
- **Mean Absolute Error (MAE):**
  $$\text{MAE} = \frac{1}{N} \sum_{i=1}^N |y_i - \hat{y}_i|$$
- **Root Mean Squared Error (RMSE):**
  $$\text{RMSE} = \sqrt{\frac{1}{N} \sum_{i=1}^N (y_i - \hat{y}_i)^2}$$
- **Non-Zero Mean Absolute Percentage Error (Filtered MAPE):**
  $$\text{MAPE}_{\text{nz}} = \frac{1}{|I_{\text{nz}}|} \sum_{i \in I_{\text{nz}}} \left| \frac{y_i - \hat{y}_i}{y_i} \right| \times 100\%, \quad \text{where } I_{\text{nz}} = \{i \mid y_i > 0\}$$
  *Note:* Conventional MAPE is mathematically undefined when $y_i = 0$ (division by zero). Filtered MAPE evaluates percentage accuracy exclusively on days with non-zero sales, preventing division-by-zero artifacts.

### 12.5 Forecast Horizon vs. Supplier Lead Time Dynamics ($L_{\text{eff}} > 7$ Days)
A critical operational challenge occurs when an item's effective lead time $L_{\text{eff}} = L_0 + \Delta L$ exceeds the 7-day forecast horizon produced by the machine learning model.

#### A. Chosen Practical and Defensible Method: Hybrid Horizon Extrapolation
To balance academic defensibility with our strict three-week implementation timeline, the system handles lead times exceeding 7 days via a two-tier aggregation:
1. **Case 1: Lead Time Within Forecast Horizon ($L_{\text{eff}} \le 7$ days):**
   Lead Time Demand ($\text{LTD}$) is calculated directly as the exact sum of daily point forecasts:
   $$\text{LTD}_{\text{forecast}} = \sum_{k=1}^{L_{\text{eff}}} \hat{y}_{t+k}$$
2. **Case 2: Lead Time Exceeds Forecast Horizon ($L_{\text{eff}} > 7$ days):**
   The system utilizes the full 7-day dynamic predictions for the first week, and extrapolates the remaining $(L_{\text{eff}} - 7)$ days using the expected daily rate $\bar{d}_7$ established by the 7-day model:
   $$\bar{d}_7 = \frac{1}{7} \sum_{k=1}^7 \hat{y}_{t+k}$$
   $$\text{LTD}_{\text{forecast}} = \sum_{k=1}^7 \hat{y}_{t+k} + (L_{\text{eff}} - 7) \times \bar{d}_7$$

#### B. Documented Limitations & Justification for Academic Defense
- **Limitations:**
  - *Stationarity Assumption Beyond Day 7:* The method assumes that expected daily demand beyond the first week stabilizes around the mean of the first week's forecast, neglecting long-horizon trend inflection points.
  - *Loss of Intra-Week Seasonality:* While days 1 to 7 preserve exact day-of-week patterns (e.g., weekend shopping surges), days 8 to $L_{\text{eff}}$ smooth over daily fluctuations.
  - *Error Growth:* Forecast uncertainty increases over longer horizons; accumulating standard 1-day residual variance $\sigma_e^2$ across $L_{\text{eff}}$ provides a robust baseline, but may slightly underestimate compounding variance for very long horizons ($L_{\text{eff}} > 21$).
- **Justification for Three-Week Engineering Scope:**
  - Developing separate Direct Multi-Step regressors for horizons $H \in \{8, \dots, 30\}$ would require training and maintaining 30 distinct models per SKU, exponentially increasing training time and introducing significant potential for code bugs.
  - The hybrid extrapolation strategy cleanly decouples the 7-day tactical forecast from the lead time horizon, maintaining high accuracy during the critical immediate replenishment window while remaining transparent, robust, and computationally lightweight.

---

## 13. Supplier Risk Analysis Workflow

### 13.1 Real-World Reality vs. Experimental Rigor
Public retail demand datasets (e.g., Kaggle Store Sales, Online Retail II) record sales transactions but **do not include unstructured supplier communication logs**.
To maintain total academic integrity:
1. We will **never fabricate claims** that our supplier messages are proprietary corporate emails.
2. We employ a **dual-channel approach**:
   - **Synthetic Message Generator with Controlled Perturbations:** Generates realistic logistics messages injected with known delay distributions. Each synthetic message is explicitly flagged with `is_synthetic = True`.
   - **Deterministic NLP Information Extraction Engine:** Parses both real supplier emails (if provided by users) and generated message logs, extracting delay duration $\Delta L$, status, and exact textual evidence.

### 13.2 Message Parser Architecture & Risk Taxonomy
The parser uses a fast, reproducible **Rule-Based Regex & Semantic Keyword Pipeline** (with zero cloud API cost):
- **Delay Pattern Extraction:**
  - Regex patterns matching explicit numerical statements such as:
    - `"delayed by (\d+) days"`
    - `"delay of (\d+) (?:business |working )?days"`
    - `"postponed (?:until|by) (\d+) days"`
    - `"delivery scheduled (\d+) days later than expected"`
- **Strict Risk Classification Rules:**
  1. **`CONFIRMED_DELAY`:**
     - *Criteria:* Text explicitly states a positive integer delay duration $\Delta L > 0$.
     - *Parameters Assigned:* `is_delay_confirmed = True`, `reported_delay_days = ΔL`, `lead_time_variance = 0.0`, `variance_source = "NONE"`.
     - *Decision Action:* Deterministically increases effective lead time to $L_{\text{eff}} = L_0 + \Delta L$.
  2. **`POTENTIAL_DISRUPTION`:**
     - *Criteria:* Message contains disruption triggers (`"port congestion"`, `"customs inspection"`, `"bad weather"`, `"strike"`, `"supply bottleneck"`, `"transport capacity shortage"`) **without** an explicit numerical delay duration.
     - *Strict Negative Rule:* The system **never** invents an arbitrary fixed delay duration (e.g., arbitrarily assigning 2 days). Doing so would be mathematically ungrounded and academically indefensible.
     - *Parameters Assigned:* `is_delay_confirmed = False`, `reported_delay_days = None`, `lead_time_variance = σ_L^2 > 0.0` (in $\text{days}^2$), `variance_source = "EMPIRICAL_HISTORICAL"` or `"CONFIGURED_EXPERIMENTAL_TIER"`.
     - *Decision Action:* Maintains nominal base lead time $L_0$ for lead-time demand, but expands safety stock via the lead-time variability term $\bar{d}_{\text{forecast}}^2 \cdot \sigma_L^2$ in the bivariate convolution formula.
  3. **`NORMAL_STATUS`:**
     - *Criteria:* Message confirms standard order progress (`"order dispatched"`, `"on schedule"`, `"in transit"`, `"expected on time"`).
     - *Parameters Assigned:* `is_delay_confirmed = False`, `reported_delay_days = 0`, `lead_time_variance = 0.0`, `variance_source = "NONE"`.
     - *Decision Action:* Standard forecast-driven replenishment under nominal lead time $L_0$.
  4. **`UNCLASSIFIED`:**
     - *Criteria:* Unmodeled or ambiguous communication text where neither delay, disruption, nor explicit normal status indicators are detected.
     - *Strict Conservative Rule:* The system **never** defaults ambiguous correspondence to `NORMAL_STATUS`, as doing so would treat unmodeled risks as proof of zero supplier disruption.
     - *Parameters Assigned:* `is_delay_confirmed = False`, `reported_delay_days = None`, `lead_time_variance = σ_L^2 > 0.0` (in $\text{days}^2$, defaulting to configured moderate tier $\sigma_L^2 = 4.0$ or empirical variance), `variance_source = "CONFIGURED_EXPERIMENTAL_TIER"` or `"EMPIRICAL_HISTORICAL"`.
     - *Decision Action:* Downstream Policy C maintains nominal lead time $L_0$ but retains safety buffer via $\sigma_L^2 > 0.0$, protecting inventory against unassessed operational risk.

### 13.3 Synthetic Disruption Generation & Uncertainty Handling in Simulation
To rigorously evaluate Policy C during controlled experiments where real email archives are unavailable:
- **Generative Process for Synthetic Scenarios:**
  - **Disruption Occurrence:** At order placement or in-transit review, an alert event occurs with probability $p_{\text{event}}$ (e.g., $15\%$).
  - **Notice Type Splitting:**
    - With probability $p_{\text{explicit}} = 0.60$, the generator emits a `CONFIRMED_DELAY` message template with explicit delay drawn from $\Delta L_{\text{true}} \sim \text{DiscreteUniform}(1, 4)$ days.
    - With probability $1 - p_{\text{explicit}} = 0.40$, the generator emits a `POTENTIAL_DISRUPTION` message template without numerical figures.
  - **Ground-Truth Realization:**
    - For `CONFIRMED_DELAY`, the shipment arrives exactly at $t + L_0 + \Delta L_{\text{true}}$.
    - For `POTENTIAL_DISRUPTION`, the true operational delay is realized stochastically from a latent distribution $\Delta L_{\text{true}} \sim \text{TruncatedPoisson}(\lambda=2.0, \max=6)$, while the inventory agent only observes the qualitative alert and uncertainty parameter $\sigma_L^2$.
- **Auditability:** Every generated message records its seed, true latent parameters, rendered text, extracted signal, and actual delivery date.

### 13.4 Implementable Lead-Time Variance Selection Rule ($\sigma_L^2$)
When a message indicates a `POTENTIAL_DISRUPTION`, Policy C requires an estimate of lead-time variance $\sigma_L^2$ (units: $\text{days}^2$). To make this fully implementable, reproducible, and academically defensible:

#### A. Primary Selection Rule: Measured Historical Empirical Variance
- **Condition:** Reliable historical records of past delivery completions exist for the supplier ($N \ge 5$ observed shipments).
- **Formula:**
  $$\sigma_{L, \text{empirical}}^2 = \frac{1}{N - 1} \sum_{i=1}^N (L_i - L_0)^2 \quad (\text{days}^2)$$
  where $L_i$ is actual recorded lead time for past shipment $i$, and $L_0$ is nominal lead time.
- **Provenance Tag:** `variance_source = "EMPIRICAL_HISTORICAL"`.

#### B. Fallback Selection Rule: Configured Experimental Risk-Tier Assumption
- **Condition:** Insufficient historical records ($N < 5$ or cold-start simulated suppliers).
- **Method:** The system selects an explicit, configurable risk-tier parameter from `src/config.py`:
  - `TIER_LOW_DISRUPTION`: $\sigma_L^2 = 1.0\text{ days}^2$ (standard deviation $\sigma_L = 1.0\text{ day}$)
  - `TIER_MODERATE_DISRUPTION` (Default): $\sigma_L^2 = 4.0\text{ days}^2$ (standard deviation $\sigma_L = 2.0\text{ days}$)
  - `TIER_SEVERE_DISRUPTION`: $\sigma_L^2 = 9.0\text{ days}^2$ (standard deviation $\sigma_L = 3.0\text{ days}$)
- **Provenance Tag:** `variance_source = "CONFIGURED_EXPERIMENTAL_TIER"`.
- **Integrity Enforcement:** Assumed values are explicitly badged in the UI and experimental tables as `[SIMULATION ASSUMPTION]` and are never presented as empirical measurements.

#### C. How Selected Variance Enters Policy C Safety Stock
The parameter $\sigma_L^2$ directly enters Policy C's bivariate convolution formula:
$$SS_{C, \text{disruption}} = Z \times \sqrt{L_0 \cdot \sigma_e^2 + \bar{d}_{\text{forecast}}^2 \cdot \sigma_L^2}$$
Dimensional check:
- $L_0 \cdot \sigma_e^2$: $\text{days} \times (\text{units}/\text{day})^2 = \text{units}^2/\text{day}$ (or under daily variance, $\text{units}^2$).
- $\bar{d}_{\text{forecast}}^2 \cdot \sigma_L^2$: $(\text{units}/\text{day})^2 \times \text{days}^2 = \text{units}^2$.
Both terms are dimensionally consistent in $\text{units}^2$; their sum under the square root yields $\text{units}$, scaled by dimensionless $Z$.

---

## 14. Inventory Optimization Formulas and Assumptions

### 14.1 Classical Cost Model Parameters
- $K$: Fixed administrative ordering cost per replenishment order (\$/order).
- $c$: Unit purchase cost (\$/unit).
- $h$: Unit holding cost per unit per day (\$/unit/day), where $h = \frac{i \times c}{365}$ ($i$ is annual carrying cost rate, e.g., $20\%$).
- $p$: Unit stockout penalty cost (\$/unit short).
- $L_0$: Nominal supplier lead time in days.
- $\Delta L$: Extracted confirmed supplier delay in days ($0$ if normal).
- $L_{\text{eff}} = L_0 + \Delta L$: Effective deterministic lead time under confirmed delay.
- $Z$: Normal distribution inverse CDF value for target cycle service level (e.g., $Z = 1.645$ for $95\%$ service level).

### 14.2 Precise Mathematical Variable Definitions
To prevent mathematical ambiguity across the architecture, the following distinct variables are established:
- $\sigma_D$: **Historical Daily Demand Standard Deviation** (units/day). Measures raw empirical dispersion of daily sales around the static historical mean $\bar{D}_{\text{hist}}$.
- $\sigma_e$: **Forecast Residual Standard Deviation (Validation RMSE)** (units/day). Measures the standard error of the forecasting model ($\sqrt{\frac{1}{M}\sum (y - \hat{y})^2}$). Represents remaining demand uncertainty *after* conditioning on model predictions ($\sigma_e \le \sigma_D$ for any model outperforming the historical mean).
- $\sigma_L$: **Supplier Lead Time Standard Deviation** (days). Measures upstream delivery lead time dispersion around nominal lead time $L_0$.
- $\bar{D}_{\text{hist}}$: **Static Historical Daily Mean Demand** (units/day).
- $\bar{d}_{\text{forecast}}$: **Forecasted Daily Average Demand over Lead Time** (units/day), defined as $\frac{1}{L_{\text{eff}}} \text{LTD}_{\text{forecast}}$.
- $\text{LTD}_{\text{forecast}}$: **Cumulative Forecasted Demand over Lead Time** (units), computed via Section 12.5.
- $L_0$: **Nominal Supplier Lead Time** (days).
- $\Delta L$: **Confirmed Supplier Delay** (days; 0 if normal).
- $L_{\text{eff}} = L_0 + \Delta L$: **Effective Deterministic Lead Time** under confirmed delay.

### 14.3 Safety Stock Formulations & Theoretical Assumptions

#### Theoretical Assumptions:
1. **Normality:** Lead time demand and forecast residuals follow an approximate normal distribution $\mathcal{N}(\mu, \sigma^2)$.
2. **Independence:** Daily demand forecast errors across successive days are mutually uncorrelated; customer demand and supplier lead times are mutually independent.
3. **Lost Sales Paradigm:** Unmet demand during a stockout is lost (customers turn to competitors) and does not accumulate as a backlog.

#### Policy-Specific Mathematical Formulations:

##### Policy A: Fixed-Threshold Replenishment (Static Benchmark)
- *Assumptions:* Nominal lead time $L_0$ is assumed constant ($\sigma_L = 0$). Demand is treated as a stationary stochastic process around static historical mean $\bar{D}_{\text{hist}}$.
- *Safety Stock:*
  $$SS_A = Z \times \sqrt{L_0} \times \sigma_D$$
- *Reorder Point:*
  $$ROP_A = (\bar{D}_{\text{hist}} \times L_0) + SS_A$$

##### Policy B: Forecast-Driven Replenishment (Dynamic Demand Benchmark)
- *Assumptions:* Nominal lead time $L_0$ is assumed constant ($\sigma_L = 0$). Demand is dynamically predicted using the 7-day ML forecaster; remaining demand uncertainty is governed exclusively by forecast error variance $\sigma_e^2$.
- *Safety Stock:*
  $$SS_B = Z \times \sqrt{L_0} \times \sigma_e$$
- *Reorder Point:*
  $$ROP_B = \text{LTD}_{\text{forecast}}(L_0) + SS_B$$

##### Policy C: Forecast-Driven with Supplier Delay Adaptation (Proposed System)
Policy C adapts to incoming supplier risk signals dynamically:

- **Case C.1: Confirmed Delay ($\Delta L$ explicitly stated with certainty):**
  - *Assumptions:* Upstream lead time shifts deterministically to $L_{\text{eff}} = L_0 + \Delta L$. Because the delay duration is known with certainty for this order cycle, the lead time variance for this cycle is zero ($\sigma_L = 0$).
  - *Safety Stock:*
    $$SS_{C, \text{confirmed}} = Z \times \sqrt{L_{\text{eff}}} \times \sigma_e$$
  - *Reorder Point:*
    $$ROP_{C, \text{confirmed}} = \text{LTD}_{\text{forecast}}(L_{\text{eff}}) + SS_{C, \text{confirmed}}$$

- **Case C.2: Potential Disruption (Uncertain disruption alert without explicit duration):**
  - *Assumptions:* Lead time is stochastic. Expected lead time remains nominal $L_0$, but upstream disruption induces positive lead-time variance $\sigma_L^2 > 0$ (derived from historical supplier variance or tier parameter).
  - *Safety Stock (Bivariate Convolution):*
    $$SS_{C, \text{disruption}} = Z \times \sqrt{L_0 \cdot \sigma_e^2 + \bar{d}_{\text{forecast}}^2 \cdot \sigma_L^2}$$
  - *Reorder Point:*
    $$ROP_{C, \text{disruption}} = \text{LTD}_{\text{forecast}}(L_0) + SS_{C, \text{disruption}}$$

### 14.4 Suggested Order Quantity ($Q^*$)
Using the Economic Order Quantity (EOQ) framework to minimize the sum of ordering setup costs and holding costs:
$$Q^* = \max\left( Q_{\text{min}}, \; \sqrt{\frac{2 \times K \times (\bar{d}_{\text{forecast}} \times 365)}{h}} \right)$$
When a reorder is triggered ($IP \le ROP$), the recommended order quantity is:
$$Q_{\text{recommended}} = \lceil Q^* \rceil$$

### 14.5 Policy Comparison Matrix

| Dimension | Policy A (Fixed-Threshold) | Policy B (Forecast-Driven) | Policy C (Forecast + Delay Adaptation) |
| :--- | :--- | :--- | :--- |
| **Demand Model** | Static historical mean $\bar{D}_{\text{hist}}$ | Dynamic 7-day ML forecast $\hat{\mathbf{y}}_{t+1:t+7}$ | Dynamic 7-day ML forecast $\hat{\mathbf{y}}_{t+1:t+7}$ |
| **Lead Time Horizon** | Constant nominal $L_0$ | Constant nominal $L_0$ | Dynamic $L_{\text{eff}} = L_0 + \Delta L$ (Confirmed) or $L_0$ (Disruption) |
| **Uncertainty Driver** | Demand variance $\sigma_D^2$ | Forecast error variance $\sigma_e^2$ | Confirmed: $L_{\text{eff}} \sigma_e^2$; Disruption: $L_0 \sigma_e^2 + \bar{d}^2 \sigma_L^2$ |
| **Supplier Signal Use** | Ignored | Ignored | Actively processed to adapt ROP and SS |

---

## 15. Decision-Agent Workflow

The Decision Agent operates deterministically to eliminate any chance of arbitrary hallucinations. It executes the following 5-step audit procedure:

```
Step 1: Input Validation
        Verify SKU existence, current on_hand >= 0, pipeline >= 0, valid forecast vector.

Step 2: Supplier Signal Ingestion
        Extract latest message for supplier. Determine status, is_delay_confirmed, ΔL, and σ_L^2.

Step 3: Calculation Execution
        If policy == "Policy A":
            LTD = D_hist * L_0
            SS  = Z * sqrt(L_0) * σ_D
            ROP = LTD + SS
        Else If policy == "Policy B":
            LTD = LTD_forecast(L_0)
            SS  = Z * sqrt(L_0) * σ_e
            ROP = LTD + SS
        Else If policy == "Policy C":
            If is_delay_confirmed: # CONFIRMED_DELAY with explicit ΔL > 0
                L_eff = L_0 + ΔL
                LTD   = LTD_forecast(L_eff)
                SS    = Z * sqrt(L_eff) * σ_e
                ROP   = LTD + SS
            Else If status in (POTENTIAL_DISRUPTION, UNCLASSIFIED): # Unconfirmed duration or unclassified risk, σ_L^2 > 0.0
                LTD   = LTD_forecast(L_0)
                SS    = Z * sqrt(L_0 * σ_e^2 + d_bar^2 * σ_L^2)
                ROP   = LTD + SS
            Else: # NORMAL_STATUS (is_delay_confirmed is False, ΔL == 0, σ_L^2 == 0.0)
                LTD   = LTD_forecast(L_0)
                SS    = Z * sqrt(L_0) * σ_e
                ROP   = LTD + SS

        Compute Inventory Position: IP = on_hand + pipeline

Step 4: Decision Evaluation
        If IP <= ROP:
            should_reorder = True
            order_qty = ceil(EOQ)
        Else:
            should_reorder = False
            order_qty = 0

Step 5: Audit Log & Rationale Generation
        Assemble formatted mathematical justification string detailing every term.
```

---

## 16. Research Experiment Design

### 16.1 Canonical Daily Simulation Event Sequence
To ensure rigorous experimental fairness and prevent lookahead bias, all three policies (A, B, C) are simulated across the exact same historical test horizon using a strictly defined five-phase daily event sequence:

```
For each simulation day t in [1 ... T]:

    Phase 1: Morning (08:00) - Shipment Arrivals
        - Identify pipeline orders scheduled to arrive on day t (order_date + L_actual == t).
        - Add arriving quantities to on-hand inventory:
          on_hand_t = ending_stock_{t-1} + arriving_units_t
        - Remove arrived units from pipeline_stock.

    Phase 2: Mid-Day (12:00) - Demand Realization & Customer Fulfillment
        - Observe true customer demand d_t from historical test dataset.
        - Fulfill demand from available on-hand stock:
          sales_t = min(on_hand_t, d_t)
          unmet_demand_t = max(0, d_t - on_hand_t)
          ending_stock_t = on_hand_t - sales_t
        - (Lost Sales Assumption: unmet_demand_t is permanently lost and does not backlog).

    Phase 3: Afternoon (16:00) - Information Ingestion & Forecasting
        - Ingest any supplier messages timestamped <= day t.
        - Generate rolling 7-day demand forecast strictly using historical sales up to day t.
          (Zero future-data leakage: records for t' > t are strictly inaccessible).

    Phase 4: End-of-Day (18:00) - Inventory Position & Replenishment Decision
        - Calculate Inventory Position: IP_t = ending_stock_t + pipeline_stock_t.
        - Evaluate Policy Rule (Policy A, B, or C) to compute ROP_t and Q_t:
          If IP_t <= ROP_t:
              Place order of size Q_t = ceil(EOQ).
              Determine actual lead time L_actual (nominal L_0 + realized delay).
              Schedule shipment arrival on day: arrival_day = t + L_actual.
              pipeline_stock_t += Q_t
          Else:
              No order placed (Q_t = 0).

    Phase 5: Night (23:59) - Cost Accounting & Auditing
        - Accrue daily holding cost:    C_hold = ending_stock_t * h
        - Accrue daily stockout penalty: C_stockout = unmet_demand_t * p
        - Accrue order setup cost:       C_order = (K if Q_t > 0 else 0)
        - Accrue total daily cost:       C_total = C_hold + C_stockout + C_order
        - Append state snapshot (t, SKU, on_hand, pipeline, sales, unmet, costs) to ledger.
```

### 16.2 Evaluation Metrics Matrix
At the conclusion of the simulation, the three policies are benchmarked across five key metrics:
1. **Total Stockout Incidents:** Count of days where customer demand exceeded available stock ($d_t > \text{on\_hand}_t$).
2. **Total Unmet Demand (Units):** $\sum_{t=1}^T \text{unmet\_demand}_t$.
3. **Average Daily On-Hand Inventory:** $\frac{1}{T} \sum_{t=1}^T \text{ending\_stock}_t$.
4. **Service Level (Fill Rate):**
   $$\text{Fill Rate} = \left( 1 - \frac{\sum_{t=1}^T \text{unmet\_demand}_t}{\sum_{t=1}^T d_t} \right) \times 100\%$$
5. **Total Inventory Operating Cost:**
   $$\text{Total Cost} = \sum_{t=1}^T \Big( C_{\text{hold}, t} + C_{\text{stockout}, t} + C_{\text{order}, t} \Big)$$

---

## 17. Testing Strategy: Behavioral Correctness & Invariance

While an $\ge 80\%$ code coverage metric is maintained as an engineering hygiene target, **testing prioritizes behavioral correctness, mathematical invariance, data leakage prevention, and simulation parity over superficial line coverage**.

### 17.1 Critical Behavioral Test Suites

| Test Suite | Implementation File | Primary Behavioral Assertions & Invariance Proofs |
| :--- | :--- | :--- |
| **Data Leakage & Chronology** | `tests/test_forecasting_leakage.py` | - **Temporal Isolation Test:** Assert forecaster trained up to date $t$ throws an error or raises an assertion if any feature accesses $t+1 \dots T$.<br/>- **Feature Lag Invariance:** Assert rolling features at $t$ only aggregate dates $\le t$. |
| **Forecasting Correctness** | `tests/test_forecasting_models.py` | - **Horizon Vector Shape:** Assert exact 7-day point forecast output.<br/>- **Metric Verification:** Assert MAE and RMSE match closed-form manual vectors.<br/>- **Filtered MAPE Invariance:** Assert days with $y_i=0$ do not trigger `ZeroDivisionError` and are correctly filtered. |
| **Supplier Risk Parsing** | `tests/test_supplier_risk_parser.py` | - **Confirmed Delay Extraction:** Assert explicit delay text (e.g., "delayed by 3 days") returns $\Delta L = 3$, `is_delay_confirmed = True`, $\sigma_L^2 = 0.0$, `variance_source = "NONE"`.<br/>- **Uncertain Disruption Integrity:** Assert qualitative alert text returns `is_delay_confirmed = False`, `reported_delay_days = None`, and assigns $\sigma_L^2 > 0.0$ via empirical history ($N \ge 5$) or configured tier fallback without assigning an arbitrary delay duration.<br/>- **Normal Notice:** Assert standard confirmation text yields `reported_delay_days = 0`, `is_delay_confirmed = False`, $\sigma_L^2 = 0.0$, `variance_source = "NONE"`. |
| **Mathematical Formulas** | `tests/test_optimization_formulas.py` | - **Analytical Edge Cases:** Hand-computed vector validation of $SS_A, SS_B, SS_{C1}, SS_{C2}$, $ROP$, and EOQ.<br/>- **Invariance Properties:** Assert $SS_B \le SS_A$ whenever $\sigma_e \le \sigma_D$.<br/>- **Non-Negativity:** Assert order quantities and safety stocks are non-negative for zero/extreme inputs. |
| **Simulation Parity** | `tests/test_simulation_parity.py` | - **Morning Arrival Precedence:** Assert stock arriving on day $t$ is fully available to satisfy customer demand on day $t$.<br/>- **Initial State Parity:** Assert Policies A, B, and C start with identical random seeds, identical initial inventory, and receive identical customer demand traces.<br/>- **Lost Sales Accounting:** Assert unmet demand does not carry forward as backorders. |
| **Decision Agent Audit** | `tests/test_decision_agent.py` | - **Deterministic Execution:** Assert two successive calls with identical input yield identical recommendation dataclasses.<br/>- **Audit Trail Proof:** Assert rationale string contains exact numerical values matching calculated ROP, SS, and EOQ. |

---

## 18. Potential Technical Risks and Mitigations

| # | Technical / Academic Risk | Severity | Concrete Mitigation Strategy |
| :--- | :--- | :--- | :--- |
| **R-01** | **Future Data Leakage in Forecasting** | High | Use rolling historical cutoff dates. Feature creation pipeline functions exclusively on $t' \le t$. Validated via automated unit tests. |
| **R-02** | **Zero-Demand Division by Zero in MAPE** | Medium | Implement `Filtered MAPE` ($y > 0$). Standardize on MAE and RMSE as primary comparative evaluation metrics. |
| **R-03** | **Unavailability of Real Supplier Messages** | Medium | Acknowledge this openly in the paper. Deploy a parameter-controlled synthetic message simulator with explicit `is_synthetic` audit tags. |
| **R-04** | **Unrealistic Model Complexity Overfitting** | High | Use robust, interpretable tabular models (Ridge Regression, LightGBM) instead of high-parameter deep neural networks or heavy LLMs. |
| **R-05** | **Policy C Not Beating Policy A or B** | Academic | Acknowledge that in low-volatility scenarios, complex adjustments may increase holding costs. Document trade-offs honestly without tampering with data. |
| **R-06** | **Scope Creep / Incomplete Deliverables** | High | Strictly follow the 3-week roadmap. Keep the core modular and deliver functional prototypes before adding cosmetic UI elements. |

---

## 19. Three-Week Implementation Roadmap

```mermaid
gantt
    title Three-Week Development Roadmap (Two-Member Team)
    dateFormat  YYYY-MM-DD
    section Week 1: Data & Foundations
    Dataset selection & clean schema setup   :w1_1, 2026-10-13, 2d
    SQLite DB & Repository implementation    :w1_2, after w1_1, 2d
    Baseline forecasting (Naive, MA7)        :w1_3, after w1_2, 2d
    Evaluation metrics & test suite setup    :w1_4, after w1_3, 1d

    section Week 2: ML & Optimization
    Tabular ML Forecaster (Ridge/LightGBM)   :w2_1, 2026-10-20, 2d
    Supplier Risk Regex/NLP Parser           :w2_2, after w2_1, 2d
    Inventory Optimization Engine (ROP/EOQ)  :w2_3, after w2_2, 2d
    Decision Agent core & explanation logic  :w2_4, after w2_3, 1d

    section Week 3: Sim, UI & Paper
    Policy Simulator (Policies A, B, C)      :w3_1, 2026-10-27, 2d
    Streamlit Dashboard & Plotly charts      :w3_2, after w3_1, 2d
    Benchmarking experiments & result logs   :w3_3, after w3_2, 1d
    Research Paper draft & viva preparation  :w3_4, after w3_3, 2d
```

### Detailed Work Distribution (2-Member Team)
- **Member 1 (ML & Optimization Lead):**
  - Week 1: Historical data preprocessing, calendar regularization, baseline forecasters.
  - Week 2: Feature engineering, Ridge/LightGBM model training, inventory optimization formulas.
  - Week 3: Simulation engine implementation, multi-policy experiment execution, results tables.
- **Member 2 (Software Architect & UI/NLP Lead):**
  - Week 1: SQLite schema design, repository pattern, unit test framework setup.
  - Week 2: Supplier risk parser (regex + classifier), decision agent explainability formatter.
  - Week 3: Streamlit dashboard development, Plotly interactive visualizations, paper methodology writing.

---

## 20. Acceptance Criteria for Project Completion

The project is considered complete and ready for academic submission and defense when:
- [ ] **AC-01 (Data Storage):** SQLite database initializes cleanly, populates tables from a public retail dataset, and enforces foreign key integrity.
- [ ] **AC-02 (Demand Forecasting):** Produces 7-day daily forecasts for selected SKUs. Naive, MA7, and ML models are evaluated with MAE and RMSE across an out-of-sample test split.
- [ ] **AC-03 (Supplier Risk):** Supplier message parser extracts delay durations $\Delta L$ and classifies messages into Confirmed Delay, Potential Disruption, or Normal with zero paid API calls.
- [ ] **AC-04 (Optimization):** ROP, Safety Stock, and EOQ formulas compute accurately for all three policies with test assertions.
- [ ] **AC-05 (Decision Agent):** Generates structured recommendations accompanied by deterministic, mathematically verifiable explanations.
- [ ] **AC-06 (Simulation Engine):** Simulates Policies A, B, and C over identical test demand sequences and outputs comparative metrics (stockouts, fill rate, holding cost, total cost).
- [ ] **AC-07 (Dashboard):** Streamlit UI runs locally via `streamlit run src/dashboard/app.py`, displays all 5 key views, and labels data provenance.
- [ ] **AC-08 (Testing):** All `pytest` tests pass cleanly with $\ge 80\%$ code coverage on core logic.
- [ ] **AC-09 (Research Documentation):** A conference-ready research paper draft is prepared detailing problem formulation, system architecture, experimental results, and limitations.
