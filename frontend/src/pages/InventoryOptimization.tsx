import React, { useEffect, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { CheckCircle2, ChevronDown, Clock, ShieldAlert } from 'lucide-react';
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { api } from '@/services/api';
import { EmptyState, ErrorState, LoadingSkeleton, SectionHeader } from '@/components/ui/StateBlocks';
import { StatusBadge, riskStatusToTone } from '@/components/ui/StatusBadge';

export const InventoryOptimization: React.FC = () => {
  const productsQuery = useQuery({
    queryKey: ['forecast-products'],
    queryFn: api.getForecastProducts,
  });

  const products = productsQuery.data ?? [];
  const [selectedSku, setSelectedSku] = useState<string>('');
  const [techOpen, setTechOpen] = useState(false);

  useEffect(() => {
    if (products.length > 0 && !selectedSku) {
      setSelectedSku(products[0].sku_id);
    }
  }, [products, selectedSku]);

  const optQuery = useQuery({
    queryKey: ['optimization-detail', selectedSku],
    queryFn: () => api.getOptimizationDetail(selectedSku),
    enabled: Boolean(selectedSku),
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
    return <EmptyState title="No Products Available" description="Recalculate optimization to load products." />;
  }

  const opt = optQuery.data;

  const thresholdData = opt
    ? [
        { name: 'Current Stock', value: opt.current_stock, color: '#5746D8' },
        { name: 'Extra Safety Buffer', value: opt.extra_safety_buffer, color: '#E5A13B' },
        { name: 'Restock Warning Level', value: opt.restock_warning_level, color: '#DC4C4C' },
        { name: 'Suggested Order Size', value: opt.suggested_order_size, color: '#16A085' },
      ]
    : [];

  return (
    <div className="space-y-5">
      {/* Product Selector */}
      <div className="rounded-xl border border-border bg-surface p-4 shadow-card">
        <label className="mb-1 block text-xs font-semibold text-muted">Select Product</label>
        <select
          value={selectedSku}
          onChange={(e) => setSelectedSku(e.target.value)}
          aria-label="Select product for restocking"
          className="w-full max-w-md rounded-lg border border-border bg-canvas px-3 py-2 text-sm font-medium text-ink focus:border-brand focus:bg-surface focus:outline-none"
        >
          {products.map((p) => (
            <option key={p.sku_id} value={p.sku_id}>
              {p.product_name} ({p.sku_id})
            </option>
          ))}
        </select>
      </div>

      {optQuery.isLoading ? (
        <LoadingSkeleton rows={2} />
      ) : optQuery.isError ? (
        <ErrorState
          message={(optQuery.error as Error).message}
          onRetry={() => optQuery.refetch()}
        />
      ) : opt ? (
        <>
          {/* Recommendation Banner */}
          <div
            className={`rounded-xl border p-4 ${
              opt.should_reorder
                ? 'border-[#F7DFB3] bg-[#FEF7EA] text-[#8A590F]'
                : 'border-[#B7E4D3] bg-[#EAF7F2] text-[#116649]'
            }`}
          >
            <div className="flex items-start gap-2.5">
              {opt.should_reorder ? (
                <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0" />
              ) : (
                <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0" />
              )}
              <div className="text-xs leading-relaxed">
                <div className="text-sm font-semibold">{opt.recommendation_headline}</div>
                <p className="mt-0.5">{opt.recommendation_detail}</p>
                <p className="mt-1 font-medium">{opt.supplier_notice}</p>
              </div>
            </div>
          </div>

          {/* Visual Stock-Level Indicator + Summary Panel */}
          <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
            <div className="rounded-xl border border-border bg-surface p-5 shadow-card xl:col-span-7">
              <SectionHeader
                title={`Stock Level vs. Restock Thresholds — ${opt.product_name}`}
                subtitle="Compare physical stock against safety buffer and warning threshold"
              />
              <div className="h-[290px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={thresholdData}
                    layout="vertical"
                    margin={{ top: 6, right: 24, left: 10, bottom: 4 }}
                  >
                    <CartesianGrid stroke="#EEF0F5" strokeDasharray="3 3" horizontal={false} />
                    <XAxis type="number" tick={{ fill: '#697586', fontSize: 11 }} />
                    <YAxis
                      type="category"
                      dataKey="name"
                      width={150}
                      tick={{ fill: '#18212F', fontSize: 12, fontWeight: 500 }}
                    />
                    <Tooltip />
                    <Bar dataKey="value" name="Units" radius={[0, 6, 6, 0]}>
                      {thresholdData.map((entry) => (
                        <Cell key={entry.name} fill={entry.color} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="rounded-xl border border-border bg-surface p-5 shadow-card xl:col-span-5">
              <div className="mb-3 flex items-center justify-between border-b border-border pb-3">
                <h3 className="text-sm font-semibold text-ink">Restocking Summary</h3>
                <StatusBadge
                  label={opt.supplier_status_label}
                  tone={riskStatusToTone(opt.supplier_risk_status)}
                />
              </div>

              <dl className="divide-y divide-[#EFF1F6] text-xs">
                <div className="flex justify-between py-2.5">
                  <dt className="text-muted">Current Stock</dt>
                  <dd className="font-semibold text-ink tabular-nums">{opt.current_stock.toLocaleString()} units</dd>
                </div>
                <div className="flex justify-between py-2.5">
                  <dt className="text-muted">Extra Safety Buffer</dt>
                  <dd className="font-semibold text-ink tabular-nums">
                    {Math.round(opt.extra_safety_buffer).toLocaleString()} units
                  </dd>
                </div>
                <div className="flex justify-between py-2.5">
                  <dt className="text-muted">Restock Warning Level</dt>
                  <dd className="font-semibold text-ink tabular-nums">
                    {Math.round(opt.restock_warning_level).toLocaleString()} units
                  </dd>
                </div>
                <div className="flex justify-between py-2.5">
                  <dt className="text-muted">Suggested Order Size</dt>
                  <dd className="font-bold text-brand tabular-nums">
                    {opt.recommended_order_quantity.toLocaleString()} units
                  </dd>
                </div>
                <div className="flex justify-between py-2.5">
                  <dt className="flex items-center gap-1 text-muted">
                    <Clock className="h-3.5 w-3.5" /> Expected Delivery Time
                  </dt>
                  <dd className="font-semibold text-ink tabular-nums">{opt.expected_delivery_days} days</dd>
                </div>
                <div className="flex justify-between py-2.5">
                  <dt className="text-muted">Average Daily Sales</dt>
                  <dd className="font-semibold text-ink tabular-nums">{opt.average_daily_sales.toFixed(1)} / day</dd>
                </div>
                <div className="flex justify-between py-2.5">
                  <dt className="text-muted">Expected Daily Sales</dt>
                  <dd className="font-semibold text-ink tabular-nums">{opt.expected_daily_sales.toFixed(1)} / day</dd>
                </div>
              </dl>
            </div>
          </div>

          {/* Collapsed Technical Details */}
          <div className="rounded-xl border border-border bg-surface shadow-card">
            <button
              type="button"
              onClick={() => setTechOpen((o) => !o)}
              className="flex w-full items-center justify-between px-5 py-3.5 text-left text-xs font-semibold text-ink hover:bg-canvas/60"
            >
              <span>Technical Details (Formulas & Mathematical Parameters)</span>
              <ChevronDown className={`h-4 w-4 text-muted transition-transform ${techOpen ? 'rotate-180' : ''}`} />
            </button>
            {techOpen && (
              <div className="border-t border-border p-5">
                <div className="mb-3 text-xs text-muted">
                  Policy: <strong className="text-ink">{opt.policy_name}</strong> &middot; Model:{' '}
                  <strong className="text-ink">{opt.forecast_model}</strong> &middot; Service Target:{' '}
                  <strong className="text-ink">{Math.round(opt.service_level_target * 100)}%</strong> &middot; Unit Cost:{' '}
                  <strong className="text-ink">${opt.unit_cost.toFixed(2)}</strong>
                </div>
                <pre className="overflow-x-auto rounded-lg bg-canvas p-3.5 text-[11.5px] leading-relaxed text-ink">
                  {opt.technical_explanation}
                </pre>
              </div>
            )}
          </div>
        </>
      ) : null}
    </div>
  );
};
