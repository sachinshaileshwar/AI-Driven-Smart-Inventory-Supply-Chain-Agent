import React, { useEffect, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { ChevronDown, Info, Search } from 'lucide-react';
import { api } from '@/services/api';
import { EmptyState, ErrorState, LoadingSkeleton, SectionHeader } from '@/components/ui/StateBlocks';
import { StatusBadge, priorityToTone, riskStatusToTone } from '@/components/ui/StatusBadge';

export const Procurement: React.FC = () => {
  const [action, setAction] = useState('ALL');
  const [priority, setPriority] = useState('ALL');
  const [search, setSearch] = useState('');
  const [selectedSku, setSelectedSku] = useState<string | null>(null);
  const [techOpen, setTechOpen] = useState(false);

  const recsQuery = useQuery({
    queryKey: ['procurement-recs', action, priority, search],
    queryFn: () => api.getProcurementRecommendations({ action, priority, q: search }),
  });

  const recs = recsQuery.data?.recommendations ?? [];

  useEffect(() => {
    if (recs.length > 0 && (!selectedSku || !recs.some((r) => r.sku_id === selectedSku))) {
      setSelectedSku(recs[0].sku_id);
    }
  }, [recs, selectedSku]);

  if (recsQuery.isLoading) return <LoadingSkeleton rows={2} />;
  if (recsQuery.isError) {
    return (
      <ErrorState
        message={(recsQuery.error as Error).message}
        onRetry={() => recsQuery.refetch()}
      />
    );
  }

  const data = recsQuery.data;
  const selectedRec = recs.find((r) => r.sku_id === selectedSku) ?? recs[0];

  return (
    <div className="space-y-5">
      {/* Advisory Banner */}
      {data && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#DFDAFA] bg-brand-soft px-4 py-3 text-xs text-[#372BA3]">
          <div className="flex items-center gap-2">
            <Info className="h-4 w-4 shrink-0 text-brand" />
            <span>{data.advisory_notice}</span>
          </div>
          <div className="flex items-center gap-4 font-semibold text-ink">
            <span>{data.orders_suggested} orders suggested</span>
            <span>{data.total_suggested_units.toLocaleString()} total units</span>
            <span className="text-brand">${data.estimated_total_cost.toLocaleString(undefined, { minimumFractionDigits: 2 })} est. cost</span>
          </div>
        </div>
      )}

      {/* Search & Filters */}
      <div className="flex flex-wrap items-center gap-3 rounded-xl border border-border bg-surface p-4 shadow-card">
        <div className="relative min-w-[220px] flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter by product, SKU, or supplier..."
            aria-label="Filter recommendations"
            className="w-full rounded-lg border border-border bg-canvas py-2 pl-9 pr-3 text-xs text-ink focus:border-brand focus:bg-surface focus:outline-none"
          />
        </div>

        <select
          value={action}
          onChange={(e) => setAction(e.target.value)}
          aria-label="Filter by action"
          className="rounded-lg border border-border bg-surface px-3 py-2 text-xs font-medium text-ink focus:border-brand focus:outline-none"
        >
          <option value="ALL">All Items</option>
          <option value="REORDER_ONLY">Restocking Needed</option>
          <option value="SUFFICIENT_ONLY">No Order Needed</option>
        </select>

        <select
          value={priority}
          onChange={(e) => setPriority(e.target.value)}
          aria-label="Filter by priority"
          className="rounded-lg border border-border bg-surface px-3 py-2 text-xs font-medium text-ink focus:border-brand focus:outline-none"
        >
          <option value="ALL">All Priorities</option>
          <option value="Urgent">Urgent</option>
          <option value="High">High</option>
          <option value="Moderate">Moderate</option>
          <option value="No Action">No Action</option>
        </select>
      </div>

      {recs.length === 0 ? (
        <EmptyState
          title="No Matching Recommendations"
          description="Adjust your search or priority filters to view restocking suggestions."
        />
      ) : (
        <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
          {/* Prioritized Action Table */}
          <div className="rounded-xl border border-border bg-surface p-5 shadow-card xl:col-span-8">
            <SectionHeader title="Prioritized Restocking List" subtitle="Click any row to inspect rationale" />
            <div className="overflow-x-auto">
              <table className="w-full text-left text-[13px]">
                <thead>
                  <tr className="border-b border-border text-[11px] font-semibold uppercase tracking-wider text-muted">
                    <th className="py-2.5 pr-3">Product</th>
                    <th className="py-2.5 px-2">SKU</th>
                    <th className="py-2.5 px-2">Supplier</th>
                    <th className="py-2.5 px-2 text-right">Current Stock</th>
                    <th className="py-2.5 px-2 text-right">Suggested Qty</th>
                    <th className="py-2.5 px-2">Priority</th>
                    <th className="py-2.5 pl-2">Reason</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EFF1F6]">
                  {recs.map((rec) => {
                    const isSelected = selectedRec?.sku_id === rec.sku_id;
                    return (
                      <tr
                        key={rec.sku_id}
                        onClick={() => setSelectedSku(rec.sku_id)}
                        className={`cursor-pointer transition-colors ${
                          isSelected ? 'bg-brand-soft/70' : 'hover:bg-canvas/70'
                        }`}
                      >
                        <td className="py-3 pr-3 font-medium text-ink">{rec.product_name}</td>
                        <td className="py-3 px-2 font-mono text-xs text-muted">{rec.sku_id}</td>
                        <td className="py-3 px-2 text-xs text-ink">{rec.supplier_id}</td>
                        <td className="py-3 px-2 text-right tabular-nums">{rec.current_stock.toLocaleString()}</td>
                        <td className="py-3 px-2 text-right font-semibold text-brand tabular-nums">
                          {rec.suggested_quantity.toLocaleString()} units
                        </td>
                        <td className="py-3 px-2">
                          <StatusBadge label={rec.priority_label} tone={priorityToTone(rec.priority)} />
                        </td>
                        <td className="py-3 pl-2 text-xs text-muted">{rec.reason}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>

          {/* Recommendation Detail Inspector */}
          <div className="rounded-xl border border-border bg-surface p-5 shadow-card xl:col-span-4">
            {selectedRec && (
              <div className="space-y-4">
                <div className="border-b border-border pb-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="text-sm font-semibold text-ink">{selectedRec.product_name}</h3>
                    <StatusBadge
                      label={selectedRec.priority_label}
                      tone={priorityToTone(selectedRec.priority)}
                    />
                  </div>
                  <p className="mt-1 text-xs text-muted">
                    SKU {selectedRec.sku_id} &middot; {selectedRec.supplier_id}
                  </p>
                </div>

                <dl className="divide-y divide-[#EFF1F6] text-xs">
                  <div className="flex justify-between py-2">
                    <dt className="text-muted">Current Stock</dt>
                    <dd className="font-semibold text-ink tabular-nums">
                      {selectedRec.current_stock.toLocaleString()} units
                    </dd>
                  </div>
                  <div className="flex justify-between py-2">
                    <dt className="text-muted">Incoming Orders</dt>
                    <dd className="font-semibold text-ink tabular-nums">
                      {selectedRec.pipeline_stock.toLocaleString()} units
                    </dd>
                  </div>
                  <div className="flex justify-between py-2">
                    <dt className="text-muted">Restock Warning Level</dt>
                    <dd className="font-semibold text-ink tabular-nums">
                      {selectedRec.restock_warning_level.toLocaleString()} units
                    </dd>
                  </div>
                  <div className="flex justify-between py-2">
                    <dt className="text-muted">Suggested Quantity</dt>
                    <dd className="font-bold text-brand tabular-nums">
                      {selectedRec.suggested_quantity.toLocaleString()} units
                    </dd>
                  </div>
                  <div className="flex justify-between py-2">
                    <dt className="text-muted">Estimated Order Cost</dt>
                    <dd className="font-semibold text-ink tabular-nums">
                      ${selectedRec.estimated_order_cost.toLocaleString(undefined, { minimumFractionDigits: 2 })}
                    </dd>
                  </div>
                  <div className="flex justify-between py-2">
                    <dt className="text-muted">Supplier Status</dt>
                    <dd>
                      <StatusBadge
                        label={selectedRec.supplier_status_label}
                        tone={riskStatusToTone(selectedRec.supplier_risk_status)}
                      />
                    </dd>
                  </div>
                </dl>

                <div className="rounded-lg border border-border bg-canvas p-3 text-xs text-ink">
                  <div className="font-semibold">Reason</div>
                  <p className="mt-0.5 text-muted">{selectedRec.reason}</p>
                </div>

                <div className="rounded-lg border border-border">
                  <button
                    type="button"
                    onClick={() => setTechOpen((o) => !o)}
                    className="flex w-full items-center justify-between px-3 py-2 text-left text-xs font-semibold text-ink hover:bg-canvas"
                  >
                    <span>Technical Details</span>
                    <ChevronDown className={`h-3.5 w-3.5 text-muted transition-transform ${techOpen ? 'rotate-180' : ''}`} />
                  </button>
                  {techOpen && (
                    <pre className="overflow-x-auto border-t border-border bg-canvas p-3 text-[11px] text-ink">
                      {selectedRec.technical_explanation}
                    </pre>
                  )}
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
