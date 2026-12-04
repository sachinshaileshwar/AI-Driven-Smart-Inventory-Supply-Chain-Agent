import React, { useEffect, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Search } from 'lucide-react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { api } from '@/services/api';
import {
  EmptyState,
  ErrorState,
  LoadingSkeleton,
  SectionHeader,
} from '@/components/ui/StateBlocks';
import { StatusBadge, riskStatusToTone, stockStatusToTone } from '@/components/ui/StatusBadge';

export const Inventory: React.FC = () => {
  const [search, setSearch] = useState('');
  const [stockFilter, setStockFilter] = useState('ALL');
  const [supplierFilter, setSupplierFilter] = useState('ALL');
  const [selectedSku, setSelectedSku] = useState<string | null>(null);

  const inventoryQuery = useQuery({
    queryKey: ['inventory', search, stockFilter, supplierFilter],
    queryFn: () =>
      api.getInventory({
        q: search,
        stock_status: stockFilter,
        supplier_status: supplierFilter,
      }),
  });

  const summaryQuery = useQuery({
    queryKey: ['inventory-summary'],
    queryFn: api.getInventorySummary,
  });

  const items = inventoryQuery.data?.items ?? [];

  useEffect(() => {
    if (items.length > 0 && (!selectedSku || !items.some((i) => i.sku_id === selectedSku))) {
      setSelectedSku(items[0].sku_id);
    }
  }, [items, selectedSku]);

  const detailQuery = useQuery({
    queryKey: ['inventory-detail', selectedSku],
    queryFn: () => api.getInventoryDetail(selectedSku as string),
    enabled: Boolean(selectedSku),
  });

  if (inventoryQuery.isLoading) return <LoadingSkeleton rows={2} />;
  if (inventoryQuery.isError) {
    return (
      <ErrorState
        message={(inventoryQuery.error as Error).message}
        onRetry={() => inventoryQuery.refetch()}
      />
    );
  }

  const summary = summaryQuery.data;

  return (
    <div className="space-y-5">
      {/* Compact Search & Filter Bar + Summary Pills */}
      <div className="rounded-xl border border-border bg-surface p-4 shadow-card">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="relative min-w-[240px] flex-1">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search by product name, SKU, or supplier..."
              aria-label="Search inventory"
              className="w-full rounded-lg border border-border bg-canvas py-2 pl-9 pr-3 text-sm text-ink focus:border-brand focus:bg-surface focus:outline-none"
            />
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <select
              value={stockFilter}
              onChange={(e) => setStockFilter(e.target.value)}
              aria-label="Filter by stock condition"
              className="rounded-lg border border-border bg-surface px-3 py-2 text-xs font-medium text-ink focus:border-brand focus:outline-none"
            >
              <option value="ALL">All Stock Conditions</option>
              <option value="REORDER_TRIGGERED">Restocking Needed</option>
              <option value="LOW_BUFFER">Stock Running Low</option>
              <option value="SUFFICIENT">Stock Healthy</option>
              <option value="OUT_OF_STOCK">Out of Stock</option>
            </select>

            <select
              value={supplierFilter}
              onChange={(e) => setSupplierFilter(e.target.value)}
              aria-label="Filter by supplier status"
              className="rounded-lg border border-border bg-surface px-3 py-2 text-xs font-medium text-ink focus:border-brand focus:outline-none"
            >
              <option value="ALL">All Supplier Updates</option>
              <option value="CONFIRMED_DELAY">Confirmed Delay</option>
              <option value="POTENTIAL_DISRUPTION">Possible Disruption</option>
              <option value="NORMAL_STATUS">Normal Update</option>
              <option value="UNCLASSIFIED">Needs Review</option>
            </select>

            {summary && (
              <div className="hidden items-center gap-3 rounded-lg bg-canvas px-3 py-1.5 text-xs text-muted xl:flex">
                <span>
                  <strong className="text-ink">{summary.total_products}</strong> products
                </span>
                <span>&middot;</span>
                <span>
                  <strong className="text-ink">{summary.total_available_stock.toLocaleString()}</strong> total units
                </span>
                <span>&middot;</span>
                <span>
                  <strong className="text-status-critical">{summary.restock_needed_count}</strong> need restocking
                </span>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Main Split: Catalogue Table + Product Detail Panel */}
      {items.length === 0 ? (
        <EmptyState
          title="No Matching Products"
          description="Try clearing your search or adjusting the stock and supplier filters."
        />
      ) : (
        <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
          {/* ERP Product Catalogue Table (Reference 4 density) */}
          <div className="rounded-xl border border-border bg-surface p-5 shadow-card xl:col-span-7">
            <SectionHeader title="Product Catalogue" subtitle="Click any row to inspect product details" />
            <div className="overflow-x-auto">
              <table className="w-full text-left text-[13px]">
                <thead>
                  <tr className="border-b border-border text-[11px] font-semibold uppercase tracking-wider text-muted">
                    <th className="py-2.5 pr-3">Product</th>
                    <th className="py-2.5 px-2">SKU</th>
                    <th className="py-2.5 px-2 text-right">Available Stock</th>
                    <th className="py-2.5 px-2 text-right">Avg Daily Sales</th>
                    <th className="py-2.5 px-2">Supplier</th>
                    <th className="py-2.5 px-2 text-right">Expected Delivery</th>
                    <th className="py-2.5 pl-2">Stock Condition</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EFF1F6]">
                  {items.map((item) => {
                    const isSelected = item.sku_id === selectedSku;
                    return (
                      <tr
                        key={item.sku_id}
                        onClick={() => setSelectedSku(item.sku_id)}
                        className={`cursor-pointer transition-colors ${
                          isSelected ? 'bg-brand-soft/70' : 'hover:bg-canvas/80'
                        }`}
                      >
                        <td className="py-3 pr-3 font-medium text-ink">{item.product_name}</td>
                        <td className="py-3 px-2 font-mono text-xs text-muted">{item.sku_id}</td>
                        <td className="py-3 px-2 text-right font-semibold tabular-nums">
                          {item.available_stock.toLocaleString()}
                        </td>
                        <td className="py-3 px-2 text-right text-muted tabular-nums">
                          {item.average_daily_sales.toFixed(1)}/d
                        </td>
                        <td className="py-3 px-2 text-xs text-ink">{item.supplier_id}</td>
                        <td className="py-3 px-2 text-right text-xs text-ink tabular-nums">
                          {item.expected_delivery_days} days
                        </td>
                        <td className="py-3 pl-2">
                          <StatusBadge
                            label={item.stock_condition_label}
                            tone={stockStatusToTone(item.stock_status)}
                            withIcon
                          />
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>

          {/* Product Detail Side Panel */}
          <div className="rounded-xl border border-border bg-surface p-5 shadow-card xl:col-span-5">
            {detailQuery.isLoading ? (
              <LoadingSkeleton rows={1} />
            ) : detailQuery.data ? (
              <div className="space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-2 border-b border-border pb-3">
                  <div>
                    <h3 className="text-base font-semibold text-ink">{detailQuery.data.item.product_name}</h3>
                    <p className="text-xs text-muted">
                      SKU {detailQuery.data.item.sku_id} &middot; Supplier {detailQuery.data.item.supplier_id}
                    </p>
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    <StatusBadge
                      label={detailQuery.data.item.stock_condition_label}
                      tone={stockStatusToTone(detailQuery.data.item.stock_status)}
                    />
                    <StatusBadge
                      label={detailQuery.data.item.supplier_status_label}
                      tone={riskStatusToTone(detailQuery.data.item.supplier_risk_status)}
                    />
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-3 text-xs">
                  <div className="rounded-lg border border-border bg-canvas p-3">
                    <div className="text-muted">Available Stock</div>
                    <div className="mt-0.5 text-lg font-bold text-ink tabular-nums">
                      {detailQuery.data.item.available_stock.toLocaleString()} units
                    </div>
                  </div>
                  <div className="rounded-lg border border-border bg-canvas p-3">
                    <div className="text-muted">Expected Daily Demand</div>
                    <div className="mt-0.5 text-lg font-bold text-ink tabular-nums">
                      {detailQuery.data.item.expected_daily_demand.toFixed(1)} / day
                    </div>
                  </div>
                  <div className="rounded-lg border border-border bg-canvas p-3">
                    <div className="text-muted">Restock Warning Level</div>
                    <div className="mt-0.5 text-lg font-bold text-ink tabular-nums">
                      {Math.round(detailQuery.data.item.reorder_point).toLocaleString()} units
                    </div>
                  </div>
                  <div className="rounded-lg border border-[#DFDAFA] bg-brand-soft p-3">
                    <div className="text-brand font-medium">Restocking Suggestion</div>
                    <div className="mt-0.5 text-lg font-bold text-brand tabular-nums">
                      {detailQuery.data.item.suggested_order_qty.toLocaleString()} units
                    </div>
                  </div>
                </div>

                <div>
                  <div className="mb-2 text-xs font-semibold text-ink">Last 30 Days Sales Trend</div>
                  <div className="h-[190px] w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={detailQuery.data.sales_trend} margin={{ top: 4, right: 8, left: 0, bottom: 0 }}>
                        <CartesianGrid stroke="#EEF0F5" strokeDasharray="3 3" vertical={false} />
                        <XAxis
                          dataKey="date"
                          tick={{ fill: '#697586', fontSize: 10 }}
                          tickFormatter={(v: string) => v.slice(5)}
                          minTickGap={18}
                        />
                        <YAxis tick={{ fill: '#697586', fontSize: 10 }} width={38} />
                        <Tooltip />
                        <Bar dataKey="units_sold" name="Units Sold" fill="#5746D8" radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              </div>
            ) : (
              <EmptyState title="Select a Product" description="Click any product in the catalogue to inspect it." />
            )}
          </div>
        </div>
      )}
    </div>
  );
};
