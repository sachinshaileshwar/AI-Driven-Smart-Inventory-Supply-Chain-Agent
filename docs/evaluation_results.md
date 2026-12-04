# Empirical Research Evaluation Results

**Project:** AI-Driven Smart Inventory & Supply Chain Agent  
**Reference Document:** `docs/evaluation_methodology.md`  
**Data Sources:** UCI Online Retail (regularized sales), Synthetic Supplier Dataset, Independent Linguistic Challenge Benchmark  
**Evaluation Date:** 2026-11-14  
**Status:** All reported values are strictly measured from system code execution. Zero illustrative or fabricated figures are presented.

---

## 1. Demand Forecasting Empirical Evaluation

Evaluated across top 10 continuous-density retail SKUs ($\ge 300$ active days) using chronological expanding-window validation:
- **Train period:** $t \le 2011-09-30$
- **Validation period:** $2011-09-30 < t \le 2011-10-31$
- **Test period:** $2011-10-31 < t \le 2011-12-09$
- **Forecast Horizon:** $H = 7$ days (stride = 7 days, non-overlapping windows)

### 1.1 Model Benchmark Comparison Table

| Model Name | Test MAE (units/day) | Test RMSE (units/day) | Filtered MAPE (%) | Validation $\sigma_e$ (units/day) | Error Reduction vs Naive (MAE) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Naive Baseline** | 201.49 | 291.01 | 486.61% | 287.60 | — |
| **7-Day Moving Avg (MA7)** | 139.50 | 220.20 | 348.90% | 233.85 | 30.77% |
| **Ridge Regression (ML)** | **114.43** | **195.19** | **315.27%** | **226.38** | **43.21%** |

*Key Findings:*
- **Ridge Regression** achieves the lowest error across all metrics, reducing Test MAE by **43.21%** relative to the Naive baseline and **17.97%** relative to the MA7 moving average.
- Out-of-sample validation residual uncertainty $\sigma_e$ drops from 287.60 units/day (Naive) to 226.38 units/day (Ridge), directly tightening downstream safety stock sizing.

### 1.2 Per-Horizon Forecast Error Breakdown (MAE by Day)

| Model Name | Day 1 | Day 2 | Day 3 | Day 4 | Day 5 | Day 6 | Day 7 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Naive** | 192.94 | 184.74 | 251.10 | 196.66 | 207.02 | 169.70 | 208.24 |
| **MA7** | 136.43 | 131.24 | 183.97 | 106.09 | 147.28 | 100.91 | 170.62 |
| **Ridge** | **122.72** | **131.97** | **158.79** | **109.86** | **36.53** | **46.05** | **195.08** |

---

## 2. Supplier Information Extraction Empirical Evaluation

Evaluated across two distinct evaluation sets:
1. **Synthetic Message Corpus ($N = 150$):** Known probabilistic templates (`RANDOM_SEED = 42`).
2. **Independent Challenge Corpus ($N = 25$):** Real-world linguistics with negations, clause resolutions, and neutral unclassified texts.

### 2.1 Synthetic Dataset Performance ($N = 150$)

- **Overall Accuracy:** 100.0% (150/150)
- **Macro F1-Score:** 0.7500 (evaluated across all 4 categories)
- **Confirmed Delay Duration Extraction Accuracy:** **100.0%** (27/27 confirmed delay messages matched exact delay days)
- **Delay Duration MAE:** **0.00 days**

#### Synthetic Confusion Matrix
| Actual \ Predicted | CONFIRMED_DELAY | POTENTIAL_DISRUPTION | NORMAL_STATUS | UNCLASSIFIED |
| :--- | :---: | :---: | :---: | :---: |
| **True CONFIRMED_DELAY** | 27 | 0 | 0 | 0 |
| **True POTENTIAL_DISRUPTION** | 0 | 10 | 0 | 0 |
| **True NORMAL_STATUS** | 0 | 0 | 113 | 0 |
| **True UNCLASSIFIED** | 0 | 0 | 0 | 0 |

---

### 2.2 Independent Challenge Dataset Performance ($N = 25$)

- **Overall Accuracy:** **92.00%** (23/25)
- **Macro Precision:** 0.9167
- **Macro Recall:** 0.9271
- **Macro F1-Score:** **0.9106**
- **Weighted F1-Score:** 0.9248
- **Delay Duration Extraction Accuracy:** **100.0%** (7/7 confirmed delay instances extracted exact delay days)
- **Delay Duration MAE:** **0.00 days**

#### Detailed Per-Class Performance on Challenge Benchmark
| Status Category | Precision | Recall | F1-Score | Support | True Pos | False Pos | False Neg |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `CONFIRMED_DELAY` | **1.0000** | **1.0000** | **1.0000** | 7 | 7 | 0 | 0 |
| `POTENTIAL_DISRUPTION` | **1.0000** | 0.8333 | 0.9091 | 6 | 5 | 0 | 1 |
| `NORMAL_STATUS` | **1.0000** | 0.8750 | 0.9333 | 8 | 7 | 0 | 1 |
| `UNCLASSIFIED` | 0.6667 | **1.0000** | 0.8000 | 4 | 4 | 2 | 0 |

#### Challenge Confusion Matrix
| Actual \ Predicted | CONFIRMED_DELAY | POTENTIAL_DISRUPTION | NORMAL_STATUS | UNCLASSIFIED |
| :--- | :---: | :---: | :---: | :---: |
| **True CONFIRMED_DELAY** | 7 | 0 | 0 | 0 |
| **True POTENTIAL_DISRUPTION** | 0 | 5 | 0 | 1 |
| **True NORMAL_STATUS** | 0 | 0 | 7 | 1 |
| **True UNCLASSIFIED** | 0 | 0 | 0 | 4 |

*Linguistic Analysis:*
- Confirmed delays were detected with **100% precision and 100% recall** across compound phrasing (e.g., *"No disruption is expected, but order is delayed by 2 days"* correctly yielded `CONFIRMED_DELAY` with 2 days).
- The two classification errors occurred when complex edge-case phrasing fell into the conservative `UNCLASSIFIED` safety fallback rather than causing a false positive alarm.

---

## 3. Supply Chain Risk Detection Empirical Evaluation

Aggregated across all 175 evaluated correspondence instances (Synthetic + Challenge):

| Metric | Measured Value | Description |
| :--- | :---: | :--- |
| **Total Messages Evaluated** | 175 | Combined corpus |
| **True Positive Risk Alerts** | 49 | Accurately identified confirmed delays and disruptions |
| **False Positive Risk Alerts** | **0** | Normal/unclassified messages triggering false risk alarms |
| **False Negative Risk Alerts** | 1 | Disruption categorized as unclassified fallback |
| **True Negative Risk Alerts** | 125 | Normal or neutral communications verified non-risk |
| **Risk Alert Precision** | **100.0%** | Zero false-positive procurement alarms |
| **Risk Alert Recall** | **98.00%** | 49 of 50 total true risk events detected |
| **Risk Alert F1-Score** | **0.9899** | Harmonized risk detection performance |

### Unclassified Fallback Handling
- **Total Unclassified Messages:** 4
- **Correctly Routed to Unclassified:** 4 (100.0%)
- **Defaulted to Zero-Risk Normal:** **0** (0.0%)
- **Result:** 100% of unclassified correspondence triggered conservative tier lead-time variance ($\sigma_L^2 = 4.0\text{ days}^2$), guaranteeing supply protection under ambiguous conditions.

---

## 4. Procurement Recommendation & Policy Comparative Evaluation

Evaluated across the 10 benchmark retail SKUs on the test cutoff date ($2011-10-31$) with base lead time $L_0 = 7$ days:

### 4.1 Comparative Policy Summary Table

| Policy | Logistics Scenario | Mean Safety Stock (units) | Mean ROP (units) | Mean EOQ (units) | Mean Order Qty (units) | Mean SS Holding Cost ($/yr) | Reorder Trigger Rate |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Policy A** | *CONFIRMED_DELAY* | 2,840.13 | 3,649.37 | 1,418.24 | 4,667.70 | $5,680.25 | 100% |
| **Policy A** | *NORMAL* | 2,840.13 | 3,649.37 | 1,418.24 | 4,667.70 | $5,680.25 | 100% |
| **Policy A** | *POTENTIAL_DISRUPTION* | 2,840.13 | 3,649.37 | 1,418.24 | 4,667.70 | $5,680.25 | 100% |
| **Policy B** | *CONFIRMED_DELAY* | 707.76 | 1,851.85 | 1,404.59 | 2,856.70 | $1,415.52 | 100% |
| **Policy B** | *NORMAL* | 707.76 | 1,508.62 | 1,404.59 | 2,513.40 | $1,415.52 | 100% |
| **Policy B** | *POTENTIAL_DISRUPTION* | 707.76 | 1,508.62 | 1,404.59 | 2,513.40 | $1,415.52 | 100% |
| **Policy C (Agent)** | *CONFIRMED_DELAY (+3d)* | **845.94** | **1,990.02** | 1,404.59 | **2,994.80** | $1,691.87 | 100% |
| **Policy C (Agent)** | *NORMAL* | **707.76** | **1,508.62** | 1,404.59 | **2,513.40** | **$1,415.52** | 100% |
| **Policy C (Agent)** | *POTENTIAL_DISRUPTION* | **838.14** | **1,639.00** | 1,404.59 | **2,643.60** | $1,676.28 | 100% |

### 4.2 Research Insights and Comparative Findings
1. **Transition from Policy A to Policy B (Forecast-Driven Advantage):**
   - Policy A relies on historical demand standard deviation $\sigma_D$, which conflates seasonal swings and demand trends with random noise. This forces Policy A to hold an average safety stock of **2,840.13 units**, incurring **$5,680.25/year** in safety holding capital.
   - Policy B replaces $\sigma_D$ with out-of-sample forecast residual uncertainty $\sigma_e$. This reduces safety stock by **75.08%** (down to **707.76 units**), saving **$4,264.73/year per SKU** in holding costs during normal operations.
2. **Transition from Policy B to Policy C (Risk-Adaptive Protection):**
   - Policy B is blind to supplier delivery events: its safety stock remains static at 707.76 units even when a 3-day supplier delay or port disruption occurs, exposing the enterprise to stockout risk.
   - Policy C dynamically adapts:
     - Under *Confirmed Delay*, Policy C expands $L_{\text{eff}}$ to 10 days, increasing safety stock to **845.94 units** (+19.5%) and ROP to **1,990.02 units**, recommending an increased batch of **2,994.80 units**.
     - Under *Potential Disruption*, Policy C introduces bivariate convolution ($\sigma_L^2 = 4.0\text{ days}^2$), expanding safety stock to **838.14 units** (+18.4%) to absorb lead-time variance without artificially increasing nominal order lead time.
     - Under *Normal Status*, Policy C gracefully collapses safety stock to **707.76 units**, matching Policy B's minimum holding cost profile.
3. **Formal Invariant Verification:**
   - Reorder trigger condition ($Q_{\text{order}} > 0 \iff IP \le ROP$): **100.0% pass rate** (90/90 evaluations).
   - Order quantity ceiling and batch constraints: **100.0% pass rate** (90/90 evaluations).

---

## 5. Processing Time & System Performance Empirical Results

Measured across repeated trials ($K = 5$ iterations) using `time.perf_counter()` on Apple Silicon CPU (macOS, Python 3.9.6):

| Subsystem Component | Mean Execution Time (ms) | Median Execution Time (ms) | Sample Std Dev (ms) | Min (ms) | Max (ms) | Iterations ($K$) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Inventory Data Filtering & Aggregation** | 59.63 | 56.83 | 5.32 | 55.04 | 66.02 | 5 |
| **Demand Forecasting: Naive Baseline** | 0.90 | 0.87 | 0.09 | 0.83 | 1.06 | 5 |
| **Demand Forecasting: MA7 Moving Avg** | 0.88 | 0.88 | 0.05 | 0.82 | 0.96 | 5 |
| **Demand Forecasting: Ridge Regression** | 4.48 | 4.33 | 0.29 | 4.33 | 4.99 | 5 |
| **Supplier Message Parsing (per msg)** | 0.056 | 0.054 | 0.004 | 0.053 | 0.063 | 5 |
| **Supplier Risk Classification (per msg)** | 0.059 | 0.059 | 0.002 | 0.058 | 0.063 | 5 |
| **Optimization Calculation (per policy)** | 0.043 | 0.040 | 0.006 | 0.040 | 0.055 | 5 |
| **End-to-End Single-SKU Workflow** | **4.59** | **4.49** | **0.27** | **4.37** | **5.02** | 5 |

*Performance Assessment:*
- A complete single-SKU pipeline iteration (feature engineering, Ridge fitting, rolling inference, NLP parsing, risk classification, and Policy C optimization) executes in **4.59 milliseconds**.
- The entire batch of 10 benchmark SKUs with multiple scenarios completes in under **0.5 seconds**, fully supporting real-time interactive decision support.

