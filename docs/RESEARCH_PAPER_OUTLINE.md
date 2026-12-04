# Research Paper Working Outline

## Title
**AI-Driven Smart Inventory and Supply Chain Agent: Integrating Demand Forecasting and Supplier Risk Analysis for Intelligent Inventory Optimization**

**Target Venue:** Suitable Peer-Reviewed Academic Conference in AI / Operations Research / Systems Engineering (target submission before November 2026).  
**Current Paper Status:** Working Draft Outline (Pre-Implementation & Pre-Experimentation).  
**Research Integrity Note:** No experimental results, numerical claims, or citations are fabricated in this document. All empirical findings will be populated strictly from reproducible experimental logs.

---

## 1. Abstract
- **Context:** Trade-offs between stockout penalties and working-capital holding costs in retail inventory control.
- **Problem Statement:** Static reorder-point policies fail under non-stationary demand and volatile, unannounced supplier delivery delays.
- **Proposed Solution:** An integrated decision-support agent combining multi-step machine learning demand forecasting, rule-based supplier disruption signal extraction, and dynamic stochastic inventory optimization.
- **Evaluation Strategy:** Controlled comparative simulation benchmarking three policies (Policy A: Fixed-Threshold, Policy B: Forecast-Driven, Policy C: Forecast-Driven with Supplier Delay Adaptation) across identical demand traces.
- **Key Findings:** *(To be populated upon experiment completion across fill rate, stockout incidents, average inventory, and total operating cost).*

---

## 2. Introduction
### 2.1 Background & Motivation
- The economic cost of inventory imbalances: lost revenue from stockouts versus carrying costs and depreciation from overstocking.
- The dual challenge of real-world supply chains: demand volatility coupled with upstream lead-time variability.
### 2.2 Shortcomings of Conventional Enterprise Methods
- Traditional $(s, S)$ and fixed-threshold heuristics assume static mean demand and deterministic lead times.
- Information silos: Supplier communication (emails, logistics notices) remains unstructured and disconnected from enterprise replenishment algorithms.
### 2.3 Proposed Research Question
> *"Does incorporating supplier-delay information into forecast-driven inventory replenishment improve inventory performance compared with a fixed-threshold policy and a forecast-only policy?"*
### 2.4 Research Contributions
1. A modular, decoupled decision-support architecture integrating tabular demand forecasting with deterministic text-based risk extraction.
2. A mathematically consistent stochastic safety stock formulation distinguishing demand error ($\sigma_e$) from lead-time variance ($\sigma_L^2$).
3. A rigorous, reproducible simulation framework comparing Policies A, B, and C under identical demand realizations with zero lookahead bias.

---

## 3. Related Work
### 3.1 Time-Series Demand Forecasting in Retail
- Classical statistical baselines (Naive, Moving Average, ARIMA) vs. Modern tabular ML (Ridge Regression, Gradient Boosted Trees).
- Multi-step point forecasting vs. rolling lead-time demand estimation.
### 3.2 Inventory Optimization under Stochastic Demand and Lead Times
- Classic safety stock convolution formulations (Silver, Pyke, and Peterson).
- Dynamic reorder points ($ROP$) driven by predictive models.
### 3.3 Natural Language Processing for Supply Chain Risk Monitoring
- Extraction of disruption signals from unstructured enterprise correspondence.
- Deterministic/rule-based NLP vs. heavy large language models for local, low-latency, zero-cost decision systems.

---

## 4. Methodology & System Architecture
### 4.1 Problem Formulation & Operational Setting
- Single-echelon inventory control with stochastic daily demand $d_t$ and variable supplier lead time $L_t$.
- Discrete-event daily operational cadence: Morning arrivals $\rightarrow$ Mid-day demand fulfillment $\rightarrow$ Afternoon risk ingestion $\rightarrow$ Evening replenishment decisions $\rightarrow$ Night cost accounting.
### 4.2 Module 1: Inventory & Sales Data Management
- SQLite relational persistence, schema validation, calendar regularization, and zero-demand imputation boundaries.
### 4.3 Module 2: Demand Forecasting Engine
- 7-day multi-step forecasting with autoregressive lags and calendar features.
- Baseline models (Naive, 7-day Moving Average) and tabular ML forecaster (Ridge / LightGBM).
- Chronological rolling evaluation (MAE, RMSE, Filtered non-zero MAPE).
- Handling lead times exceeding the 7-day horizon via hybrid horizon extrapolation.
### 4.4 Module 3: Supplier Risk Analysis Engine
- Zero-API cost deterministic regex and keyword extraction pipeline.
- Risk taxonomy: `CONFIRMED_DELAY` (explicit $\Delta L > 0$), `POTENTIAL_DISRUPTION` (qualitative warning with $\sigma_L^2$), and `NORMAL_STATUS` ($\Delta L = 0, \sigma_L^2 = 0$).
- Two-tier lead-time variance rule: empirical measurement vs. configured risk-tier fallback.
### 4.5 Module 4: Inventory Optimization Engine
- Safety stock formulas:
  - Policy A: $SS_A = Z \sqrt{L_0} \sigma_D$
  - Policy B: $SS_B = Z \sqrt{L_0} \sigma_e$
  - Policy C.1 (Confirmed): $SS_{C1} = Z \sqrt{L_0 + \Delta L} \sigma_e$
  - Policy C.2 (Disruption): $SS_{C2} = Z \sqrt{L_0 \sigma_e^2 + \bar{d}_{\text{forecast}}^2 \sigma_L^2}$
- Economic Order Quantity ($Q^*$) and reorder point triggering.
### 4.6 Module 5: Explainable Decision Agent
- Deterministic 5-step audit procedure generating auditable numerical explanations.

---

## 5. Experimental Setup
### 5.1 Dataset Description & Preprocessing
- Selected public retail benchmark (source, license, SKU categories, time span).
- Missing data treatment: distinction between legitimate zero demand, store closures, and censored stockout demand.
### 5.2 Simulation Environment & Protocols
- Simulation horizon ($T$ days) and initial inventory conditions.
- Controlled synthetic disruption generation: probability of disruption $p_{\text{event}}$, split between confirmed delays and unconfirmed warnings.
- Explicit labeling of real data vs. simulation assumptions.
### 5.3 Comparative Policy Baselines
- Policy A (Fixed-Threshold Benchmark).
- Policy B (Forecast-Driven Benchmark).
- Policy C (Forecast-Driven with Supplier Delay Adaptation).
### 5.4 Evaluation Metrics
- Total stockout incidents, total unmet demand (units), average daily inventory, fill rate service level, and total operating cost ($C_{\text{hold}} + C_{\text{stockout}} + C_{\text{order}}$).

---

## 6. Results & Benchmark Evaluation

### 6.1 Forecasting Model Accuracy (Module 2 Empirical Benchmark)
The demand forecasting models were evaluated on the verified UCI Online Retail dataset (`daily_sales_regularized.csv`) across the top 10 continuous-density SKUs (>= 300 active days) using chronological expanding-window splits:
- Training period: 2010-12-01 to 2011-09-30 (10 months)
- Validation period: 2011-09-30 to 2011-10-31 (1 month, used to compute out-of-sample $\sigma_e$)
- Test period: 2011-10-31 to 2011-12-09 (final test evaluation, stride = 7 days)

| Model | Mean Test MAE | Mean Test RMSE | Mean Filtered MAPE (%) | Mean Validation $\sigma_e$ (units/day) | SKUs Evaluated |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Naive (Persistence)** | 201.49 | 291.01 | 486.61% | 287.60 | 10 |
| **7-Day Moving Average ($MA_7$)** | 139.50 | 220.20 | 348.90% | 233.85 | 10 |
| **Ridge Regression (L2, recursive)** | **114.43** | **195.19** | **315.27%** | **226.38** | 10 |

*Observations:*
1. Ridge regression with causal lag and calendar features reduces Test MAE by 43.2% relative to Naive (from 201.49 to 114.43) and by 18.0% relative to MA7 (from 139.50 to 114.43).
2. Filtered MAPE remains high (>300%) across all models due to intermittent zero-demand days and large demand spikes in fast-moving e-commerce retail.
3. Validation residual standard deviation ($\sigma_e$) is strictly estimated from out-of-sample validation predictions (averaging 226.38 units/day for Ridge) and supplied to downstream safety stock sizing without lookahead bias.

### 6.2 Inventory Policy Performance Comparison
*(Section to be authored following execution of Policy A vs B vs C simulation in Module 4)*
### 6.3 Sensitivity Analysis
- Impact of disruption frequency $p_{\text{event}}$ on Policy C effectiveness.
- Trade-off between holding cost inflation and stockout reduction.

---

## 7. Discussion
- Analysis of conditions where Policy C demonstrates clear statistical advantages.
- Scenarios where simpler baselines remain cost-competitive (e.g., low disruption frequency, low stockout penalty).
- Practical deployment considerations: local execution, interpretability, and zero cloud API dependency.

---

## 8. Limitations & Threats to Validity
- **Unstructured Message Availability:** Public datasets lack real supplier email threads; synthetic disruption generation with documented parameters was used.
- **Horizon Extrapolation:** Lead times $> 7$ days assume stationary daily mean beyond day 7.
- **Single-Echelon Scope:** Multi-tier supply chain cascading effects (bullwhip effect) are outside the current scope.
- **Lost Sales Simplification:** Customer demand is treated as lost rather than backordered.

---

## 9. Conclusion & Future Work
- Summary of research answers to the core research question.
- Future extensions: local lightweight LLM fine-tuning for complex supplier correspondence, non-linear multi-echelon network optimization, and multi-period censored demand recovery.

---

## 10. References
*(References will be compiled following rigorous academic literature review of peer-reviewed papers in IEEE, INFORMS, ACM, and Springer journals. No fictitious citations are permitted.)*
