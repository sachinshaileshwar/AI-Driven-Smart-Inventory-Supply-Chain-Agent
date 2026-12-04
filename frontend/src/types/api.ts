export type PolicyName = 'Policy A' | 'Policy B' | 'Policy C';
export type ForecastModelName = 'Ridge' | 'MA7' | 'Naive';

export interface OptimizationSettings {
  policy_name: PolicyName;
  top_n_skus: number;
  service_level: number;
  base_lead_time_days: number;
}

export interface DemandSeriesPoint {
  date: string;
  actual_units: number | null;
  forecast_units: number | null;
}

export interface SupplierClassificationSlice {
  status: string;
  label: string;
  count: number;
}

export interface HealthMetricBar {
  label: string;
  percentage: number;
  status: string;
}

export interface AttentionProductItem {
  sku_id: string;
  product_name: string;
  available_stock: number;
  reorder_point: number;
  suggested_order_qty: number;
  supplier_status: string;
  supplier_label: string;
  action_needed: string;
}

export interface DashboardOverviewResponse {
  products_tracked: number;
  total_stock_available: number;
  products_to_restock: number;
  supplier_issues: number;
  active_alerts_count: number;
  last_updated: string;
  settings: OptimizationSettings;
  demand_series: DemandSeriesPoint[];
  supplier_breakdown: SupplierClassificationSlice[];
  attention_items: AttentionProductItem[];
}

export interface DashboardAlertItem {
  sku_id: string;
  product_name: string;
  supplier_id: string;
  alert_type: string;
  severity: string;
  title: string;
  message: string;
}

export interface DashboardAlertsResponse {
  total_alerts: number;
  alerts: DashboardAlertItem[];
}

export interface InventoryHealthResponse {
  total_products: number;
  healthy_count: number;
  running_low_count: number;
  restock_needed_count: number;
  out_of_stock_count: number;
  health_bars: HealthMetricBar[];
}

export interface RecentActivityItem {
  sku_id: string;
  product_name: string;
  supplier_id: string;
  event_date: string;
  classification: string;
  label: string;
  summary: string;
  is_synthetic: boolean;
}

export interface RecentActivityResponse {
  items: RecentActivityItem[];
}

export interface InventoryItem {
  sku_id: string;
  product_name: string;
  supplier_id: string;
  available_stock: number;
  pipeline_stock: number;
  inventory_position: number;
  average_daily_sales: number;
  expected_daily_demand: number;
  expected_delivery_days: number;
  base_lead_time_days: number;
  reorder_point: number;
  safety_stock: number;
  suggested_order_qty: number;
  should_reorder: boolean;
  unit_cost: number;
  stock_status: string;
  stock_condition_label: string;
  supplier_risk_status: string;
  supplier_status_label: string;
}

export interface InventoryListResponse {
  total: number;
  items: InventoryItem[];
}

export interface InventorySummaryResponse {
  total_products: number;
  total_available_stock: number;
  restock_needed_count: number;
  running_low_count: number;
  healthy_count: number;
  out_of_stock_count: number;
  average_reorder_point: number;
}

export interface SalesTrendPoint {
  date: string;
  units_sold: number;
}

export interface InventoryDetailResponse {
  item: InventoryItem;
  sales_trend: SalesTrendPoint[];
}

export interface ForecastProductItem {
  sku_id: string;
  product_name: string;
  default_model: string;
}

export interface ForecastHistoryPoint {
  date: string;
  units_sold: number;
}

export interface ForecastPoint {
  step: string;
  date: string;
  predicted_units: number;
  lower_bound: number;
  upper_bound: number;
}

export interface ForecastMetricsSummary {
  model_name: string;
  model_display_name: string;
  overall_mae: number;
  overall_rmse: number;
  validation_sigma_e: number;
  total_7day_forecast: number;
  daily_mean_forecast: number;
  recent_30day_mean: number;
  reliability_label: string;
  reliability_tone: string;
  plain_explanation: string;
}

export interface ForecastResponse {
  sku_id: string;
  product_name: string;
  horizon_days: number;
  history: ForecastHistoryPoint[];
  forecast: ForecastPoint[];
  metrics: ForecastMetricsSummary;
}

export interface ForecastEvaluationRow {
  model: string;
  mae: number;
  rmse: number;
  sigma_e: number;
  total_7day_forecast: number;
}

export interface ForecastEvaluationResponse {
  sku_id: string;
  product_name: string;
  comparisons: ForecastEvaluationRow[];
}

export interface SupplierMessageItem {
  message_id: string;
  supplier_id: string;
  sku_id: string;
  product_name: string;
  sent_date: string | null;
  message_text: string;
  summary: string;
  evidence_snippet: string;
  risk_status: string;
  classification_label: string;
  reported_delay_days: number | null;
  reason: string | null;
  what_it_means: string;
  suggested_attention: string;
  is_synthetic: boolean;
  provenance_label: string;
  confidence_score: number;
}

export interface SupplierSummaryResponse {
  total_messages: number;
  confirmed_delays: number;
  possible_disruptions: number;
  normal_updates: number;
  needs_review: number;
}

export interface SupplierMessagesResponse {
  total: number;
  summary: SupplierSummaryResponse;
  messages: SupplierMessageItem[];
}

export interface SupplierAlertsResponse {
  total: number;
  alerts: SupplierMessageItem[];
}

export interface AnalyzeMessageResponse {
  risk_status: string;
  classification_label: string;
  reported_delay_days: number | null;
  evidence_text: string;
  reason: string | null;
  what_it_means: string;
  suggested_attention: string;
  confidence_score: number;
}

export interface OptimizationDetailResponse {
  sku_id: string;
  product_name: string;
  supplier_id: string;
  policy_name: string;
  forecast_model: string;
  current_stock: number;
  pipeline_stock: number;
  inventory_position: number;
  extra_safety_buffer: number;
  restock_warning_level: number;
  suggested_order_size: number;
  recommended_order_quantity: number;
  should_reorder: boolean;
  expected_delivery_days: number;
  base_lead_time_days: number;
  average_daily_sales: number;
  expected_daily_sales: number;
  supplier_risk_status: string;
  supplier_status_label: string;
  recommendation_headline: string;
  recommendation_detail: string;
  supplier_notice: string;
  unit_cost: number;
  holding_cost_annual: number;
  order_fixed_cost: number;
  service_level_target: number;
  forecast_sigma_e: number;
  lead_time_variance: number;
  technical_explanation: string;
}

export interface OptimizationRecalculateResponse {
  status: string;
  completed_at: string;
  duration_seconds: number;
  skus_processed: number;
  settings: OptimizationSettings;
  warnings: string[];
}

export interface ProcurementRecommendationItem {
  sku_id: string;
  product_name: string;
  supplier_id: string;
  current_stock: number;
  pipeline_stock: number;
  inventory_position: number;
  restock_warning_level: number;
  suggested_quantity: number;
  should_reorder: boolean;
  priority: string;
  priority_label: string;
  reason: string;
  supplier_risk_status: string;
  supplier_status_label: string;
  expected_delivery_days: number;
  unit_cost: number;
  estimated_order_cost: number;
  technical_explanation: string;
}

export interface ProcurementRecommendationsResponse {
  total_evaluated: number;
  orders_suggested: number;
  total_suggested_units: number;
  estimated_total_cost: number;
  advisory_notice: string;
  recommendations: ProcurementRecommendationItem[];
}

export interface PolicyComparisonRow {
  policy_name: string;
  display_name: string;
  sku_count: number;
  simulation_days: number;
  total_demand: number;
  units_fulfilled: number;
  units_unfulfilled: number;
  stockout_days: number;
  stockout_frequency: number;
  fill_rate: number;
  average_inventory: number;
  total_holding_cost: number;
  average_daily_holding_cost: number;
  ordering_cost: number;
  stockout_cost: number;
  total_inventory_cost: number;
  number_of_purchase_orders: number;
  average_replenishment_lead_time: number;
}

export interface SKUSimulationMetricRow {
  sku_id: string;
  product_name: string;
  policy_name: string;
  total_demand: number;
  units_fulfilled: number;
  units_unfulfilled: number;
  stockout_days: number;
  stockout_frequency: number;
  fill_rate: number;
  average_inventory: number;
  total_holding_cost: number;
  ordering_cost: number;
  stockout_cost: number;
  total_inventory_cost: number;
  number_of_purchase_orders: number;
  average_replenishment_lead_time: number;
}

export interface PolicyComparisonResponse {
  selected_policy: string;
  start_date: string;
  end_date: string;
  simulation_days: number;
  skus_evaluated: string[];
  config: Record<string, unknown>;
  policies: PolicyComparisonRow[];
  sku_results: SKUSimulationMetricRow[];
}
