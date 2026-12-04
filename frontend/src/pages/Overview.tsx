import React from 'react';
import { useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  AlertTriangle,
  Layers,
  Package,
  Truck,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '@/services/api';
import { KpiCard } from '@/components/ui/KpiCard';
import {
  AlertBanner,
  EmptyState,
  ErrorState,
  LoadingSkeleton,
  SectionHeader,
} from '@/components/ui/StateBlocks';
import { StatusBadge, riskStatusToTone } from '@/components/ui/StatusBadge';

const RISK_COLORS: Record<string, string> = {
  CONFIRMED_DELAY: '#DC4C4C',
  POTENTIAL_DISRUPTION: '#E5A13B',
  NORMAL_STATUS: '#199B70',
  UNCLASSIFIED: '#7C8797',
};

const BAR_COLORS: Record<string, string> = {
  purple: '#5746D8',
  success: '#199B70',
  warning: '#E5A13B',
  info: '#4384D8',
};

export const Overview: React.FC = () => {
  const navigate = useNavigate();

  const overviewQuery = useQuery({
    queryKey: ['dashboard-overview'],
    queryFn: api.getDashboardOverview,
  });
  const healthQuery = useQuery({
    queryKey: ['dashboard-health'],
    queryFn: api.getInventoryHealth,
  });
  const activityQuery = useQuery({
    queryKey: ['dashboard-activity'],
    queryFn: api.getRecentActivity,
  });

  if (overviewQuery.isLoading || healthQuery.isLoading) {
    return <LoadingSkeleton rows={3} />;
  }

  if (overviewQuery.isError) {
    return (
      <ErrorState
        message={(overviewQuery.error as Error).message}
        onRetry={() => overviewQuery.refetch()}
      />
    );
  }

  const ov = overviewQuery.data;
  const health = healthQuery.data;
  const activity = activityQuery.data?.items ?? [];

  if (!ov) {
    return <EmptyState title="No Data Available" description="Recalculate optimization to load overview metrics." />;
  }

  const healthStackedData = health
    ? [
        {
          name: 'Catalogue',
          healthy: health.healthy_count,
          low: health.running_low_count,
          restock: health.restock_needed_count,
        },
      ]
    : [];

  return (
    <div className="space-y-5">
      <AlertBanner
        count={ov.active_alerts_count}
        text="Review low-stock products and pending supplier delivery updates."
        actionLabel="View Alerts"
        onAction={() => navigate('/suppliers')}
      />

      {/* Top KPI Row */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          index={0}
          label="Products Tracked"
          value={ov.products_tracked}
          subtitle="Active catalogue items"
          icon={Package}
          tone="purple"
        />
        <KpiCard
          index={1}
          label="Total Stock Available"
          value={ov.total_stock_available}
          subtitle="Units currently on hand"
          icon={Layers}
          tone="teal"
        />
        <KpiCard
          index={2}
          label="Products to Restock"
          value={ov.products_to_restock}
          subtitle="Below restock warning level"
          icon={AlertTriangle}
          tone={ov.products_to_restock > 0 ? 'critical' : 'success'}
        />
        <KpiCard
          index={3}
          label="Supplier Issues"
          value={ov.supplier_issues}
          subtitle="Delays or disruptions reported"
          icon={Truck}
          tone={ov.supplier_issues > 0 ? 'warning' : 'success'}
        />
      </div>

      {/* Main Dashboard Grid */}
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
        {/* Left 7 cols: Demand & Inventory Health */}
        <div className="space-y-5 xl:col-span-7">
          <div className="rounded-xl border border-border bg-surface p-5 shadow-card">
            <SectionHeader
              title="Historical vs. Expected Daily Sales"
              subtitle="Combined unit sales across tracked products with 7-day forecast"
            />
            <div className="h-[270px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={ov.demand_series} margin={{ top: 10, right: 16, left: 0, bottom: 4 }}>
                  <CartesianGrid stroke="#EEF0F5" strokeDasharray="3 3" vertical={false} />
                  <XAxis
                    dataKey="date"
                    tick={{ fill: '#697586', fontSize: 11 }}
                    tickFormatter={(v: string) => v.slice(5)}
                    minTickGap={22}
                  />
                  <YAxis tick={{ fill: '#697586', fontSize: 11 }} width={46} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#18212F',
                      border: 'none',
                      borderRadius: '8px',
                      color: '#FFFFFF',
                      fontSize: '12px',
                    }}
                  />
                  <Legend wrapperStyle={{ fontSize: '12px' }} />
                  <Line
                    type="monotone"
                    dataKey="actual_units"
                    name="Historical Sales"
                    stroke="#5746D8"
                    strokeWidth={2.2}
                    dot={false}
                    connectNulls={false}
                  />
                  <Line
                    type="monotone"
                    dataKey="forecast_units"
                    name="Expected Sales (7d)"
                    stroke="#16A085"
                    strokeWidth={2.4}
                    strokeDasharray="5 4"
                    dot={{ r: 3 }}
                    connectNulls
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="rounded-xl border border-border bg-surface p-5 shadow-card">
            <SectionHeader
              title="Inventory Health Distribution"
              subtitle="Current stock condition across tracked products"
            />
            <div className="h-[110px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={healthStackedData} layout="vertical" margin={{ top: 4, right: 16, left: 8, bottom: 4 }}>
                  <XAxis type="number" allowDecimals={false} tick={{ fill: '#697586', fontSize: 11 }} />
                  <YAxis type="category" dataKey="name" hide />
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: '12px' }} />
                  <Bar dataKey="healthy" name="Stock Healthy" stackId="a" fill="#199B70" radius={[6, 0, 0, 6]} />
                  <Bar dataKey="low" name="Running Low" stackId="a" fill="#E5A13B" />
                  <Bar dataKey="restock" name="Restocking Needed" stackId="a" fill="#DC4C4C" radius={[0, 6, 6, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>

        {/* Right 5 cols: Supply Chain Health & Supplier Classification */}
        <div className="space-y-5 xl:col-span-5">
          {health && (
            <div className="rounded-xl border border-border bg-surface p-5 shadow-card">
              <SectionHeader
                title="Supply Chain Health"
                subtitle="Live operational readiness indicators"
              />
              <div className="space-y-3.5">
                {health.health_bars.map((bar) => (
                  <div key={bar.label}>
                    <div className="mb-1.5 flex items-center justify-between text-[13px]">
                      <span className="font-medium text-ink">{bar.label}</span>
                      <span className="font-semibold text-ink tabular-nums">{Math.round(bar.percentage)}%</span>
                    </div>
                    <div className="h-2 w-full overflow-hidden rounded-full bg-[#EEF0F5]">
                      <div
                        className="h-full rounded-full transition-all duration-500"
                        style={{
                          width: `${Math.min(100, Math.max(0, bar.percentage))}%`,
                          backgroundColor: BAR_COLORS[bar.status] || '#5746D8',
                        }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="rounded-xl border border-border bg-surface p-5 shadow-card">
            <SectionHeader
              title="Supplier Risk Distribution"
              subtitle="Status breakdown for monitored products"
            />
            <div className="h-[220px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={ov.supplier_breakdown}
                    dataKey="count"
                    nameKey="label"
                    cx="50%"
                    cy="48%"
                    outerRadius={72}
                    paddingAngle={2}
                  >
                    {ov.supplier_breakdown.map((entry) => (
                      <Cell key={entry.status} fill={RISK_COLORS[entry.status] || '#7C8797'} />
                    ))}
                  </Pie>
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: '11.5px' }} />
                </PieChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      </div>

      {/* Bottom: Products Needing Attention & Recent Supplier Updates */}
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
        <div className="rounded-xl border border-border bg-surface p-5 shadow-card xl:col-span-7">
          <SectionHeader
            title="Products Needing Attention"
            right={
              <button
                type="button"
                onClick={() => navigate('/procurement')}
                className="text-xs font-semibold text-brand hover:underline"
              >
                View All Recommendations →
              </button>
            }
          />
          {ov.attention_items.length === 0 ? (
            <EmptyState
              title="All Products Healthy"
              description="No products currently require immediate restocking or supplier follow-up."
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-[13px]">
                <thead>
                  <tr className="border-b border-border text-[11px] font-semibold uppercase tracking-wider text-muted">
                    <th className="py-2.5 pr-3">Product</th>
                    <th className="py-2.5 px-3 text-right">Stock</th>
                    <th className="py-2.5 px-3 text-right">Suggested Order</th>
                    <th className="py-2.5 px-3">Supplier Status</th>
                    <th className="py-2.5 pl-3">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EFF1F6]">
                  {ov.attention_items.map((item) => (
                    <tr key={item.sku_id} className="hover:bg-canvas/70">
                      <td className="py-2.5 pr-3">
                        <div className="font-medium text-ink">{item.product_name}</div>
                        <div className="text-[11px] text-muted">SKU {item.sku_id}</div>
                      </td>
                      <td className="py-2.5 px-3 text-right font-medium tabular-nums">
                        {item.available_stock.toLocaleString()}
                      </td>
                      <td className="py-2.5 px-3 text-right font-semibold text-brand tabular-nums">
                        {item.suggested_order_qty.toLocaleString()} units
                      </td>
                      <td className="py-2.5 px-3">
                        <StatusBadge
                          label={item.supplier_label}
                          tone={riskStatusToTone(item.supplier_status)}
                        />
                      </td>
                      <td className="py-2.5 pl-3 text-xs font-medium text-ink">{item.action_needed}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <div className="rounded-xl border border-border bg-surface p-5 shadow-card xl:col-span-5">
          <SectionHeader
            title="Recent Supplier Updates"
            right={
              <button
                type="button"
                onClick={() => navigate('/suppliers')}
                className="text-xs font-semibold text-brand hover:underline"
              >
                Open Inbox →
              </button>
            }
          />
          {activity.length === 0 ? (
            <EmptyState title="No Recent Updates" description="No supplier messages logged yet." />
          ) : (
            <div className="divide-y divide-[#EFF1F6]">
              {activity.slice(0, 5).map((act, idx) => (
                <div key={`${act.sku_id}-${idx}`} className="py-2.5">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-ink">
                      {act.supplier_id} &middot; {act.product_name}
                    </span>
                    <StatusBadge
                      label={act.label}
                      tone={riskStatusToTone(act.classification)}
                    />
                  </div>
                  <p className="mt-1 truncate text-xs text-muted">{act.summary}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
