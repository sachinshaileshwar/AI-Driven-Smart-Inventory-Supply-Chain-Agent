import React, { useState } from 'react';
import { NavLink } from 'react-router-dom';
import {
  BarChart3,
  Box,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ClipboardList,
  LayoutDashboard,
  MailWarning,
  PackageSearch,
  SlidersHorizontal,
  Sparkles,
  TrendingUp,
} from 'lucide-react';
import type { OptimizationSettings, PolicyName } from '@/types/api';

const MAIN_ITEMS = [
  { to: '/', label: 'Overview', icon: LayoutDashboard },
  { to: '/inventory', label: 'Inventory Management', icon: PackageSearch },
  { to: '/forecasting', label: 'Demand Forecasting', icon: TrendingUp },
  { to: '/suppliers', label: 'Supplier Intelligence', icon: MailWarning },
  { to: '/optimization', label: 'Inventory Optimization', icon: Sparkles },
  { to: '/procurement', label: 'Procurement Recommendations', icon: ClipboardList },
];

const ANALYTICS_ITEMS = [
  { to: '/policies', label: 'Policy Performance', icon: BarChart3 },
];

const POLICY_FRIENDLY: Record<PolicyName, string> = {
  'Policy C': 'Forecast + Supplier-Aware',
  'Policy B': 'Forecast-Based',
  'Policy A': 'Traditional Fixed-Level',
};

interface SidebarProps {
  collapsed: boolean;
  onToggleCollapse: () => void;
  settings: OptimizationSettings;
  isRecalculating: boolean;
  onRecalculate: (next: OptimizationSettings) => void;
  alertCount: number;
}

export const Sidebar: React.FC<SidebarProps> = ({
  collapsed,
  onToggleCollapse,
  settings,
  isRecalculating,
  onRecalculate,
  alertCount,
}) => {
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [draft, setDraft] = useState<OptimizationSettings>(settings);

  React.useEffect(() => {
    setDraft(settings);
  }, [settings]);

  return (
    <aside
      className={`flex shrink-0 flex-col border-r border-border bg-surface transition-all duration-200 ${
        collapsed ? 'w-[72px]' : 'w-[254px]'
      }`}
    >
      {/* Brand Header */}
      <div className="flex h-16 items-center justify-between border-b border-border px-3.5">
        <div className="flex items-center gap-2.5 overflow-hidden">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-brand text-white shadow-sm">
            <Box className="h-5 w-5" />
          </div>
          {!collapsed && (
            <div className="min-w-0">
              <div className="truncate text-[14px] font-bold leading-tight text-ink">
                Smart Inventory Agent
              </div>
              <div className="truncate text-[11px] font-medium text-muted">
                AI-Powered Supply Chain Intelligence
              </div>
            </div>
          )}
        </div>
        <button
          type="button"
          onClick={onToggleCollapse}
          aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          className="hidden h-7 w-7 shrink-0 items-center justify-center rounded-md text-muted hover:bg-canvas hover:text-ink lg:inline-flex"
        >
          {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
        </button>
      </div>

      {/* Navigation Sections */}
      <nav className="flex-1 overflow-y-auto px-2.5 py-3">
        {!collapsed && (
          <div className="mb-1.5 px-2.5 text-[10.5px] font-semibold uppercase tracking-wider text-muted">
            Main
          </div>
        )}
        <div className="space-y-0.5">
          {MAIN_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              className={({ isActive }) =>
                `group flex items-center justify-between rounded-lg px-2.5 py-2 text-[13px] font-medium transition-all duration-150 ${
                  isActive
                    ? 'bg-brand-soft font-semibold text-brand'
                    : 'text-muted hover:translate-x-0.5 hover:bg-canvas hover:text-ink'
                }`
              }
            >
              <div className="flex items-center gap-2.5 truncate">
                <Icon className="h-4 w-4 shrink-0" />
                {!collapsed && <span className="truncate">{label}</span>}
              </div>
              {!collapsed && to === '/suppliers' && alertCount > 0 && (
                <span className="ml-1 inline-flex h-5 min-w-[20px] items-center justify-center rounded-full bg-status-critical px-1.5 text-[10.5px] font-semibold text-white">
                  {alertCount}
                </span>
              )}
            </NavLink>
          ))}
        </div>

        {!collapsed && (
          <div className="mb-1.5 mt-5 px-2.5 text-[10.5px] font-semibold uppercase tracking-wider text-muted">
            Analytics
          </div>
        )}
        <div className={`space-y-0.5 ${collapsed ? 'mt-4' : ''}`}>
          {ANALYTICS_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) =>
                `group flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-[13px] font-medium transition-all duration-150 ${
                  isActive
                    ? 'bg-brand-soft font-semibold text-brand'
                    : 'text-muted hover:translate-x-0.5 hover:bg-canvas hover:text-ink'
                }`
              }
            >
              <Icon className="h-4 w-4 shrink-0" />
              {!collapsed && <span className="truncate">{label}</span>}
            </NavLink>
          ))}
        </div>
      </nav>

      {/* Bottom Optimization Settings & Active Config */}
      {!collapsed && (
        <div className="border-t border-border p-3">
          <button
            type="button"
            onClick={() => setSettingsOpen((prev) => !prev)}
            className="flex w-full items-center justify-between rounded-lg border border-border bg-canvas px-3 py-2 text-xs font-semibold text-ink hover:border-brand"
          >
            <span className="flex items-center gap-2">
              <SlidersHorizontal className="h-3.5 w-3.5 text-brand" />
              Optimization Settings
            </span>
            <ChevronDown
              className={`h-3.5 w-3.5 text-muted transition-transform ${settingsOpen ? 'rotate-180' : ''}`}
            />
          </button>

          {settingsOpen && (
            <div className="mt-2.5 space-y-2.5 rounded-lg border border-border bg-surface p-3 text-xs">
              <div>
                <label className="mb-1 block font-medium text-muted">Restocking Strategy</label>
                <select
                  value={draft.policy_name}
                  onChange={(e) => setDraft({ ...draft, policy_name: e.target.value as PolicyName })}
                  className="w-full rounded-md border border-border bg-surface px-2 py-1.5 text-xs text-ink focus:border-brand focus:outline-none"
                >
                  <option value="Policy C">Forecast + Supplier-Aware</option>
                  <option value="Policy B">Forecast-Based</option>
                  <option value="Policy A">Traditional Fixed-Level</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block font-medium text-muted">
                  Products Tracked ({draft.top_n_skus})
                </label>
                <input
                  type="range"
                  min={3}
                  max={15}
                  value={draft.top_n_skus}
                  onChange={(e) => setDraft({ ...draft, top_n_skus: Number(e.target.value) })}
                  className="w-full accent-brand"
                />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="mb-1 block font-medium text-muted">Availability</label>
                  <select
                    value={draft.service_level}
                    onChange={(e) => setDraft({ ...draft, service_level: Number(e.target.value) })}
                    className="w-full rounded-md border border-border bg-surface px-2 py-1.5 text-xs text-ink focus:border-brand focus:outline-none"
                  >
                    <option value={0.95}>95%</option>
                    <option value={0.9}>90%</option>
                    <option value={0.99}>99%</option>
                  </select>
                </div>
                <div>
                  <label className="mb-1 block font-medium text-muted">Lead Time (d)</label>
                  <input
                    type="number"
                    min={1}
                    max={30}
                    value={draft.base_lead_time_days}
                    onChange={(e) =>
                      setDraft({
                        ...draft,
                        base_lead_time_days: Math.max(1, Math.min(30, Number(e.target.value) || 7)),
                      })
                    }
                    className="w-full rounded-md border border-border bg-surface px-2 py-1.5 text-xs text-ink focus:border-brand focus:outline-none"
                  />
                </div>
              </div>
              <button
                type="button"
                disabled={isRecalculating}
                onClick={() => onRecalculate(draft)}
                className="w-full rounded-lg bg-brand py-1.5 text-xs font-semibold text-white transition-colors hover:bg-brand-hover disabled:opacity-60"
              >
                {isRecalculating ? 'Recalculating...' : 'Apply & Recalculate'}
              </button>
            </div>
          )}

          <div className="mt-2.5 rounded-lg border border-border bg-canvas px-3 py-2 text-[11px] leading-relaxed text-muted">
            <div className="font-semibold text-ink">Active Configuration</div>
            <div>
              {POLICY_FRIENDLY[settings.policy_name]} &middot; {settings.top_n_skus} SKUs &middot;{' '}
              {Math.round(settings.service_level * 100)}% &middot; {settings.base_lead_time_days}d
            </div>
          </div>
        </div>
      )}
    </aside>
  );
};
