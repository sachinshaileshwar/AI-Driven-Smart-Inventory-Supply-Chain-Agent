import React from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AppRoutes } from '@/app/App';
import { api } from '@/services/api';

vi.mock('@/services/api', () => ({
  api: {
    getOptimizationSettings: vi.fn().mockResolvedValue({
      policy_name: 'Policy C',
      top_n_skus: 5,
      service_level: 0.95,
      base_lead_time_days: 7,
    }),
    getDashboardOverview: vi.fn().mockResolvedValue({
      products_tracked: 5,
      total_stock_available: 6500,
      products_to_restock: 2,
      supplier_issues: 3,
      active_alerts_count: 4,
      last_updated: '2026-12-01T10:00:00',
      settings: { policy_name: 'Policy C', top_n_skus: 5, service_level: 0.95, base_lead_time_days: 7 },
      demand_series: [{ date: '2026-11-30', actual_units: 120, forecast_units: 120 }],
      supplier_breakdown: [{ status: 'CONFIRMED_DELAY', label: 'Confirmed Delay', count: 1 }],
      attention_items: [
        {
          sku_id: '22197',
          product_name: 'SMALL POPCORN HOLDER',
          available_stock: 420,
          reorder_point: 7789,
          suggested_order_qty: 12394,
          supplier_status: 'CONFIRMED_DELAY',
          supplier_label: 'Confirmed Delay',
          action_needed: 'Restocking Needed',
        },
      ],
    }),
    getInventoryHealth: vi.fn().mockResolvedValue({
      total_products: 5,
      healthy_count: 3,
      running_low_count: 0,
      restock_needed_count: 2,
      out_of_stock_count: 0,
      health_bars: [{ label: 'Stock Availability', percentage: 60, status: 'purple' }],
    }),
    getRecentActivity: vi.fn().mockResolvedValue({ items: [] }),
    getInventory: vi.fn().mockResolvedValue({
      total: 1,
      items: [
        {
          sku_id: '22197',
          product_name: 'SMALL POPCORN HOLDER',
          supplier_id: 'SUP_22197',
          available_stock: 420,
          pipeline_stock: 0,
          inventory_position: 420,
          average_daily_sales: 839.2,
          expected_daily_demand: 820.5,
          expected_delivery_days: 9,
          base_lead_time_days: 7,
          reorder_point: 7789.5,
          safety_stock: 1915.1,
          suggested_order_qty: 12394,
          should_reorder: true,
          unit_cost: 0.85,
          stock_status: 'REORDER_TRIGGERED',
          stock_condition_label: 'Restocking Needed',
          supplier_risk_status: 'CONFIRMED_DELAY',
          supplier_status_label: 'Confirmed Delay',
        },
      ],
    }),
    getInventorySummary: vi.fn().mockResolvedValue({
      total_products: 1,
      total_available_stock: 420,
      restock_needed_count: 1,
      running_low_count: 0,
      healthy_count: 0,
      out_of_stock_count: 0,
      average_reorder_point: 7789.5,
    }),
    getInventoryDetail: vi.fn().mockResolvedValue({
      item: {
        sku_id: '22197',
        product_name: 'SMALL POPCORN HOLDER',
        supplier_id: 'SUP_22197',
        available_stock: 420,
        pipeline_stock: 0,
        inventory_position: 420,
        average_daily_sales: 839.2,
        expected_daily_demand: 820.5,
        expected_delivery_days: 9,
        base_lead_time_days: 7,
        reorder_point: 7789.5,
        safety_stock: 1915.1,
        suggested_order_qty: 12394,
        should_reorder: true,
        unit_cost: 0.85,
        stock_status: 'REORDER_TRIGGERED',
        stock_condition_label: 'Restocking Needed',
        supplier_risk_status: 'CONFIRMED_DELAY',
        supplier_status_label: 'Confirmed Delay',
      },
      sales_trend: [{ date: '2026-11-30', units_sold: 400 }],
    }),
    getForecastProducts: vi.fn().mockResolvedValue([
      { sku_id: '22197', product_name: 'SMALL POPCORN HOLDER', default_model: 'Ridge' },
    ]),
    getForecast: vi.fn().mockResolvedValue({
      sku_id: '22197',
      product_name: 'SMALL POPCORN HOLDER',
      horizon_days: 7,
      history: [{ date: '2026-11-30', units_sold: 400 }],
      forecast: [{ step: 'Day 1', date: '2026-12-01', predicted_units: 420, lower_bound: 390, upper_bound: 450 }],
      metrics: {
        model_name: 'Ridge',
        model_display_name: 'Smart Pattern Forecast',
        overall_mae: 12.4,
        overall_rmse: 18.2,
        validation_sigma_e: 11.1,
        total_7day_forecast: 2940,
        daily_mean_forecast: 420,
        recent_30day_mean: 405,
        reliability_label: 'High Reliability',
        reliability_tone: 'success',
        plain_explanation: 'Uses recent sales trends.',
      },
    }),
    getForecastEvaluation: vi.fn().mockResolvedValue({ sku_id: '22197', product_name: 'SMALL POPCORN HOLDER', comparisons: [] }),
    getSupplierMessages: vi.fn().mockResolvedValue({
      total: 2,
      summary: { total_messages: 2, confirmed_delays: 1, possible_disruptions: 1, normal_updates: 0, needs_review: 0 },
      messages: [
        {
          message_id: 'MSG_1',
          supplier_id: 'SUP_22197',
          sku_id: '22197',
          product_name: 'SMALL POPCORN HOLDER',
          sent_date: '2026-11-30',
          message_text: 'Shipment delayed by 2 days due to customs inspection.',
          summary: 'Shipment delayed by 2 days due to customs inspection.',
          evidence_snippet: 'Shipment delayed by 2 days due to customs inspection.',
          risk_status: 'CONFIRMED_DELAY',
          classification_label: 'Confirmed Delay',
          reported_delay_days: 2,
          reason: 'Customs inspection',
          what_it_means: 'The delivery may arrive later than originally expected.',
          suggested_attention: 'Review available stock.',
          is_synthetic: true,
          provenance_label: 'Simulated Scenario',
          confidence_score: 1.0,
        },
      ],
    }),
    getSupplierAlerts: vi.fn().mockResolvedValue({ total: 0, alerts: [] }),
    analyzeSupplierMessage: vi.fn(),
    getOptimizationDetail: vi.fn().mockResolvedValue({
      sku_id: '22197',
      product_name: 'SMALL POPCORN HOLDER',
      supplier_id: 'SUP_22197',
      policy_name: 'Policy C',
      forecast_model: 'Ridge',
      current_stock: 420,
      pipeline_stock: 0,
      inventory_position: 420,
      extra_safety_buffer: 1915.1,
      restock_warning_level: 7789.5,
      suggested_order_size: 13421,
      recommended_order_quantity: 12394,
      should_reorder: true,
      expected_delivery_days: 9,
      base_lead_time_days: 7,
      average_daily_sales: 839.2,
      expected_daily_sales: 820.5,
      supplier_risk_status: 'CONFIRMED_DELAY',
      supplier_status_label: 'Confirmed Delay',
      recommendation_headline: 'Restocking is recommended.',
      recommendation_detail: 'Stock has reached warning level.',
      supplier_notice: 'Supplier delivery issue detected.',
      unit_cost: 0.85,
      holding_cost_annual: 0.17,
      order_fixed_cost: 50,
      service_level_target: 0.95,
      forecast_sigma_e: 11.1,
      lead_time_variance: 0,
      technical_explanation: 'ROP = 7789.5',
    }),
    recalculateOptimization: vi.fn(),
    getProcurementRecommendations: vi.fn().mockResolvedValue({
      total_evaluated: 1,
      orders_suggested: 1,
      total_suggested_units: 12394,
      estimated_total_cost: 10534.9,
      advisory_notice: 'Advisory recommendations only — these suggestions do not represent executed purchase orders.',
      recommendations: [
        {
          sku_id: '22197',
          product_name: 'SMALL POPCORN HOLDER',
          supplier_id: 'SUP_22197',
          current_stock: 420,
          pipeline_stock: 0,
          inventory_position: 420,
          restock_warning_level: 7789.5,
          suggested_quantity: 12394,
          should_reorder: true,
          priority: 'HIGH',
          priority_label: 'High',
          reason: 'Stock is below warning level.',
          supplier_risk_status: 'CONFIRMED_DELAY',
          supplier_status_label: 'Confirmed Delay',
          expected_delivery_days: 9,
          unit_cost: 0.85,
          estimated_order_cost: 10534.9,
          technical_explanation: 'Order 12394',
        },
      ],
    }),
    getPolicyResults: vi.fn().mockResolvedValue({
      selected_policy: 'Policy C',
      start_date: '2011-11-01',
      end_date: '2011-12-09',
      simulation_days: 39,
      skus_evaluated: ['22197'],
      config: {},
      policies: [
        {
          policy_name: 'Policy C',
          display_name: 'Policy C — Forecast & Supplier-Aware',
          sku_count: 5,
          simulation_days: 39,
          total_demand: 38208,
          units_fulfilled: 35372,
          units_unfulfilled: 2836,
          stockout_days: 5,
          stockout_frequency: 0.0256,
          fill_rate: 0.9258,
          average_inventory: 51247.6,
          total_holding_cost: 1034.33,
          average_daily_holding_cost: 26.52,
          ordering_cost: 500,
          stockout_cost: 9728.39,
          total_inventory_cost: 11262.72,
          number_of_purchase_orders: 10,
          average_replenishment_lead_time: 8.3,
        },
      ],
      sku_results: [],
    }),
    runPolicySimulation: vi.fn(),
  },
}));

function renderApp(initialRoute = '/') {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[initialRoute]}>
        <AppRoutes />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe('Smart Inventory Agent React App', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders Overview dashboard with real KPIs and no raw HTML', async () => {
    renderApp('/');
    expect(await screen.findByText('Products Tracked')).toBeInTheDocument();
    expect(screen.getByText('SMALL POPCORN HOLDER')).toBeInTheDocument();
    expect(screen.queryByText(/<span class=/i)).not.toBeInTheDocument();
  });

  it('navigates to Inventory Management and filters catalogue', async () => {
    renderApp('/inventory');
    expect(await screen.findByText('Product Catalogue')).toBeInTheDocument();
    const searchInput = screen.getByLabelText('Search inventory');
    fireEvent.change(searchInput, { target: { value: '22197' } });
    await waitFor(() => {
      expect(api.getInventory).toHaveBeenCalledWith(expect.objectContaining({ q: '22197' }));
    });
  });

  it('renders Supplier Control Centre inbox and inspector without raw HTML', async () => {
    renderApp('/suppliers');
    expect(await screen.findByText('Original Supplier Message')).toBeInTheDocument();
    expect(screen.getAllByText('Simulated Scenario').length).toBeGreaterThan(0);
    expect(screen.getByText('Customs inspection')).toBeInTheDocument();
    expect(screen.queryByText(/<span class=/i)).not.toBeInTheDocument();
  });

  it('renders Demand Forecasting, Smart Restocking, Procurement, and Policy Performance pages', async () => {
    renderApp('/forecasting');
    expect(await screen.findByText(/Expected Sales by Day/i)).toBeInTheDocument();

    renderApp('/optimization');
    expect(await screen.findByText(/Restocking is recommended/i)).toBeInTheDocument();

    renderApp('/procurement');
    expect(await screen.findByText(/Advisory recommendations only/i)).toBeInTheDocument();

    renderApp('/policies');
    expect(await screen.findByText(/Strategy Comparison Ledger/i)).toBeInTheDocument();
  });
});
