# Research Evaluation Methodology

**Project:** AI-Driven Smart Inventory & Supply Chain Agent: Integrating Demand Forecasting and Supplier Risk Analysis for Intelligent Inventory Optimization  
**Reference Document:** `ARCHITECTURE.md` §2, §7, §8, §13, §14  
**Primary Research Reference:** *AI-Driven Smart Inventory & Supply Chain Agent*  
**Implementation Modules:** `experiments/evaluation/` (`metrics.py`, `eval_forecasting.py`, `eval_supplier_risk.py`, `eval_procurement.py`, `eval_performance.py`, `runner.py`)

---

## 1. Evaluation Framework Overview

This document specifies the research evaluation framework designed to benchmark the six core parameters of the AI-Driven Smart Inventory & Supply Chain Agent:
1. **Demand Forecasting Accuracy**
2. **Supplier Information Extraction Performance**
3. **Supply Chain Risk Detection Performance**
4. **Procurement Recommendation Performance & Policy Comparison**
5. **Inventory Monitoring Efficiency**
6. **Processing Time & System Performance**

Every metric defined in this framework is strictly measurable from concrete experimental data. No metrics are claimed without accessible ground truth, and no illustrative figures from research papers are substituted for actual code execution outputs.

---

## 2. Research Parameter Methodologies

### 2.1 Demand Forecasting Accuracy

#### What is Measured
The predictive capability and generalizability of rolling multi-step point demand forecasters across a 7-day forward planning horizon ($H = 7$), compared against standard industry baselines.

#### Required Input Data
- Daily regularized sales time series (`daily_sales_regularized.csv`) derived from the UCI Online Retail dataset.
- Candidate SKUs selected via objective volume and continuous density criteria: top SKUs by sales volume possessing at least 300 active daily observations ($\ge 300$ active days).

#### Evaluation Methodology
- **Chronological Expanding-Window Validation:**
  - Training Partition: Dates $t \le 2011-09-30$.
  - Validation Partition: $2011-09-30 < t \le 2011-10-31$ (used strictly for hyperparameter selection and estimating empirical residual uncertainty $\sigma_e$).
  - Final Test Partition: $2011-10-31 < t \le 2011-12-09$ (untouched test set).
- **Contiguous Non-Overlapping Horizons:** Evaluation uses stride = 7 days ($S = H = 7$). Each calendar day in the test period is forecasted and evaluated exactly once, eliminating double-counting and artificial correlation.
- **Leakage Prevention:** Feature extraction utilizes only historical lags ($t-k$) and rolling statistics strictly strictly preceding the forecast origin date $t$. Future actual test demands are excluded from recursive multi-step autoregressive roll-forwards.

#### Metrics
1. **Mean Absolute Error (MAE):**
   $$\text{MAE} = \frac{1}{N} \sum_{i=1}^N |y_i - \hat{y}_i|$$
2. **Root Mean Squared Error (RMSE):**
   $$\text{RMSE} = \sqrt{\frac{1}{N} \sum_{i=1}^N (y_i - \hat{y}_i)^2}$$
3. **Filtered Mean Absolute Percentage Error (Filtered MAPE):**
   Evaluated strictly on observations where actual demand $y_i > 0$ to avoid mathematical division by zero on intermittent retail days:
   $$\text{Filtered MAPE} = \frac{100\%}{|\{i: y_i > 0\}|} \sum_{y_i > 0} \frac{|y_i - \hat{y}_i|}{y_i}$$
4. **Per-Horizon Breakdown:** $\text{MAE}_h$ for each forward step $h \in \{1, 2, \dots, 7\}$.
5. **Validation Residual Uncertainty ($\sigma_e$):** Root mean squared error on out-of-sample validation windows, supplied to downstream safety stock equations.

#### Limitations
- The UCI Online Retail dataset contains substantial intermittency and holiday demand spikes (November–December 2011), causing high percentage error metrics (MAPE) across low-volume days. Filtered MAPE mitigates this but remains sensitive to small true denominators ($y_i = 1$).

---

### 2.2 Supplier Information Extraction Performance

#### What is Measured
The ability of the NLP supplier communication parser and classifier to extract structured logistics delivery signals from unstructured textual supplier correspondence.

#### Required Input Data
- **Controlled Synthetic Message Corpus ($N = 150$):** Generated via `SyntheticSupplierMessageGenerator` with fixed random seed (`RANDOM_SEED = 42`), controlled disruption probability ($p_{\text{event}} = 0.25$), and explicit delay probability ($p_{\text{explicit}} = 0.60$).
- **Independent Linguistic Challenge Corpus ($N = 25$):** Hand-annotated real-world communication patterns, including compound clauses, negated delays ("shipment is not delayed"), resolved disruptions ("congestion is no longer affecting shipments"), explicit working days, and unclassified neutral correspondence.

#### Evaluation Methodology
- **Strict Ground-Truth Isolation:** Only the raw text string (`message_text`) is supplied to the parser. Latent simulation ground-truth annotations (`ground_truth_status`, `ground_truth_delay_days`) are stored in separate evaluation containers and never passed into `parser.parse()` or `classifier.classify()`.
- **Implementation Note:** The operational implementation evaluated here is a **deterministic, rule-based regular expression and heuristic pattern matching parser** (`SupplierMessageParser`). It operates completely offline with zero external cloud LLM API dependencies.

#### Metrics
- **Multiclass Classification Metrics:** Accuracy, Precision, Recall, and F1-score (per-class and macro-averaged) across:
  - `CONFIRMED_DELAY`
  - `POTENTIAL_DISRUPTION`
  - `NORMAL_STATUS`
  - `UNCLASSIFIED`
- **Confusion Matrix:** $4 \times 4$ contingency table of actual vs. predicted classifications.
- **Delay Duration Extraction Accuracy & MAE:** Evaluated on messages containing confirmed delays:
  $$\text{Delay Accuracy} = \frac{\sum [\Delta L_{\text{pred}} = \Delta L_{\text{true}}]}{N_{\text{confirmed}}}$$
  $$\text{Delay MAE} = \frac{1}{N_{\text{confirmed}}} \sum |\Delta L_{\text{true}} - \Delta L_{\text{pred}}|$$

#### Limitations
- Rule-based regex NLP is deterministic and fast, but lacks generative semantic flexibility when handling complex multilingual phrasing or unseen typos.

---

### 2.3 Supply Chain Risk Detection Performance

#### What is Measured
The operational efficacy of converting parsed messages into actionable risk alerts that drive safety stock adjustments.

#### Required Input Data
- Combined corpus of synthetic and challenge supplier messages with independently verified risk truth.

#### Evaluation Methodology
- Maps multiclass statuses into binary risk alerts:
  - **Risk Event:** `CONFIRMED_DELAY` or `POTENTIAL_DISRUPTION`.
  - **Non-Risk Event:** `NORMAL_STATUS` or `UNCLASSIFIED`.
- Measures operational detection errors:
  - **True Positive (TP):** True risk detected as risk.
  - **False Positive (FP):** Normal/unclassified communication falsely triggering a supply risk alert.
  - **False Negative (FN):** Actual delay or disruption missed, incorrectly categorized as normal.
  - **True Negative (TN):** Normal or neutral message correctly recognized as non-risk.
- **Unclassified Fallback Audit:** Verifies that ambiguous or unclassified messages are assigned conservative fallback lead-time variance ($\sigma_L^2 = 4.0\text{ days}^2$) and never silently defaulted to normal status.

#### Limitations
- No live port radar, satellite, or weather telemetry APIs are present in this offline prototype; all risk signals originate strictly from textual supplier notices.

---

### 2.4 Procurement Recommendation Performance & Policy Comparison

#### What is Measured
Comparative inventory sizing, cost trade-offs, and reorder recommendation logic across the three core architecture policies defined in `ARCHITECTURE.md` §14.

#### Policy Definitions Under Comparison
1. **Policy A (Static Historical Baseline):**
   - Demand Mean: $\bar{d}_{\text{hist}} = \frac{1}{T}\sum D_t$
   - Demand Variance: $\sigma_D$ (sample standard deviation over historical sales)
   - Lead Time: Fixed at nominal $L_0$
   - Formulas: $\text{LTD}_A = \bar{d}_{\text{hist}} \cdot L_0$, $SS_A = Z \sqrt{L_0} \sigma_D$, $ROP_A = \text{LTD}_A + SS_A$
2. **Policy B (Forecast-Informed):**
   - Demand Mean: $\bar{d}_{\text{forecast}} = \frac{1}{7}\sum_{k=1}^7 \hat{y}_{t+k}$
   - Demand Variance: $\sigma_e$ (out-of-sample forecast residual standard deviation)
   - Lead Time: Fixed at nominal $L_0$
   - Formulas: Hybrid horizon $\text{LTD}_B$, $SS_B = Z \sqrt{L_0} \sigma_e$, $ROP_B = \text{LTD}_B + SS_B$
3. **Policy C (Integrated Demand & Supplier-Risk Agent):**
   - Dynamically adapts to parsed supplier risk:
     - Confirmed Delay: $L_{\text{eff}} = L_0 + \Delta L$, $SS_C = Z \sqrt{L_{\text{eff}}} \sigma_e$
     - Potential Disruption: $L_{\text{eff}} = L_0$, $SS_C = Z \sqrt{L_0 \sigma_e^2 + \bar{d}_{\text{forecast}}^2 \sigma_L^2}$
     - Normal Status: $L_{\text{eff}} = L_0$, $SS_C = Z \sqrt{L_0} \sigma_e$ (matches Policy B)

#### Required Input Data
- Benchmark SKUs evaluated at the test cutoff date ($2011-10-31$) with Ridge ML demand forecasts and out-of-sample $\sigma_e$.
- Supplier logistics scenarios:
  1. *Normal Status* ($\Delta L = 0, \sigma_L^2 = 0$)
  2. *Confirmed Delay* ($\Delta L = 3\text{ days}, \sigma_L^2 = 0$)
  3. *Potential Disruption* ($L_0 = 7, \sigma_L^2 = 4.0\text{ days}^2$)

#### Metrics
- Mean Safety Stock ($SS$) in units
- Mean Reorder Point ($ROP$) in units
- Mean Economic Order Quantity ($EOQ$) in units
- Mean Recommended Order Quantity ($Q_{\text{order}}$)
- Annual Holding Cost of Safety Stock ($SS \times c \times i$)
- **Reorder Correctness:** Verification that $Q_{\text{order}} > 0 \iff IP \le ROP$.

#### Limitations & Boundary
- This comparative evaluation measures single-period and multi-scenario recommendation sizing on empirical test cutoffs. Long-term multi-period stockout frequencies, customer service levels, and realized holding costs require dynamic daily closed-loop discrete-event inventory simulation (scheduled for Prompt 8). Those simulation outputs are not fabricated here.

---

### 2.5 Processing Time and System Performance

#### What is Measured
Wall-clock execution latency for each isolated pipeline component and the end-to-end recommendation workflow.

#### Required Input Data
- Standard regularized retail sales dataset and sample supplier messages.

#### Evaluation Methodology
- Repeated benchmark trials ($K \ge 5$ iterations) using high-resolution monotonic timer `time.perf_counter()`.
- Measures:
  1. Inventory data loading and filtering
  2. Demand forecasting model fitting and inference (Naive, MA7, Ridge)
  3. Supplier message parsing (per message)
  4. Supplier risk classification and variance selection (per message)
  5. Procurement recommendation generation across Policies A, B, and C
  6. End-to-end single-SKU pipeline pass
- Summarized via mean, median, sample standard deviation ($N-1$ Bessel-corrected), min, and max.

#### Limitations
- Benchmarks reflect local single-threaded CPU execution on developer hardware (macOS Apple Silicon / Python 3.9). Production server environments with distributed databases and high concurrent request traffic will exhibit different throughput profiles.

