import React, { useState } from 'react';
import { useLocation } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import { Sidebar } from './Sidebar';
import { TopNav } from './TopNav';
import { api } from '@/services/api';
import { downloadCsv } from '@/utils/csv';
import type { OptimizationSettings } from '@/types/api';

const ROUTE_TITLES: Record<string, string> = {
  '/': 'Inventory Command Centre',
  '/inventory': 'Inventory Management',
  '/forecasting': 'Demand Intelligence',
  '/suppliers': 'Supplier Control Centre',
  '/optimization': 'Smart Restocking',
  '/procurement': 'Restocking Recommendations',
  '/policies': 'Restocking Strategy Comparison',
};

export const AppShell: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const location = useLocation();
  const queryClient = useQueryClient();
  const prefersReduced = useReducedMotion();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  const settingsQuery = useQuery({
    queryKey: ['optimization-settings'],
    queryFn: api.getOptimizationSettings,
  });

  const overviewQuery = useQuery({
    queryKey: ['dashboard-overview'],
    queryFn: api.getDashboardOverview,
  });

  const recalcMutation = useMutation({
    mutationFn: (next: OptimizationSettings) => api.recalculateOptimization(next),
    onSuccess: () => {
      queryClient.invalidateQueries();
    },
  });

  const activeSettings: OptimizationSettings = settingsQuery.data ?? {
    policy_name: 'Policy C',
    top_n_skus: 5,
    service_level: 0.95,
    base_lead_time_days: 7,
  };

  const handleExport = async () => {
    try {
      const inv = await api.getInventory();
      downloadCsv(
        inv.items as unknown as Record<string, unknown>[],
        `smart_inventory_${new Date().toISOString().slice(0, 10)}.csv`,
      );
    } catch {
      // ignore export failure silently
    }
  };

  const pageTitle = ROUTE_TITLES[location.pathname] || 'Smart Inventory Agent';
  const alertCount = overviewQuery.data?.active_alerts_count ?? 0;

  return (
    <div className="flex h-screen w-full overflow-hidden bg-canvas text-ink">
      {/* Desktop Sidebar */}
      <div className="hidden lg:flex">
        <Sidebar
          collapsed={collapsed}
          onToggleCollapse={() => setCollapsed((c) => !c)}
          settings={activeSettings}
          isRecalculating={recalcMutation.isPending}
          onRecalculate={(next) => recalcMutation.mutate(next)}
          alertCount={alertCount}
        />
      </div>

      {/* Mobile Drawer Sidebar */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-ink/30" onClick={() => setMobileOpen(false)} />
          <div className="relative z-10 flex">
            <Sidebar
              collapsed={false}
              onToggleCollapse={() => setMobileOpen(false)}
              settings={activeSettings}
              isRecalculating={recalcMutation.isPending}
              onRecalculate={(next) => {
                recalcMutation.mutate(next);
                setMobileOpen(false);
              }}
              alertCount={alertCount}
            />
          </div>
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
        <TopNav
          title={pageTitle}
          alertCount={alertCount}
          isRefreshing={recalcMutation.isPending}
          onRefresh={() => recalcMutation.mutate(activeSettings)}
          onExport={handleExport}
          onToggleMobileMenu={() => setMobileOpen((o) => !o)}
        />

        <main className="flex-1 overflow-y-auto px-5 py-6 lg:px-8">
          <AnimatePresence mode="wait">
            <motion.div
              key={location.pathname}
              initial={prefersReduced ? false : { opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              exit={prefersReduced ? undefined : { opacity: 0 }}
              transition={{ duration: 0.18 }}
              className="mx-auto w-full max-w-[1600px]"
            >
              {children}
            </motion.div>
          </AnimatePresence>
        </main>
      </div>
    </div>
  );
};
