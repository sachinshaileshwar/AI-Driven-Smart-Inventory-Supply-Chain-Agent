import React, { useEffect, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Calendar, CheckCircle2, ChevronDown, Layers, TrendingUp } from 'lucide-react';
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '@/services/api';
import type { ForecastModelName } from '@/types/api';
import { KpiCard } from '@/components/ui/KpiCard';
import { EmptyState, ErrorState, LoadingSkeleton, SectionHeader } from '@/components/ui/StateBlocks';
import type { BadgeTone } from '@/components/ui/StatusBadge';

export const DemandForecasting: React.FC = () => {
  const productsQuery = useQuery({
    queryKey: ['forecast-products'],
    queryFn: api.getForecastProducts,
  });

  const products = productsQuery.data ?? [];
  const [selectedSku, setSelectedSku] = useState<string>('');
  const [modelName, setModelName] = useState<ForecastModelName>('Ridge');
  const [historyDays, setHistoryDays] = useState<number>(60);
  const [techOpen, setTechOpen] = useState(false);

  useEffect(() => {
    if (products.length > 0 && !selectedSku) {
      setSelectedSku(products[0].sku_id);
    }
  }, [products, selectedSku]);

  const forecastQuery = useQuery({
    queryKey: ['forecast-detail', selectedSku, modelName, historyDays],
    queryFn: () => api.getForecast(selectedSku, modelName, historyDays),
    enabled: Boolean(selectedSku),
  });

  const evalQuery = useQuery({
    queryKey: ['forecast-eval', selectedSku],
    queryFn: () => api.getForecastEvaluation(selectedSku),
    enabled: Boolean(selectedSku) && techOpen,
  });

  if (productsQuery.isLoading) return <LoadingSkeleton rows={2} />;
  if (productsQuery.isError) {
    return (
      <ErrorState
        message={(productsQuery.error as Error).message}
        onRetry={() => productsQuery.refetch()}
      />
    );
  }

  if (products.length === 0) {
    return <EmptyState title="No Products Available" description="Run data synchronization to select products." />;
  }

  const fc = forecastQuery.data;

  // Build combined chart series bridging last historical date to forecast start
  const chartData = fc
    ? [
        ...fc.history.map((h, idx) => ({
          date: h.date,
          actual: h.units_sold,
          predicted: idx === fc.history.length - 1 ? h.units_sold : null,
          range: idx === fc.history.length - 1 ? [h.units_sold, h.units_sold] : null,
        })),
        ...fc.forecast.map((f) => ({
          date: f.date,
          actual: null,
          predicted: f.predicted_units,
          range: [f.lower_bound, f.upper_bound],
        })),
      ]
    : [];

  const forecastStartDate = fc?.history.length ? fc.history[fc.history.length - 1].date : undefined;

  return (
    <div className="space-y-5">
      {/* Controls Bar */}
      <div className="grid grid-cols-1 gap-3 rounded-xl border border-border bg-surface p-4 shadow-card md:grid-cols-3">
        <div>
          <label className="mb-1 block text-xs font-semibold text-muted">Select Product</label>
          <select
            value={selectedSku}
            onChange={(e) => setSelectedSku(e.target.value)}
            aria-label="Select product for forecast"
            className="w-full rounded-lg border border-border bg-canvas px-3 py-2 text-sm font-medium text-ink focus:border-brand focus:bg-surface focus:outline-none"
          >
            {products.map((p) => (
              <option key={p.sku_id} value={p.sku_id}>
                {p.product_name} ({p.sku_id})
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="mb-1 block text-xs font-semibold text-muted">Forecasting Approach</label>
          <select
            value={modelName}
            onChange={(e) => setModelName(e.target.value as ForecastModelName)}
            aria-label="Select forecast model"
            className="w-full rounded-lg border border-border bg-canvas px-3 py-2 text-sm font-medium text-ink focus:border-brand focus:bg-surface focus:outline-none"
          >
            <option value="Ridge">Smart Pattern Forecast</option>
            <option value="MA7">7-Day Rolling Average</option>
            <option value="Naive">Last-Day Carryover</option>
          </select>
        </div>

        <div>
          <label className="mb-1 block text-xs font-semibold text-muted">
            Historical Period ({historyDays} days)
          </label>
          <select
            value={historyDays}
            onChange={(e) => setHistoryDays(Number(e.target.value))}
            aria-label="Select historical period"
            className="w-full rounded-lg border border-border bg-canvas px-3 py-2 text-sm font-medium text-ink focus:border-brand focus:bg-surface focus:outline-none"
          >
            <option value={30}>Last 30 Days</option>
            <option value={60}>Last 60 Days</option>
            <option value={90}>Last 90 Days</option>
            <option value={180}>Last 180 Days</option>
          </select>
        </div>
      </div>

      {forecastQuery.isLoading ? (
        <LoadingSkeleton rows={2} />
      ) : forecastQuery.isError ? (
        <ErrorState
          message={(forecastQuery.error as Error).message}
          onRetry={() => forecastQuery.refetch()}
        />
      ) : fc ? (
        <>
          {/* Summary Strip */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <KpiCard
              index={0}
              label="Forecast Period"
              value="Next 7 Days"
              subtitle={fc.metrics.model_display_name}
              icon={Calendar}
              tone="purple"
            />
            <KpiCard
              index={1}
              label="Expected Sales (Next 7 Days)"
              value={Math.round(fc.metrics.total_7day_forecast)}
              suffix=" units"
              subtitle="Projected weekly total"
              icon={TrendingUp}
              tone="teal"
            />
            <KpiCard
              index={2}
              label="Average Expected Daily Sales"
              value={fc.metrics.daily_mean_forecast}
              decimals={1}
              suffix=" / day"
              subtitle={`Recent 30d avg: ${fc.metrics.recent_30day_mean.toFixed(1)}/day`}
              icon={Layers}
              tone="neutral"
            />
            <KpiCard
              index={3}
              label="Forecast Reliability"
              value={fc.metrics.reliability_label}
              subtitle={`Typical daily swing: ±${fc.metrics.overall_mae.toFixed(1)} units`}
              icon={CheckCircle2}
              tone={(fc.metrics.reliability_tone as BadgeTone) || 'success'}
            />
          </div>

          {/* Large Historical vs Forecast Line Chart */}
          <div className="rounded-xl border border-border bg-surface p-5 shadow-card">
            <SectionHeader
              title={`Historical vs. Expected Sales — ${fc.product_name}`}
              subtitle={fc.metrics.plain_explanation}
            />
            <div className="h-[380px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={chartData} margin={{ top: 14, right: 20, left: 4, bottom: 6 }}>
                  <CartesianGrid stroke="#EEF0F5" strokeDasharray="3 3" vertical={false} />
                  <XAxis
                    dataKey="date"
                    tick={{ fill: '#697586', fontSize: 11 }}
                    tickFormatter={(v: string) => v.slice(5)}
                    minTickGap={24}
                  />
                  <YAxis tick={{ fill: '#697586', fontSize: 11 }} width={48} />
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
                  {forecastStartDate && (
                    <ReferenceLine
                      x={forecastStartDate}
                      stroke="#7C8797"
                      strokeDasharray="4 4"
                      label={{ value: 'Forecast Start', position: 'top', fill: '#697586', fontSize: 11 }}
                    />
                  )}
                  <Area
                    type="monotone"
                    dataKey="range"
                    name="Expected Range"
                    fill="#16A085"
                    fillOpacity={0.14}
                    stroke="none"
                  />
                  <Line
                    type="monotone"
                    dataKey="actual"
                    name="Actual Sales"
                    stroke="#5746D8"
                    strokeWidth={2.2}
                    dot={false}
                    connectNulls={false}
                  />
                  <Line
                    type="monotone"
                    dataKey="predicted"
                    name="Expected Sales (7d)"
                    stroke="#16A085"
                    strokeWidth={2.6}
                    strokeDasharray="5 4"
                    dot={{ r: 3.5 }}
                    connectNulls
                  />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* 7-Day Daily Table */}
          <div className="rounded-xl border border-border bg-surface p-5 shadow-card">
            <SectionHeader title="Expected Sales by Day" />
            <div className="overflow-x-auto">
              <table className="w-full text-left text-[13px]">
                <thead>
                  <tr className="border-b border-border text-[11px] font-semibold uppercase tracking-wider text-muted">
                    <th className="py-2 pr-3">Day</th>
                    <th className="py-2 px-3">Date</th>
                    <th className="py-2 px-3 text-right">Expected Sales</th>
                    <th className="py-2 px-3 text-right">Low Estimate</th>
                    <th className="py-2 pl-3 text-right">High Estimate</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EFF1F6]">
                  {fc.forecast.map((pt) => (
                    <tr key={pt.step} className="hover:bg-canvas/60">
                      <td className="py-2.5 pr-3 font-medium text-ink">{pt.step}</td>
                      <td className="py-2.5 px-3 text-muted">{pt.date}</td>
                      <td className="py-2.5 px-3 text-right font-semibold text-brand tabular-nums">
                        {pt.predicted_units.toFixed(1)} units
                      </td>
                      <td className="py-2.5 px-3 text-right text-muted tabular-nums">
                        {pt.lower_bound.toFixed(1)}
                      </td>
                      <td className="py-2.5 pl-3 text-right text-muted tabular-nums">
                        {pt.upper_bound.toFixed(1)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Collapsed Technical Details */}
          <div className="rounded-xl border border-border bg-surface shadow-card">
            <button
              type="button"
              onClick={() => setTechOpen((o) => !o)}
              className="flex w-full items-center justify-between px-5 py-3.5 text-left text-xs font-semibold text-ink hover:bg-canvas/60"
            >
              <span>Technical Details (Validation Error & Model Comparison)</span>
              <ChevronDown className={`h-4 w-4 text-muted transition-transform ${techOpen ? 'rotate-180' : ''}`} />
            </button>
            {techOpen && (
              <div className="border-t border-border px-5 py-4 text-xs text-muted">
                <p className="mb-3">
                  Model: <strong className="text-ink">{fc.metrics.model_name}</strong> &middot; Validation MAE:{' '}
                  <strong className="text-ink">{fc.metrics.overall_mae}</strong> &middot; Validation RMSE:{' '}
                  <strong className="text-ink">{fc.metrics.overall_rmse}</strong> &middot; Residual Std (&sigma;e):{' '}
                  <strong className="text-ink">{fc.metrics.validation_sigma_e}</strong>
                </p>
                {evalQuery.data && (
                  <table className="w-full text-left">
                    <thead>
                      <tr className="border-b border-border text-[11px] uppercase">
                        <th className="py-1.5">Model</th>
                        <th className="py-1.5 text-right">MAE</th>
                        <th className="py-1.5 text-right">RMSE</th>
                        <th className="py-1.5 text-right">Residual Std</th>
                        <th className="py-1.5 text-right">7-Day Total</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#EFF1F6]">
                      {evalQuery.data.comparisons.map((row) => (
                        <tr key={row.model}>
                          <td className="py-1.5 font-semibold text-ink">{row.model}</td>
                          <td className="py-1.5 text-right tabular-nums">{row.mae.toFixed(2)}</td>
                          <td className="py-1.5 text-right tabular-nums">{row.rmse.toFixed(2)}</td>
                          <td className="py-1.5 text-right tabular-nums">{row.sigma_e.toFixed(2)}</td>
                          <td className="py-1.5 text-right tabular-nums">{row.total_7day_forecast.toFixed(1)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </div>
            )}
          </div>
        </>
      ) : null}
    </div>
  );
};
