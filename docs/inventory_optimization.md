# Inventory Optimization & Decision Support Layer Documentation

**Project:** AI-Driven Smart Inventory & Supply Chain Agent: Integrating Demand Forecasting and Supplier Risk Analysis for Intelligent Inventory Optimization  
**Reference Document:** `ARCHITECTURE.md` §12, §13, §14  
**Primary Research Basis:** *AI-Driven Smart Inventory & Supply Chain Agent* (Research Paper & Architecture Alignment)  
**Implementation Modules:** `src/optimization/models.py`, `src/optimization/calculator.py`, `src/optimization/service.py`

---

## 1. Overview and Objective

The Inventory Optimization and Decision Support Layer serves as the deterministic operational engine of the system. It bridges statistical demand forecasts (from the forecasting engine) and parsed logistics signals (from the NLP supplier risk module) with classical multi-echelon inventory control formulas.

The layer computes:
1. **Average Daily Demand ($\bar{d}$)**: Historical and forecast-driven daily demand metrics.
2. **Effective Lead Time ($L_{\text{eff}}$)**: Dynamic adjustments reflecting confirmed supplier logistics delays.
3. **Demand and Lead-Time Uncertainty ($\sigma_D, \sigma_e, \sigma_L^2$)**: Out-of-sample forecast residual variance and supplier lead-time variance.
4. **Safety Stock ($SS$)**: Dynamic buffer calculation across benchmark policies (A, B, C).
5. **Reorder Point ($ROP$)**: Lead-time demand plus safety stock buffer.
6. **Economic Order Quantity ($EOQ$)**: Annualized Wilson lot-sizing formula balancing fixed order costs against inventory holding costs.
7. **Recommended Replenishment Order Quantity ($Q_{\text{order}}$)**: Position-aware order quantity triggering when inventory position falls below the reorder point.
8. **Rule-Based Operational Alerts & Action Priority**: Prioritized operational warnings for stockouts, buffer breaches, supplier delays, and data quality degradation.

All calculations are completely **deterministic, side-effect-free, testable, and explainable**.

---

## 2. Policy Definitions and Mathematical Formulations

The engine implements the three benchmark policies defined in `ARCHITECTURE.md` §14:

### Policy A: Baseline Static Rule
A classical inventory policy relying solely on historical demand averages and uncorrected historical sample standard deviation. It assumes supplier lead time is strictly static and unvarying.

- **Lead-Time Demand (LTD):**
  $$\text{LTD}_A = \bar{d}_{\text{hist}} \times L_0$$
  where $\bar{d}_{\text{hist}} = \frac{1}{T}\sum_{t=1}^T D_t$ over historical sales.
- **Safety Stock ($SS_A$):**
  $$SS_A = Z \cdot \sqrt{L_0} \cdot \sigma_D$$
  where $\sigma_D = \sqrt{\frac{1}{T-1}\sum_{t=1}^T (D_t - \bar{d}_{\text{hist}})^2}$ is the sample standard deviation of historical demand.
- **Reorder Point ($ROP_A$):**
  $$ROP_A = \text{LTD}_A + SS_A$$

---

### Policy B: Forecast-Informed Inventory Control
Replaces naive historical demand with rolling machine learning forecasts (7-day horizon) and substitutes demand standard deviation $\sigma_D$ with out-of-sample forecast residual uncertainty $\sigma_e$ (computed from historical backtesting/validation RMSE).

- **Lead-Time Demand ($\text{LTD}_B$):**
  Computed via the hybrid horizon method:
  $$\text{LTD}_B = \begin{cases}
  \sum_{k=1}^{L_0} \hat{y}_{t+k}, & \text{if } L_0 \le 7 \\
  \sum_{k=1}^7 \hat{y}_{t+k} + (L_0 - 7) \cdot \bar{d}_7, & \text{if } L_0 > 7
  \end{cases}$$
  where $\bar{d}_7 = \frac{1}{7}\sum_{k=1}^7 \hat{y}_{t+k}$.
- **Safety Stock ($SS_B$):**
  $$SS_B = Z \cdot \sqrt{L_0} \cdot \sigma_e$$
  where $\sigma_e$ is the standard deviation of forecast residuals.
- **Reorder Point ($ROP_B$):**
  $$ROP_B = \text{LTD}_B + SS_B$$

---

### Policy C: Integrated Demand-Forecast and Supplier-Risk Control (Proposed Agent)
Dynamically incorporates supplier delivery risk signals parsed from supplier communication messages into lead-time demand and safety stock sizing.

#### 1. Effective Lead Time ($L_{\text{eff}}$)
- For `CONFIRMED_DELAY` ($\Delta L$ explicitly confirmed in supplier message):
  $$L_{\text{eff}} = L_0 + \Delta L$$
- For `POTENTIAL_DISRUPTION`, `NORMAL_STATUS`, or `UNCLASSIFIED`:
  $$L_{\text{eff}} = L_0$$
  *(No arbitrary delay days are invented when no explicit numerical delay was confirmed).*

#### 2. Lead-Time Demand ($\text{LTD}_C$)
$$\text{LTD}_C = \begin{cases}
\sum_{k=1}^{L_{\text{eff}}} \hat{y}_{t+k}, & \text{if } L_{\text{eff}} \le 7 \\
\sum_{k=1}^7 \hat{y}_{t+k} + (L_{\text{eff}} - 7) \cdot \bar{d}_7, & \text{if } L_{\text{eff}} > 7
\end{cases}$$

#### 3. Safety Stock ($SS_C$)
- **Case C.1 — Confirmed Delay (`CONFIRMED_DELAY`):**
  Lead time is deterministically known to be $L_{\text{eff}}$. Lead-time variance is zero ($\sigma_L^2 = 0.0$).
  $$SS_{C,\text{confirmed}} = Z \cdot \sqrt{L_{\text{eff}}} \cdot \sigma_e$$
- **Case C.2 — Qualitative Disruption / Unclassified (`POTENTIAL_DISRUPTION` or `UNCLASSIFIED`):**
  Effective lead time remains $L_0$, but lead-time uncertainty $\sigma_L^2 > 0.0$ is introduced. Safety stock is computed via the classical bivariate convolution of demand uncertainty and lead-time uncertainty:
  $$SS_{C,\text{disruption}} = Z \cdot \sqrt{L_0 \sigma_e^2 + \bar{d}_{\text{forecast}}^2 \sigma_L^2}$$
  where:
  - $\sigma_L^2$ is sourced from historical supplier lead-time delivery records (`EMPIRICAL_HISTORICAL`) or conservative policy tiers (`CONFIGURED_EXPERIMENTAL_TIER`, default $4.0\text{ days}^2$).
  - $\bar{d}_{\text{forecast}} = \frac{1}{7}\sum_{k=1}^7 \hat{y}_{t+k}$ is the forecast mean daily demand over the planning horizon.

#### 4. Reorder Point ($ROP_C$)
$$ROP_C = \text{LTD}_C + SS_C$$

---

### Economic Order Quantity (EOQ) and Replenishment Lot Sizing

#### Annualized EOQ Formulation
The Economic Order Quantity balances ordering transaction costs against carrying inventory. Both demand and holding costs are evaluated on a **consistent annual basis**:
$$D_{\text{annual}} = \bar{d} \times 365$$
$$h = c \times i$$
$$\text{EOQ} = \sqrt{\frac{2 \cdot K \cdot D_{\text{annual}}}{h}} = \sqrt{\frac{2 \cdot K \cdot (\bar{d} \times 365)}{c \cdot i}}$$

where:
- $K$: Fixed order cost (\$ per purchase order event).
- $c$: Unit purchase cost (\$ per unit).
- $i$: Annual inventory holding rate (fraction per year, e.g., 0.20 = 20%/year).
- $h$: Annual holding cost per unit (\$ / unit / year).
- $\bar{d}$: Daily demand ($\bar{d}_{\text{hist}}$ for Policy A; $\bar{d}_{\text{forecast}}$ for Policies B and C).

#### Inventory Position and Order Recommendation
Inventory Position ($IP$) accounts for on-hand stock and on-order pipeline shipments minus backorders/commitments:
$$IP = I_{\text{on\_hand}} + I_{\text{pipeline}}$$

Reorder condition:
$$\text{Reorder Trigger} \iff IP \le ROP$$

Recommended order quantity ($Q_{\text{order}}$):
$$Q_{\text{order}} = \begin{cases}
0, & \text{if } IP > ROP \\
\max\left(Q_{\text{min}}, \lceil ROP + \text{EOQ} - IP \rceil\right), & \text{if } IP \le ROP
\end{cases}$$
where $Q_{\text{min}}$ is the optional minimum order quantity constraint.

---

## 3. Data Contracts and Interface Models

### Input Models
- `InventoryOptimizationInput` (alias: `OptimizationParameters`):
  - `sku_id` (str): Identifier for the stock keeping unit.
  - `historical_daily_demands` (List[float]): Non-negative historical demand series.
  - `forecast_point_forecasts` (List[float]): 7-day forward point predictions.
  - `forecast_std_error` (float): Out-of-sample forecast residual std $\sigma_e$.
  - `base_lead_time_days` (int): Nominal supplier lead time $L_0 > 0$.
  - `confirmed_delay_days` (int): Confirmed delay $\Delta L \ge 0$.
  - `lead_time_variance` (float): Supplier lead-time variance $\sigma_L^2 \ge 0$.
  - `variance_source` (str): Source tag (`"EMPIRICAL_HISTORICAL"`, `"CONFIGURED_EXPERIMENTAL_TIER"`, `"NONE"`).
  - `on_hand_inventory` (float): Current physical warehouse stock $\ge 0$.
  - `pipeline_inventory` (float): Outstanding open purchase order units $\ge 0$.
  - `service_level_target` (float): Target cycle service level (e.g., 0.95).
  - `z_score` (float): Normal distribution factor $Z \ge 0$.
  - `unit_cost` (float): Item cost $c > 0$.
  - `annual_holding_rate` (float): Carrying rate $i > 0$.
  - `order_fixed_cost` (float): Purchase order fee $K > 0$.
  - `min_order_qty` (int): Minimum batch size constraint $\ge 0$.
  - `supplier_risk_status` (str): Logistics status category.
  - `supplier_risk_evidence` (str): Verbatim text snippet justifying risk status.
  - `policy_name` (str): Policy identifier (`"Policy A"`, `"Policy B"`, `"Policy C"`).
  - `product_name` (Optional[str]): Human-readable product description.
  - `supplier_id` (Optional[str]): Associated supplier identifier.

### Output Result Containers
- `SafetyStockResult`: Sizing, uncertainty metric type, bivariate flag, and KaTeX formula representation.
- `ReorderPointResult`: ROP, lead-time demand, safety stock, and effective lead time.
- `EOQResult`: Optimal batch size, annualized demand, holding cost per unit, and formula string.
- `InventoryAlert`: Structured operational alerts with fields `alert_type`, `severity`, `message`, `sku_id`, `supplier_id`.
- `ReplenishmentRecommendation` (alias: `InventoryRecommendation`): Comprehensive container containing all decision outputs, alerts, priority tier, component calculation objects, and verbatim human-readable explanation.

---

## 4. Rule-Based Inventory Alerts & Action Priorities

The decision support service automatically evaluates operational conditions and tags recommendations with structured alerts and priority tiers:

| Alert Type | Trigger Condition | Severity | Description |
| :--- | :--- | :--- | :--- |
| `LOW_INVENTORY` | $I_{\text{on\_hand}} \le 0$ | `CRITICAL` | Stockout detected; zero physical inventory. |
| `LOW_INVENTORY` | $0 < I_{\text{on\_hand}} \le SS$ | `HIGH` | Inventory has breached the safety buffer. |
| `REORDER_REQUIRED` | $IP \le ROP$ | `HIGH` | Inventory position has breached the reorder point; order required. |
| `CONFIRMED_SUPPLIER_DELAY` | $\text{status} == \text{CONFIRMED\_DELAY}$ | `MEDIUM` | Supplier confirmed $\Delta L > 0$ days delay. |
| `POTENTIAL_SUPPLIER_DISRUPTION` | $\text{status} == \text{POTENTIAL\_DISRUPTION}$ | `MEDIUM` | Supplier issued disruption warning; variance applied. |
| `INSUFFICIENT_DATA` | Missing forecast / history $< 14$ days | `MEDIUM` / `LOW` | Data sparsity or model fallback detected. |

### Recommendation Priority Escalation
The recommendation is assigned one of four priority tiers:
1. `CRITICAL`: Immediate emergency action required ($I_{\text{on\_hand}} \le 0$ or $IP \le 0$).
2. `HIGH`: Urgent replenishment required ($IP \le ROP$ and $I_{\text{on\_hand}} \le SS$, or confirmed delay).
3. `MEDIUM`: Routine replenishment required ($IP \le ROP$, buffer intact).
4. `NONE`: Stock is healthy ($IP > ROP$); no replenishment order needed.

---

## 5. Architectural Integrity & Safety Guarantees

1. **No Data Leakage / Lookahead:**
   Demand forecasting models only feed historical backtested residuals ($\sigma_e$) and future point predictions ($\hat{y}_{t+k}$) into the optimization engine. Actual future test demand is strictly excluded.

2. **No Latent Simulation Ground-Truth Access:**
   The optimization service strictly ingests `SupplierRiskSignal` objects originating from NLP parsing. If any signal exposes latent simulation fields (such as `ground_truth_delay_days` or `ground_truth_status`), the service immediately raises a `ValueError`.

3. **Product & Supplier Association Integrity:**
   The service validates that risk signals and demand forecasts reference the exact SKU requested and match the expected supplier ID (`expected_supplier_id`), preventing cross-supplier signal corruption.

4. **Deterministic and Explainable:**
   All numerical operations are pure, reproducible mathematical functions. Every recommendation produces an audit-ready multi-line textual explanation detailing each term in the calculation.

---

## 6. Edge Cases and Handling

- **Zero Demand:** If historical and forecast demands are 0, $\text{EOQ} = 0$, $SS = 0$, $\text{ROP} = 0$, and $Q_{\text{order}} = 0$. The engine operates safely without division-by-zero errors.
- **High Demand Surge:** Elevated forecasts dynamically raise $\text{LTD}$ and $\text{ROP}$, increasing $Q_{\text{order}}$ and escalating priority to `HIGH` or `CRITICAL`.
- **Pipeline Inventory:** Large outstanding purchase orders inflate $IP = I_{\text{on\_hand}} + I_{\text{pipeline}}$, preventing redundant over-ordering when orders are already in transit.
- **Missing Forecast Fallback:** When `allow_missing_forecast=True`, the engine smoothly falls back to historical daily demand averages and tags the recommendation with an `INSUFFICIENT_DATA` alert.

