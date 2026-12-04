import type {
  AnalyzeMessageResponse,
  DashboardAlertsResponse,
  DashboardOverviewResponse,
  ForecastEvaluationResponse,
  ForecastModelName,
  ForecastProductItem,
  ForecastResponse,
  InventoryDetailResponse,
  InventoryHealthResponse,
  InventoryListResponse,
  InventorySummaryResponse,
  OptimizationDetailResponse,
  OptimizationRecalculateResponse,
  OptimizationSettings,
  PolicyComparisonResponse,
  ProcurementRecommendationItem,
  ProcurementRecommendationsResponse,
  RecentActivityResponse,
  SupplierAlertsResponse,
  SupplierMessageItem,
  SupplierMessagesResponse,
} from '@/types/api';

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) || '';

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
    ...init,
  });
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const errBody = (await res.json()) as { detail?: string };
      if (errBody?.detail) message = errBody.detail;
    } catch {
      // ignore non-json error body
    }
    throw new Error(message);
  }
  return (await res.json()) as T;
}

export const api = {
  // Dashboard
  getDashboardOverview: () => request<DashboardOverviewResponse>('/api/dashboard/overview'),
  getDashboardAlerts: () => request<DashboardAlertsResponse>('/api/dashboard/alerts'),
  getInventoryHealth: () => request<InventoryHealthResponse>('/api/dashboard/inventory-health'),
  getRecentActivity: () => request<RecentActivityResponse>('/api/dashboard/recent-activity'),

  // Inventory
  getInventory: (params?: { q?: string; stock_status?: string; supplier_status?: string }) => {
    const qs = new URLSearchParams();
    if (params?.q) qs.set('q', params.q);
    if (params?.stock_status && params.stock_status !== 'ALL') qs.set('stock_status', params.stock_status);
    if (params?.supplier_status && params.supplier_status !== 'ALL') qs.set('supplier_status', params.supplier_status);
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request<InventoryListResponse>(`/api/inventory${suffix}`);
  },
  getInventorySummary: () => request<InventorySummaryResponse>('/api/inventory/summary'),
  getInventoryDetail: (sku: string) => request<InventoryDetailResponse>(`/api/inventory/${encodeURIComponent(sku)}`),

  // Forecasting
  getForecastProducts: () => request<ForecastProductItem[]>('/api/forecast/products'),
  getForecast: (sku: string, model: ForecastModelName = 'Ridge', historyWindow = 60) =>
    request<ForecastResponse>(
      `/api/forecast/${encodeURIComponent(sku)}?model_name=${model}&history_window_days=${historyWindow}`,
    ),
  generateForecast: (sku: string, model: ForecastModelName, historyWindow = 60) =>
    request<ForecastResponse>('/api/forecast/generate', {
      method: 'POST',
      body: JSON.stringify({ sku_id: sku, model_name: model, history_window_days: historyWindow }),
    }),
  getForecastEvaluation: (sku: string) =>
    request<ForecastEvaluationResponse>(`/api/forecast/${encodeURIComponent(sku)}/evaluation`),

  // Suppliers
  getSupplierMessages: (params?: { classification?: string; q?: string }) => {
    const qs = new URLSearchParams();
    if (params?.classification && params.classification !== 'ALL') qs.set('classification', params.classification);
    if (params?.q) qs.set('q', params.q);
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request<SupplierMessagesResponse>(`/api/suppliers/messages${suffix}`);
  },
  getSupplierMessageDetail: (messageId: string) =>
    request<SupplierMessageItem>(`/api/suppliers/messages/${encodeURIComponent(messageId)}`),
  getSupplierAlerts: () => request<SupplierAlertsResponse>('/api/suppliers/alerts'),
  analyzeSupplierMessage: (messageText: string) =>
    request<AnalyzeMessageResponse>('/api/suppliers/analyze', {
      method: 'POST',
      body: JSON.stringify({ message_text: messageText }),
    }),

  // Optimization
  getOptimizationSettings: () => request<OptimizationSettings>('/api/optimization/settings'),
  getOptimizationDetail: (sku: string) =>
    request<OptimizationDetailResponse>(`/api/optimization/${encodeURIComponent(sku)}`),
  recalculateOptimization: (settings: OptimizationSettings) =>
    request<OptimizationRecalculateResponse>('/api/optimization/recalculate', {
      method: 'POST',
      body: JSON.stringify(settings),
    }),

  // Procurement
  getProcurementRecommendations: (params?: { action?: string; priority?: string; q?: string }) => {
    const qs = new URLSearchParams();
    if (params?.action && params.action !== 'ALL') qs.set('action', params.action);
    if (params?.priority && params.priority !== 'ALL') qs.set('priority', params.priority);
    if (params?.q) qs.set('q', params.q);
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request<ProcurementRecommendationsResponse>(`/api/procurement/recommendations${suffix}`);
  },
  getProcurementDetail: (sku: string) =>
    request<ProcurementRecommendationItem>(`/api/procurement/recommendations/${encodeURIComponent(sku)}`),

  // Policies & Simulation
  getPolicyResults: () => request<PolicyComparisonResponse>('/api/policies/results'),
  runPolicySimulation: (payload: {
    top_n_skus: number;
    service_level: number;
    base_lead_time_days: number;
    random_seed?: number;
  }) =>
    request<PolicyComparisonResponse>('/api/policies/simulate', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
};
