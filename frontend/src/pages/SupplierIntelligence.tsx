import React, { useEffect, useState } from 'react';
import { useMutation, useQuery } from '@tanstack/react-query';
import { ChevronDown, Mail, Search } from 'lucide-react';
import { Cell, Legend, Pie, PieChart, ResponsiveContainer, Tooltip } from 'recharts';
import { api } from '@/services/api';
import { EmptyState, ErrorState, LoadingSkeleton, SectionHeader } from '@/components/ui/StateBlocks';
import { StatusBadge, riskStatusToTone } from '@/components/ui/StatusBadge';
import type { SupplierMessageItem } from '@/types/api';

const BORDER_MAP: Record<string, string> = {
  CONFIRMED_DELAY: 'border-l-[#DC4C4C]',
  POTENTIAL_DISRUPTION: 'border-l-[#E5A13B]',
  NORMAL_STATUS: 'border-l-[#199B70]',
  UNCLASSIFIED: 'border-l-[#7C8797]',
};

const ALERT_BG_MAP: Record<string, string> = {
  CONFIRMED_DELAY: 'border-[#F5C7C7] bg-[#FDF2F2] border-l-[#DC4C4C]',
  POTENTIAL_DISRUPTION: 'border-[#F7DFB3] bg-[#FEF7EA] border-l-[#E5A13B]',
  UNCLASSIFIED: 'border-[#D9DFE7] bg-[#F2F4F7] border-l-[#7C8797]',
};

const ATTENTION_PANEL_MAP: Record<string, string> = {
  CONFIRMED_DELAY: 'border-[#F5C7C7] bg-[#FDF2F2] text-[#992626]',
  POTENTIAL_DISRUPTION: 'border-[#F7DFB3] bg-[#FEF7EA] text-[#8A590F]',
  NORMAL_STATUS: 'border-[#B7E4D3] bg-[#EAF7F2] text-[#116649]',
  UNCLASSIFIED: 'border-[#D9DFE7] bg-[#F2F4F7] text-[#4E5866]',
};

const MARK_MAP: Record<string, string> = {
  CONFIRMED_DELAY: 'bg-[#FADAD9] text-[#8A221F]',
  POTENTIAL_DISRUPTION: 'bg-[#FCE8C3] text-[#7C520C]',
  NORMAL_STATUS: 'bg-[#CEEBE2] text-[#144D3D]',
  UNCLASSIFIED: 'bg-[#E3E5E7] text-[#3D4247]',
};

const HighlightedMessage: React.FC<{
  text: string;
  evidence: string;
  status: string;
}> = ({ text, evidence, status }) => {
  if (!evidence || !text.includes(evidence)) {
    return <span>{text}</span>;
  }
  const idx = text.indexOf(evidence);
  const before = text.slice(0, idx);
  const matched = text.slice(idx, idx + evidence.length);
  const after = text.slice(idx + evidence.length);
  return (
    <span>
      {before}
      <mark className={`rounded px-1 py-0.5 font-medium ${MARK_MAP[status] || MARK_MAP.UNCLASSIFIED}`}>
        {matched}
      </mark>
      {after}
    </span>
  );
};

export const SupplierIntelligence: React.FC = () => {
  const [classification, setClassification] = useState<string>('ALL');
  const [search, setSearch] = useState<string>('');
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [testerOpen, setTesterOpen] = useState(false);
  const [customMsg, setCustomMsg] = useState('Shipment delayed by 3 days due to customs clearance.');

  const messagesQuery = useQuery({
    queryKey: ['supplier-messages', classification, search],
    queryFn: () => api.getSupplierMessages({ classification, q: search }),
  });

  const alertsQuery = useQuery({
    queryKey: ['supplier-alerts'],
    queryFn: api.getSupplierAlerts,
  });

  const analyzeMutation = useMutation({
    mutationFn: (msg: string) => api.analyzeSupplierMessage(msg),
  });

  const messages = messagesQuery.data?.messages ?? [];
  const summary = messagesQuery.data?.summary;
  const priorityAlerts = alertsQuery.data?.alerts ?? [];

  useEffect(() => {
    if (messages.length > 0 && (!selectedId || !messages.some((m) => m.message_id === selectedId))) {
      setSelectedId(messages[0].message_id);
    }
  }, [messages, selectedId]);

  if (messagesQuery.isLoading) return <LoadingSkeleton rows={2} />;
  if (messagesQuery.isError) {
    return (
      <ErrorState
        message={(messagesQuery.error as Error).message}
        onRetry={() => messagesQuery.refetch()}
      />
    );
  }

  const selectedMessage: SupplierMessageItem | undefined =
    messages.find((m) => m.message_id === selectedId) ?? messages[0];

  const pieData = summary
    ? [
        { name: 'Confirmed Delay', value: summary.confirmed_delays, color: '#DC4C4C' },
        { name: 'Possible Disruption', value: summary.possible_disruptions, color: '#E5A13B' },
        { name: 'Normal Update', value: summary.normal_updates, color: '#199B70' },
        { name: 'Needs Review', value: summary.needs_review, color: '#7C8797' },
      ].filter((d) => d.value > 0)
    : [];

  return (
    <div className="space-y-5">
      {/* Top: Compact Status Strip + Pie Chart */}
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
        <div className="space-y-4 xl:col-span-8">
          {summary && (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
              <div className="rounded-xl border border-border border-t-[3px] border-t-brand bg-surface p-3 shadow-card">
                <div className="text-[11px] font-semibold text-muted">Total Messages</div>
                <div className="mt-1 text-xl font-bold text-ink tabular-nums">{summary.total_messages}</div>
              </div>
              <div className="rounded-xl border border-border border-t-[3px] border-t-status-critical bg-surface p-3 shadow-card">
                <div className="text-[11px] font-semibold text-[#B43232]">Confirmed Delays</div>
                <div className="mt-1 text-xl font-bold text-status-critical tabular-nums">
                  {summary.confirmed_delays}
                </div>
              </div>
              <div className="rounded-xl border border-border border-t-[3px] border-t-status-warning bg-surface p-3 shadow-card">
                <div className="text-[11px] font-semibold text-[#A66E17]">Possible Disruptions</div>
                <div className="mt-1 text-xl font-bold text-status-warning tabular-nums">
                  {summary.possible_disruptions}
                </div>
              </div>
              <div className="rounded-xl border border-border border-t-[3px] border-t-status-success bg-surface p-3 shadow-card">
                <div className="text-[11px] font-semibold text-[#147B59]">Normal Updates</div>
                <div className="mt-1 text-xl font-bold text-status-success tabular-nums">
                  {summary.normal_updates}
                </div>
              </div>
              <div className="rounded-xl border border-border border-t-[3px] border-t-status-neutral bg-surface p-3 shadow-card">
                <div className="text-[11px] font-semibold text-muted">Needs Review</div>
                <div className="mt-1 text-xl font-bold text-status-neutral tabular-nums">
                  {summary.needs_review}
                </div>
              </div>
            </div>
          )}

          {/* Priority Alerts */}
          <div className="rounded-xl border border-border bg-surface p-4 shadow-card">
            <SectionHeader
              title="Priority Alerts"
              subtitle="Confirmed delays, possible disruptions, and messages needing review"
            />
            {priorityAlerts.length === 0 ? (
              <div className="rounded-lg border border-[#B7E4D3] bg-[#EAF7F2] px-4 py-3 text-xs font-medium text-[#116649]">
                All suppliers are operating normally. No priority alerts require attention.
              </div>
            ) : (
              <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                {priorityAlerts.slice(0, 4).map((al) => (
                  <div
                    key={al.message_id}
                    className={`flex flex-col justify-between rounded-xl border border-l-4 p-3.5 ${
                      ALERT_BG_MAP[al.risk_status] || ALERT_BG_MAP.UNCLASSIFIED
                    }`}
                  >
                    <div>
                      <div className="flex flex-wrap items-center justify-between gap-1.5">
                        <span className="text-xs font-bold text-ink">{al.supplier_id}</span>
                        <div className="flex items-center gap-1.5">
                          {al.reported_delay_days && (
                            <StatusBadge label={`+${al.reported_delay_days}d`} tone="critical" />
                          )}
                          <StatusBadge
                            label={al.classification_label}
                            tone={riskStatusToTone(al.risk_status)}
                            withIcon
                          />
                        </div>
                      </div>
                      <div className="mt-1 text-xs font-semibold text-ink">
                        {al.product_name} ({al.sku_id})
                      </div>
                      <p className="mt-1 text-xs text-muted">{al.summary}</p>
                    </div>
                    <button
                      type="button"
                      onClick={() => {
                        setClassification('ALL');
                        setSearch('');
                        setSelectedId(al.message_id);
                      }}
                      className="mt-2.5 self-start rounded-md border border-border bg-surface px-2.5 py-1 text-[11px] font-semibold text-ink hover:border-brand hover:text-brand"
                    >
                      Open Message →
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Supplier Message Pie Chart */}
        <div className="rounded-xl border border-border bg-surface p-4 shadow-card xl:col-span-4">
          <SectionHeader title="Classification Breakdown" />
          <div className="h-[245px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={pieData} dataKey="value" nameKey="name" cx="50%" cy="46%" outerRadius={74}>
                  {pieData.map((entry) => (
                    <Cell key={entry.name} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: '11px' }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Main Two-Panel Area: Inbox (Left) + Message Inspector (Right) */}
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
        {/* Left: Supplier Inbox */}
        <div className="rounded-xl border border-border bg-surface p-4 shadow-card xl:col-span-5">
          <div className="mb-3 space-y-2.5">
            <div className="relative">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search supplier, product, SKU, or text..."
                aria-label="Search supplier messages"
                className="w-full rounded-lg border border-border bg-canvas py-2 pl-9 pr-3 text-xs text-ink focus:border-brand focus:bg-surface focus:outline-none"
              />
            </div>

            <div className="flex flex-wrap gap-1.5">
              {[
                { key: 'ALL', label: `All (${summary?.total_messages ?? 0})` },
                { key: 'CONFIRMED_DELAY', label: `Delays (${summary?.confirmed_delays ?? 0})` },
                { key: 'POTENTIAL_DISRUPTION', label: `Disruptions (${summary?.possible_disruptions ?? 0})` },
                { key: 'NORMAL_STATUS', label: `Normal (${summary?.normal_updates ?? 0})` },
                { key: 'UNCLASSIFIED', label: `Review (${summary?.needs_review ?? 0})` },
              ].map((pill) => (
                <button
                  key={pill.key}
                  type="button"
                  onClick={() => setClassification(pill.key)}
                  className={`rounded-full px-2.5 py-1 text-[11px] font-semibold transition-colors ${
                    classification === pill.key
                      ? 'bg-brand text-white'
                      : 'border border-border bg-canvas text-muted hover:text-ink'
                  }`}
                >
                  {pill.label}
                </button>
              ))}
            </div>
          </div>

          {messages.length === 0 ? (
            <EmptyState title="No Matching Messages" description="Clear filters or search text to view messages." />
          ) : (
            <div className="max-h-[540px] space-y-2 overflow-y-auto pr-1">
              {messages.map((msg) => {
                const isSelected = selectedMessage?.message_id === msg.message_id;
                return (
                  <button
                    key={msg.message_id}
                    type="button"
                    onClick={() => setSelectedId(msg.message_id)}
                    className={`w-full rounded-xl border border-l-4 p-3 text-left transition-all ${
                      BORDER_MAP[msg.risk_status] || BORDER_MAP.UNCLASSIFIED
                    } ${
                      isSelected
                        ? 'border-brand bg-brand-soft/60 shadow-sm'
                        : 'border-border bg-surface hover:bg-canvas/70'
                    }`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-1.5">
                      <span className="text-xs font-semibold text-ink">{msg.supplier_id}</span>
                      <div className="flex items-center gap-1.5">
                        {msg.is_synthetic && <StatusBadge label="Simulated Scenario" tone="purple" />}
                        <StatusBadge
                          label={msg.classification_label}
                          tone={riskStatusToTone(msg.risk_status)}
                        />
                      </div>
                    </div>
                    <div className="mt-1 text-xs font-medium text-ink">
                      {msg.product_name} <span className="text-muted">({msg.sku_id})</span>
                    </div>
                    <p className="mt-1 truncate text-xs text-muted">{msg.summary}</p>
                    <div className="mt-1.5 flex items-center justify-between text-[11px] text-muted">
                      <span>
                        {msg.reported_delay_days ? (
                          <strong className="text-status-critical">+{msg.reported_delay_days} days delay</strong>
                        ) : (
                          ''
                        )}
                      </span>
                      <span>{msg.sent_date || 'Date not available'}</span>
                    </div>
                  </button>
                );
              })}
            </div>
          )}
        </div>

        {/* Right: Message Inspector */}
        <div className="rounded-xl border border-border bg-surface p-5 shadow-card xl:col-span-7">
          {selectedMessage ? (
            <div className="space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-3 border-b border-border pb-3.5">
                <div>
                  <div className="flex items-center gap-2">
                    <Mail className="h-4 w-4 text-brand" />
                    <h3 className="text-base font-semibold text-ink">{selectedMessage.supplier_id}</h3>
                  </div>
                  <p className="mt-1 text-xs text-muted">
                    Product: <strong className="text-ink">{selectedMessage.product_name}</strong> (SKU{' '}
                    {selectedMessage.sku_id}) &middot; Received:{' '}
                    {selectedMessage.sent_date || 'Not available'}
                  </p>
                </div>
                <div className="flex flex-wrap items-center gap-1.5">
                  <StatusBadge
                    label={selectedMessage.provenance_label}
                    tone={selectedMessage.is_synthetic ? 'purple' : 'info'}
                  />
                  <StatusBadge
                    label={selectedMessage.classification_label}
                    tone={riskStatusToTone(selectedMessage.risk_status)}
                    withIcon
                  />
                </div>
              </div>

              {/* Original Message */}
              <div>
                <div className="mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-muted">
                  Original Supplier Message
                </div>
                <div className="rounded-xl border border-border bg-canvas p-4 text-[14px] leading-relaxed text-ink">
                  <HighlightedMessage
                    text={selectedMessage.message_text}
                    evidence={selectedMessage.evidence_snippet}
                    status={selectedMessage.risk_status}
                  />
                </div>
              </div>

              {/* Extracted Insights */}
              <div>
                <div className="mb-2 text-xs font-semibold text-ink">Key Information</div>
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
                  <div className="rounded-lg border border-border bg-canvas p-3">
                    <div className="text-[11px] font-semibold text-muted">Status</div>
                    <div className="mt-0.5 text-xs font-semibold text-ink">
                      {selectedMessage.classification_label}
                    </div>
                  </div>
                  <div className="rounded-lg border border-border bg-canvas p-3">
                    <div className="text-[11px] font-semibold text-muted">Affected Product</div>
                    <div className="mt-0.5 text-xs font-semibold text-ink">{selectedMessage.product_name}</div>
                  </div>
                  <div className="rounded-lg border border-border bg-canvas p-3">
                    <div className="text-[11px] font-semibold text-muted">Reported Delay</div>
                    <div className="mt-0.5 text-xs font-semibold text-ink">
                      {selectedMessage.reported_delay_days
                        ? `${selectedMessage.reported_delay_days} days`
                        : 'Not reported'}
                    </div>
                  </div>
                  <div className="rounded-lg border border-border bg-canvas p-3">
                    <div className="text-[11px] font-semibold text-muted">Reason</div>
                    <div className="mt-0.5 text-xs font-semibold text-ink">
                      {selectedMessage.reason || 'None reported'}
                    </div>
                  </div>
                </div>
              </div>

              {/* Simple Explanation & Suggested Attention */}
              <div
                className={`rounded-xl border p-4 text-xs leading-relaxed ${
                  ATTENTION_PANEL_MAP[selectedMessage.risk_status] || ATTENTION_PANEL_MAP.UNCLASSIFIED
                }`}
              >
                <div className="font-semibold">Simple Explanation</div>
                <p className="mt-0.5">{selectedMessage.what_it_means}</p>
                <div className="mt-2.5 font-semibold">Suggested Attention</div>
                <p className="mt-0.5">{selectedMessage.suggested_attention}</p>
              </div>
            </div>
          ) : (
            <EmptyState title="Select a Message" description="Choose any supplier update on the left to inspect it." />
          )}
        </div>
      </div>

      {/* Custom Message Check Expander */}
      <div className="rounded-xl border border-border bg-surface shadow-card">
        <button
          type="button"
          onClick={() => setTesterOpen((o) => !o)}
          className="flex w-full items-center justify-between px-5 py-3.5 text-left text-xs font-semibold text-ink hover:bg-canvas/60"
        >
          <span>Test a Custom Supplier Message</span>
          <ChevronDown className={`h-4 w-4 text-muted transition-transform ${testerOpen ? 'rotate-180' : ''}`} />
        </button>
        {testerOpen && (
          <div className="space-y-3 border-t border-border p-5">
            <textarea
              rows={2}
              value={customMsg}
              onChange={(e) => setCustomMsg(e.target.value)}
              className="w-full rounded-lg border border-border bg-canvas p-3 text-sm text-ink focus:border-brand focus:bg-surface focus:outline-none"
            />
            <button
              type="button"
              onClick={() => analyzeMutation.mutate(customMsg)}
              disabled={analyzeMutation.isPending}
              className="rounded-lg bg-brand px-4 py-2 text-xs font-semibold text-white hover:bg-brand-hover disabled:opacity-60"
            >
              {analyzeMutation.isPending ? 'Checking...' : 'Analyze Message'}
            </button>
            {analyzeMutation.data && (
              <div
                className={`rounded-xl border p-3.5 text-xs ${
                  ATTENTION_PANEL_MAP[analyzeMutation.data.risk_status] || ATTENTION_PANEL_MAP.UNCLASSIFIED
                }`}
              >
                <div className="flex items-center gap-2">
                  <StatusBadge
                    label={analyzeMutation.data.classification_label}
                    tone={riskStatusToTone(analyzeMutation.data.risk_status)}
                  />
                  {analyzeMutation.data.reported_delay_days && (
                    <strong>+{analyzeMutation.data.reported_delay_days} days reported</strong>
                  )}
                </div>
                <p className="mt-2">{analyzeMutation.data.what_it_means}</p>
                <p className="mt-1 font-medium">{analyzeMutation.data.suggested_attention}</p>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
};
