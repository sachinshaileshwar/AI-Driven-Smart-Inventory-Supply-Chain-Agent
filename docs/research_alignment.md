# Research Paper – Architecture – Implementation Alignment Audit

**Project:** AI-Driven Smart Inventory & Supply Chain Agent  
**Reference Document:** Research Paper: *"AI-Driven Smart Inventory and Supply Chain Agent: Integrating Demand Forecasting and Supplier Risk Analysis for Intelligent Inventory Optimization"*  
**Audit Date:** November 14, 2026  
**Status:** Audit Completed; Awaiting Review

---

## 1. Executive Summary & Document Inspection (Step 1)

### 1.1 Physical Inspection of Reference Documents
- **Research Paper PDF Search:** A full filesystem search (`find . -name "*.pdf"`) was performed across the workspace. **No research paper PDF file is present in the workspace.**
- **Existing Research Documentation in Workspace:**
  - `docs/RESEARCH_PAPER_OUTLINE.md`: Conference working outline and initial methodology specification.
  - `docs/ARCHITECTURE.md` (and root `ARCHITECTURE.md`): Authoritative system architecture, mathematical derivations, database entity-relationship models, and sprint roadmaps.
  - `docs/DATASET_DOCUMENTATION.md`: Public dataset provenance, UCI Online Retail schema, zero-imputation boundaries, and evaluation splits.
  - `README.md`: Project summary, setup, test results (189 passing tests), and execution CLI.
- **Reference Integrity Policy:** Because the physical compiled PDF is not present in the workspace, this audit strictly adheres to the stated capabilities and scope described in the prompt and the authoritative specification documents (`ARCHITECTURE.md` and `RESEARCH_PAPER_OUTLINE.md`). No paper contents are fabricated or assumed beyond these documented sources.

---

## 2. Research Capabilities & Scope Extraction (Step 2)

From the research formulation, 9 core research capabilities are required:

1. **Historical sales and inventory data collection:** Ingesting transactional sales and inventory positions into normalized structured tables.
2. **Data preprocessing and integration:** Calendar regularization, zero-sales filling, handling censored demand during stockouts, and schema synchronization.
3. **ML-based product demand forecasting:** Multi-step forward 7-day daily demand forecasting comparing classical baselines (Naive, MA7) with regularized machine learning regressors (Ridge Regression) using rolling lag and calendar features under chronological validation (no lookahead leakage).
4. **NLP-based supplier email and market report analysis:** Parsing unstructured supplier correspondence to extract delivery risk status and explicit numerical delay durations ($\Delta L$).
5. **LLM-supported information extraction and procurement insights:** Advanced semantic extraction from complex commercial documents, market reports, and narrative procurement reasoning.
6. **Supply-chain risk detection:** Classifying supplier delivery risk into strict taxonomic states (`CONFIRMED_DELAY`, `POTENTIAL_DISRUPTION`, `NORMAL_STATUS`, `UNCLASSIFIED`), preserving clause evidence, and attributing lead-time variance ($\sigma_L^2$).
7. **Inventory optimization and intelligent reorder recommendations:** Calculating dynamic safety stock ($SS$), reorder points ($ROP$), economic order quantity ($EOQ$), and replenishment quantities ($Q^*$) across Policy A (Fixed-Threshold), Policy B (Forecast-Driven), and Policy C (Forecast + Delay Adaptation).
8. **Interactive dashboard and analytical reports:** Multi-page enterprise UI with KPI overview, filterable inventory management, time-series forecast visualizations, risk monitoring, and mathematical recommendation audit cards.
9. **Evaluation of forecasting, supplier information extraction, risk detection, procurement recommendations, and processing efficiency:** Measuring empirical metrics (MAE, RMSE, Filtered MAPE, runtime latency, simulation cost savings, fill rate, and stockout reduction).

---

## 3. Alignment Matrix (Step 3)

| # | Research Capability | Expected Functionality (Paper / Architecture) | Existing Project Files | Status | Missing Work / Discrepancies | Recommended Action |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **1** | **Historical sales & inventory data collection** | Ingest transactional sales records, link to product catalogue, and store snapshots in a relational database. | `src/data/ingest.py`<br>`src/data/db.py` | **IMPLEMENTED AND TESTED** | Inventory snapshots table exists in schema, but historical inventory levels are derived or set via benchmark heuristics rather than real physical warehouse logs. | Retain current SQLite schema; document that historical transactions are empirical while on-hand snapshots use benchmark initializations. |
| **2** | **Data preprocessing & integration** | Calendar regularization, bounded zero-demand filling (between launch and discontinuation), and censored demand auditing. | `src/data/preprocessor.py`<br>`src/data/ingest.py`<br>`tests/test_data_preprocessor.py` | **IMPLEMENTED AND TESTED** | None on core pipeline. `1,076,070` regularized records generated in `daily_sales_regularized.csv`. | Fully verified. Keep current module unchanged. |
| **3** | **ML-based demand forecasting** | 7-day multi-step rolling demand forecasting; Naive, MA7, and Ridge regression with lags and calendar features; chronological backtesting. | `src/forecasting/base.py`<br>`src/forecasting/baselines.py`<br>`src/forecasting/ml_forecaster.py`<br>`src/forecasting/evaluation.py`<br>`src/forecasting/train.py` | **IMPLEMENTED AND TESTED** | LightGBM was proposed as an alternate tabular ML model in `ARCHITECTURE.md` §12.2, but only Ridge regression is currently implemented. | Ridge satisfies the linear ML benchmark requirement. Add LightGBM only if non-linear comparison is demanded; otherwise document Ridge as the primary ML model. |
| **4** | **NLP-based supplier email & market report analysis** | Extract delivery delay durations and disruption keywords from supplier messages with clause-level negation and evidence snippets. | `src/supplier_risk/parser.py`<br>`src/supplier_risk/classifier.py`<br>`src/supplier_risk/variance.py`<br>`tests/test_supplier_risk_parser.py` | **IMPLEMENTED AND TESTED** | Uses compiled regular expressions and semantic keyword matching rather than a heavy transformer-based NLP pipeline. Market report parsing is limited to text snippets. | Document clearly that message analysis is currently performed via deterministic rule-based NLP (zero API cost, sub-millisecond execution). |
| **5** | **LLM-supported information extraction & procurement insights** | Using Large Language Models (e.g., local Ollama/Llama-3 or external LLM API) for deep contextual extraction, narrative generation, and procurement negotiation insights. | None (`src/agent/` contains only `__init__.py`) | **NOT IMPLEMENTED / FUTURE ENHANCEMENT** | No LLM integration exists in the codebase. All explanations are currently generated via deterministic template strings in `src/optimization/calculator.py`. | Keep as an explicit Future Enhancement or implement an optional local LLM hook. Strictly avoid claiming LLM integration when using deterministic string templates. |
| **6** | **Supply-chain risk detection** | Classify messages into `CONFIRMED_DELAY`, `POTENTIAL_DISRUPTION`, `NORMAL_STATUS`, `UNCLASSIFIED`; attribute empirical or risk-tier $\sigma_L^2$; preserve ground-truth isolation. | `src/supplier_risk/models.py`<br>`src/supplier_risk/classifier.py`<br>`src/supplier_risk/synthetic_generator.py`<br>`src/supplier_risk/variance.py` | **IMPLEMENTED AND TESTED** | None. Includes truncated Poisson sampling and strict isolation between latent simulation ground truth and visible parser input. | Fully verified with 189 tests. Preserve as-is. |
| **7** | **Inventory optimization & intelligent reorder recommendations** | Closed-form formulas for effective lead time, dynamic safety stock ($SS$), $ROP$, $EOQ$, and order-up-to recommendations ($Q^*$) for Policies A, B, and C. | `src/optimization/models.py`<br>`src/optimization/calculator.py`<br>`src/optimization/service.py`<br>`tests/test_optimization_calculator.py` | **IMPLEMENTED AND TESTED** | Immediate point-in-time recommendation is implemented. The multi-day discrete-event simulation engine (`experiments/run_benchmarks.py`) comparing 365-day cumulative costs across Policies A, B, and C is not yet built. | Formulas are 100% verified. Next development step should be the 3-policy simulation loop. |
| **8** | **Interactive dashboard & analytical reports** | Enterprise web UI with overview metrics, searchable inventory table, Plotly time-series forecast charts with uncertainty bands, supplier risk feed, and mathematical audit cards. | `src/dashboard/app.py`<br>`src/dashboard/styles.py`<br>`src/dashboard/data_loader.py`<br>`src/dashboard/views/*.py` | **IMPLEMENTED AND TESTED** | Dashboard is operational. Policy comparative simulation tab (`SimView`) shows pipeline results rather than full 365-day cumulative run ledger. | Maintain current dashboard; add the simulation benchmark tab when the simulation engine is implemented. |
| **9** | **Systematic multi-dimensional evaluation** | Quantitative evaluation of forecasting (MAE, RMSE, Filtered MAPE), NLP accuracy, policy cost comparison, and runtime processing efficiency. | `src/forecasting/evaluation.py`<br>`experiments/results/forecast_benchmark_summary.csv` | **PARTIALLY IMPLEMENTED** | Forecasting evaluation is fully executed and logged (10 SKUs). Supplier parser is unit-tested (100% precision on test suite). Multi-policy simulation benchmark across 365 days is pending. | Implement simulation runner script (`experiments/run_benchmarks.py`) to generate the comparative cost/stockout evaluation matrix. |

---

## 4. Discrepancy & Contradiction Analysis (Step 4)

### 4.1 Forecasting Algorithms vs. Proposed ML Forecasting Capability
- **Audit Finding:** The research documentation proposes tabular ML forecasting (specifically Ridge Regression and/or LightGBM) alongside Naive and MA7 baselines.
- **Current State:** `src/forecasting/ml_forecaster.py` implements regularized Ridge Regression with autoregressive lags ($t-1, t-2, t-3, t-7, t-14, t-21$), rolling statistics (mean and std over 7 and 14 days), and calendar features (day of week, day of month, month, weekend flag) with recursive forward roll-forward.
- **Alignment Verdict:** **ALIGNED.** Ridge regression is a valid regularized machine learning regressor that meets the ML demand forecasting requirement. LightGBM was noted in `ARCHITECTURE.md` as an optional alternative, but Ridge is simpler, faster, and avoids overfitting on short retail series.

### 4.2 Supplier Message Parser: NLP Claims vs. Implementation
- **Audit Finding:** The research outline discusses NLP for supplier delivery risk monitoring.
- **Current State:** `src/supplier_risk/parser.py` is implemented using compiled Python regular expressions (`re`), clause segmentation, negation lookahead/lookbehind patterns, and keyword intent matchers. It does **not** use transformer-based NLP (e.g., BERT, RoBERTa, or spaCy NER pipelines).
- **Alignment Verdict:** **ALIGNED WITH ARCHITECTURE, BUT REQUIRES METHODOLOGICAL HONESTY.** `ARCHITECTURE.md` §2 FR-07 explicitly mandates *"Zero-API Cost Local NLP: Implement message parsing via deterministic pattern matching / regex rule engines... requiring zero paid external APIs."* The paper must describe this accurately as a **deterministic, rule-based NLP extraction pipeline** rather than deep neural language modeling.

### 4.3 LLM Integration: Reality vs. Proposal
- **Audit Finding:** Capability 5 refers to "LLM-supported information extraction and procurement insights."
- **Current State:** **Zero LLM code exists in the workspace.** `src/agent/` contains only `__init__.py`. Decision explanations are assembled using deterministic Python string formatting in `src/optimization/calculator.py` (`_build_explanation`).
- **Alignment Verdict:** **CONTRADICTION / UNIMPLEMENTED PROPOSAL.** In `ARCHITECTURE.md` §1.4, Local LLM is categorized as `Optional (Nice-to-Have) | P1`. Claiming an active LLM in academic reporting without code backing would constitute academic misrepresentation. In the audit and paper, LLM-based procurement reasoning must be classified as a **Future Enhancement (Scope P1)**, while the current system must be identified as a **deterministic, explainable decision agent**.

### 4.4 Weather, Port, and Logistics Data Integration
- **Audit Finding:** Research problem formulations mention external disruptions (e.g., weather events, port congestion, customs bottlenecks).
- **Current State:** The system does **not** query live weather APIs (e.g., OpenWeatherMap) or live AIS maritime tracking feeds. Instead, weather and port disruptions enter the system **exclusively through incoming text correspondence** (e.g., *"Severe weather conditions along the transit route could disrupt transportation"*), which the parser flags as `POTENTIAL_DISRUPTION`.
- **Alignment Verdict:** **ALIGNED AS TEXTUAL SIGNALS ONLY.** Direct external sensor or meteorological API ingestion is out of scope and must be stated as external text signals, not live IoT feeds.

### 4.5 Relational Database Implementation: SQLite vs. MySQL
- **Audit Finding:** Some academic descriptions refer to enterprise SQL backends like MySQL.
- **Current State:** The codebase uses standard Python `sqlite3` (`data/database/inventory.db`) with foreign key enforcement enabled (`PRAGMA foreign_keys = ON;`).
- **Alignment Verdict:** **DOCUMENTATION ADJUSTMENT NEEDED.** SQLite uses identical relational SQL concepts (DDL, primary/foreign keys, joins) but runs locally with zero installation overhead. The research paper must explicitly state that **SQLite is used for local reproducibility and zero-infrastructure deployment**, conforming to NFR-02.

### 4.6 Inventory Optimization Formulas: Mathematical Justification
- **Audit Finding:** Safety stock, ROP, and EOQ formulas must be mathematically grounded.
- **Current State:** All formulas in `src/optimization/calculator.py` match classical inventory theory:
  - Policy A: $SS = Z \sqrt{L_0} \sigma_D$ (Silver-Pyke classical constant lead-time model).
  - Policy B: $SS = Z \sqrt{L_0} \sigma_e$ (Forecast error substituted for raw demand variance).
  - Policy C.1: $SS = Z \sqrt{L_0 + \Delta L} \sigma_e$ (Deterministic lead-time extension).
  - Policy C.2: $SS = Z \sqrt{L_0 \sigma_e^2 + \bar{d}^2 \sigma_L^2}$ (Bivariate stochastic demand and stochastic lead-time convolution via propagation of variance).
  - Dimensional check: Both terms under the radical yield $\text{units}^2$, yielding $\text{units}$ after taking the square root.
- **Alignment Verdict:** **FULLY JUSTIFIED AND MATHEMATICALLY CONSISTENT.**

### 4.7 Experimental Findings: Real Empirical vs. Mock / Illustrative Values
- **Audit Finding:** The research paper must not present mock results as experimental findings.
- **Current State:**
  - **Forecasting Metrics:** The numbers in `docs/RESEARCH_PAPER_OUTLINE.md` §6.1 (Ridge Test MAE = 114.43, RMSE = 195.19, Validation $\sigma_e$ = 226.38) are **actual empirical numbers** generated from `experiments/results/forecast_benchmark_summary.csv` on the UCI Online Retail dataset.
  - **Supplier Correspondence:** Text messages in the benchmark are generated from the controlled synthetic simulator with documented distributions and explicit `is_synthetic = True` flags because public retail datasets do not contain private vendor emails.
  - **Multi-Policy Simulation:** The comparative numbers for Policy A vs B vs C stockout counts and holding costs have not been generated yet.
- **Alignment Verdict:** **CLEAN EMPIRICAL INTEGRITY.** Provenance is preserved. The multi-policy simulation must be run with the real simulator script before populating Section 6.2 of the paper.

---

## 5. Implementation Status Summary

```
Total Automated Tests: 189 Passing (0 Failed)
Coverage: Data Ingestion, DB Schema, Baselines, ML Forecaster, Leakage Invariance,
          Supplier Parser, Risk Classifier, Synthetic Generator, Optimization Models,
          Optimization Calculator, Optimization Service, Pipeline CLI, Dashboard UI.
```

- **Implemented & Tested:**
  - Module 1: Ingestion, schema, SQLite DB, calendar regularization (`src/data/`).
  - Module 2: Demand forecasting baselines (Naive, MA7) and tabular ML (Ridge), chronological sliding evaluation, leakage prevention (`src/forecasting/`).
  - Module 3: Rule-based supplier message parser, risk classifier, lead-time variance attribution, synthetic generator (`src/supplier_risk/`).
  - Module 4 (Formulas): Safety stock, ROP, EOQ, order quantity calculations (`src/optimization/`).
  - Module 6 (UI): Multi-page interactive Streamlit dashboard (`src/dashboard/`).
  - Integrated Pipeline: Single executable application entry point (`src/pipeline.py`).
- **Partially Implemented:**
  - Multi-policy discrete-event simulation engine across 365 days (Policy A vs B vs C benchmarking loop).
- **Future Enhancements / Deferred Scope:**
  - Local LLM integration (Ollama / Llama-3) for open-ended procurement dialogue.
  - Non-linear multi-echelon network supply chains.
  - Live external weather / port sensor APIs.

---

## 6. Recommended Final Implementation Roadmap (Step 5)

To maintain total scientific defensibility, zero fabrication, and successful project submission:

### Phase 1: Complete the Multi-Day Policy Simulation Benchmark (Immediate Priority)
- **Objective:** Answer the primary research question empirically: *"Does incorporating supplier-delay information into forecast-driven inventory replenishment improve inventory performance compared with a fixed-threshold policy and a forecast-only policy?"*
- **Action:** Create `src/optimization/simulator.py` implementing the 5-phase daily event sequence defined in `ARCHITECTURE.md` §16.1 (Morning Arrivals $\to$ Mid-Day Demand Fulfillment $\to$ Afternoon Forecasting $\to$ Evening Order Placement $\to$ Night Cost Accounting).
- **Output:** Generate `experiments/results/policy_benchmark_comparison.csv` logging fill rate, stockout incidents, average on-hand stock, and total operating cost across Policies A, B, and C over identical test traces.

### Phase 2: Connect Simulation Benchmark View to Streamlit Dashboard
- **Objective:** Expose the research comparison to faculty evaluators in the web UI.
- **Action:** Add a "Policy Comparison Benchmark" tab/view in `src/dashboard/` that renders Plotly comparison bar charts for Total Cost, Stockout Days, and Service Level across Policies A, B, and C.

### Phase 3: Finalize Research Paper Draft
- **Objective:** Final academic paper submission.
- **Action:** Populate Section 6.2 ("Inventory Policy Performance Comparison") in `docs/RESEARCH_PAPER_OUTLINE.md` with the verified numbers from the simulation ledger.

---

## 7. Audit Sign-off

| Auditor | Scope Assessed | Conclusion |
| :--- | :--- | :--- |
| **System Audit Team** | Architecture, Codebase, Tests, Docs | Codebase is structurally sound, mathematically verified with 189 passing tests, and ready for simulation benchmarking. No code modifications performed during this audit. |

*(End of Alignment Audit Document)*

