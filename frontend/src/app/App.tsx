import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AppShell } from '@/components/layout/AppShell';
import { Overview } from '@/pages/Overview';
import { Inventory } from '@/pages/Inventory';
import { DemandForecasting } from '@/pages/DemandForecasting';
import { SupplierIntelligence } from '@/pages/SupplierIntelligence';
import { InventoryOptimization } from '@/pages/InventoryOptimization';
import { Procurement } from '@/pages/Procurement';
import { PolicyPerformance } from '@/pages/PolicyPerformance';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 60_000,
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

export const AppRoutes: React.FC = () => (
  <AppShell>
    <Routes>
      <Route path="/" element={<Overview />} />
      <Route path="/inventory" element={<Inventory />} />
      <Route path="/forecasting" element={<DemandForecasting />} />
      <Route path="/suppliers" element={<SupplierIntelligence />} />
      <Route path="/optimization" element={<InventoryOptimization />} />
      <Route path="/procurement" element={<Procurement />} />
      <Route path="/policies" element={<PolicyPerformance />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  </AppShell>
);

export const App: React.FC = () => (
  <QueryClientProvider client={queryClient}>
    <BrowserRouter>
      <AppRoutes />
    </BrowserRouter>
  </QueryClientProvider>
);

export default App;
