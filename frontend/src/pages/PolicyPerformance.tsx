import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { AlertTriangle, CheckCircle2, Layers, Package, Play } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '@/services/api';
import { KpiCard } from '@/components/ui/KpiCard';
import { EmptyState, ErrorState, LoadingSkeleton, SectionHeader } from '@/components/ui/StateBlocks';

const POLICY_COLORS: Record<string, string> = {
  'Policy A': '#7C8797',
  'Policy B': '#16A085',
  'Policy C': '#5746D8',
};

export const PolicyPerformance: React.FC = () => {
  const queryClient = useQueryClient();
  const [showSkuTable, setShowSkuTable] = useState(false);

  const policyQuery = useQuery({
    queryKey: ['policy-comparison'],
    queryFn: api.getPolicyResults,
  });

  const settingsQuery = useQuery({
    queryKey: ['optimization-settings'],
    queryFn: api.getOptimizationSettings,
  });

  const simulateMutation = useMutation({
    mutationFn: () => {
      const s = settingsQuery.data ?? {
        policy_name: 'Policy C',
        top_n_skus: 5,
        service_level: 0.95,
        base_lead_time_days: 7,
      };
      return api.runPolicySimulation({
        top_n_skus: s.top_n_skus,
        service_level: s.service_level,
        base_lead_time_days: s.base_lead_time_days,
        random_seed: 42,
      });
    },
    onSuccess: (updated) => {
      queryClient.setQueryData(['policy-comparison'], updated);
    },
  });

  if (policyQuery.isLoading) return <LoadingSkeleton rows={3} />;
  if (policyQuery.isError) {
    return (
      <ErrorState
        message={(policyQuery.error as Error).message}
        onRetry={() => policyQuery.refetch()}
      />
    );
  }

  const data = policyQuery.data;
  if (!data || data.policies.length === 0) {
    return (
      <EmptyState
        title="No Simulation Results Found"
        description="Run the three-policy simulation to compare restocking strategies."
      />
    );
  }

  const selected =
    data.policies.find((p) => p.policy_name === data.selected_policy) ?? data.policies[data.policies.length - 1];

  const chartData = data.policies.map((p) => ({
    ...p,
    fill_rate_pct: Number((p.fill_rate * 100).toFixed(2)),
  }));

  return (
    <div className="space-y-5">
      {/* Simulation Window & Explicit Run Button */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-border bg-surface px-4 py-3 shadow-card">
        <div className="text-xs text-muted">
          Evaluation Period: <strong className="text-ink">{data.start_date}</strong> to{' '}
          <strong className="text-ink">{data.end_date}</strong> ({data.simulation_days} days) &middot;{' '}
          <strong className="text-ink">{data.skus_evaluated.length} products</strong> ({data.skus_evaluated.join(', ')})
        </div>
        <button
          type="button"
          onClick={() => simulateMutation.mutate()}
          disabled={simulateMutation.isPending}
          className="inline-flex items-center gap-1.5 rounded-lg bg-brand px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-brand-hover disabled:opacity-60"
        >
          <Play className="h-3.5 w-3.5" />
          {simulateMutation.isPending ? 'Running Simulation...' : 'Re-Run Simulation'}
        </button>
      </div>

      {/* Selected Policy Summary Strip */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          index={0}
          label={`Demand Fulfilled (${selected.policy_name})`}
          value={selected.fill_rate * 100}
          decimals={2}
          suffix="%"
          subtitle={`${selected.units_fulfilled.toLocaleString()} of ${selected.total_demand.toLocaleString()} units`}
          icon={CheckCircle2}
          tone="success"
        />
        <KpiCard
          index={1}
          label="Unfulfilled Demand"
          value={selected.units_unfulfilled}
          suffix=" units"
          subtitle={`${selected.stockout_days} days products ran out`}
          icon={AlertTriangle}
          tone="critical"
        />
        <KpiCard
          index={2}
          label="Average Inventory"
          value={Math.round(selected.average_inventory)}
          suffix=" units"
          subtitle="Daily stock held across products"
          icon={Layers}
          tone="teal"
        />
        <KpiCard
          index={3}
          label="Total Cost"
          value={selected.total_inventory_cost}
          prefix="$"
          decimals={2}
          subtitle={`${selected.number_of_purchase_orders} purchase orders placed`}
          icon={Package}
          tone="purple"
        />
      </div>

      {/* Grouped Bar Charts + Stacked Cost Comparison */}
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
        <div className="rounded-xl border border-border bg-surface p-5 shadow-card">
          <SectionHeader title="Demand Fulfilled (%)" subtitle="Higher is better for customer availability" />
          <div className="h-[280px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData} margin={{ top: 10, right: 16, left: 0, bottom: 4 }}>
                <CartesianGrid stroke="#EEF0F5" strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="policy_name" tick={{ fill: '#18212F', fontSize: 12 }} />
                <YAxis domain={[0, 105]} tick={{ fill: '#697586', fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="fill_rate_pct" name="Demand Fulfilled (%)" radius={[6, 6, 0, 0]}>
                  {chartData.map((entry) => (
                    <Cell key={entry.policy_name} fill={POLICY_COLORS[entry.policy_name] || '#5746D8'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-border bg-surface p-5 shadow-card">
          <SectionHeader title="Stacked Cost Breakdown ($)" subtitle="Holding, ordering, and unfulfilled-demand penalty costs" />
          <div className="h-[280px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData} margin={{ top: 10, right: 16, left: 0, bottom: 4 }}>
                <CartesianGrid stroke="#EEF0F5" strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="policy_name" tick={{ fill: '#18212F', fontSize: 12 }} />
                <YAxis tick={{ fill: '#697586', fontSize: 11 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: '12px' }} />
                <Bar dataKey="total_holding_cost" name="Holding Cost" stackId="cost" fill="#5746D8" />
                <Bar dataKey="ordering_cost" name="Ordering Cost" stackId="cost" fill="#16A085" />
                <Bar dataKey="stockout_cost" name="Stockout Cost" stackId="cost" fill="#DC4C4C" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Comparative Table */}
      <div className="rounded-xl border border-border bg-surface p-5 shadow-card">
        <SectionHeader
          title="Strategy Comparison Ledger"
          right={
            <button
              type="button"
              onClick={() => setShowSkuTable((s) => !s)}
              className="text-xs font-semibold text-brand hover:underline"
            >
              {showSkuTable ? 'Hide Product Breakdown' : 'Show Product Breakdown'}
            </button>
          }
        />
        <div className="overflow-x-auto">
          <table className="w-full text-left text-[13px]">
            <thead>
              <tr className="border-b border-border text-[11px] font-semibold uppercase tracking-wider text-muted">
                <th className="py-2.5 pr-3">Strategy</th>
                <th className="py-2.5 px-2 text-right">Demand Fulfilled</th>
                <th className="py-2.5 px-2 text-right">Unfulfilled</th>
                <th className="py-2.5 px-2 text-right">Days Ran Out</th>
                <th className="py-2.5 px-2 text-right">Fill Rate</th>
                <th className="py-2.5 px-2 text-right">Avg Inventory</th>
                <th className="py-2.5 px-2 text-right">Total Cost</th>
                <th className="py-2.5 px-2 text-right">Orders</th>
                <th className="py-2.5 pl-2 text-right">Avg Delivery</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#EFF1F6]">
              {data.policies.map((p) => (
                <tr key={p.policy_name} className="hover:bg-canvas/70">
                  <td className="py-3 pr-3 font-semibold text-ink">{p.display_name}</td>
                  <td className="py-3 px-2 text-right tabular-nums">{p.units_fulfilled.toLocaleString()}</td>
                  <td className="py-3 px-2 text-right font-medium text-status-critical tabular-nums">
                    {p.units_unfulfilled.toLocaleString()}
                  </td>
                  <td className="py-3 px-2 text-right tabular-nums">{p.stockout_days}</td>
                  <td className="py-3 px-2 text-right font-semibold text-status-success tabular-nums">
                    {(p.fill_rate * 100).toFixed(2)}%
                  </td>
                  <td className="py-3 px-2 text-right tabular-nums">{p.average_inventory.toLocaleString()}</td>
                  <td className="py-3 px-2 text-right font-semibold text-ink tabular-nums">
                    ${p.total_inventory_cost.toLocaleString(undefined, { minimumFractionDigits: 2 })}
                  </td>
                  <td className="py-3 px-2 text-right tabular-nums">{p.number_of_purchase_orders}</td>
                  <td className="py-3 pl-2 text-right tabular-nums">{p.average_replenishment_lead_time.toFixed(1)} d</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {showSkuTable && data.sku_results.length > 0 && (
          <div className="mt-5 overflow-x-auto border-t border-border pt-4">
            <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted">
              Product-Level Simulation Results
            </h3>
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-border text-[11px] uppercase text-muted">
                  <th className="py-2 pr-2">Product</th>
                  <th className="py-2 px-2">Policy</th>
                  <th className="py-2 px-2 text-right">Total Demand</th>
                  <th className="py-2 px-2 text-right">Unfulfilled</th>
                  <th className="py-2 px-2 text-right">Avg Inventory</th>
                  <th className="py-2 pl-2 text-right">Total Cost</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EFF1F6]">
                {data.sku_results.map((sr, i) => (
                  <tr key={`${sr.sku_id}-${sr.policy_name}-${i}`}>
                    <td className="py-2 pr-2 font-medium text-ink">
                      {sr.product_name} ({sr.sku_id})
                    </td>
                    <td className="py-2 px-2">{sr.policy_name}</td>
                    <td className="py-2 px-2 text-right tabular-nums">{sr.total_demand.toLocaleString()}</td>
                    <td className="py-2 px-2 text-right tabular-nums">{sr.units_unfulfilled.toLocaleString()}</td>
                    <td className="py-2 px-2 text-right tabular-nums">{sr.average_inventory.toLocaleString()}</td>
                    <td className="py-2 pl-2 text-right tabular-nums">${sr.total_inventory_cost.toFixed(2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Business Explanations */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <div className="rounded-xl border border-border bg-surface p-4 shadow-card">
          <div className="text-xs font-bold text-ink">Policy A — Traditional Restocking</div>
          <p className="mt-1.5 text-xs leading-relaxed text-muted">
            Uses static historical sales averages and assumes deliveries always arrive on schedule.
          </p>
        </div>
        <div className="rounded-xl border border-border bg-surface p-4 shadow-card">
          <div className="text-xs font-bold text-teal">Policy B — Forecast-Based Restocking</div>
          <p className="mt-1.5 text-xs leading-relaxed text-muted">
            Uses 7-day demand forecasts to adjust restock warning levels while assuming nominal supplier delivery times.
          </p>
        </div>
        <div className="rounded-xl border border-border bg-surface p-4 shadow-card">
          <div className="text-xs font-bold text-brand">Policy C — Forecast & Supplier-Aware</div>
          <p className="mt-1.5 text-xs leading-relaxed text-muted">
            Combines 7-day demand forecasts with supplier delay and disruption updates to expand safety buffers when delivery risk rises.
          </p>
        </div>
      </div>
    </div>
  );
};
