import React from 'react';
import { AlertTriangle, ArrowRight, Package, RefreshCw } from 'lucide-react';

export const LoadingSkeleton: React.FC<{ rows?: number }> = ({ rows = 3 }) => (
  <div className="space-y-4">
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
      {[0, 1, 2, 3].map((idx) => (
        <div key={idx} className="h-24 animate-pulse rounded-xl border border-border bg-surface p-4">
          <div className="mb-3 h-3 w-24 rounded bg-canvas" />
          <div className="h-6 w-20 rounded bg-canvas" />
        </div>
      ))}
    </div>
    {Array.from({ length: rows }).map((_, i) => (
      <div key={i} className="h-40 animate-pulse rounded-xl border border-border bg-surface" />
    ))}
  </div>
);

export const ErrorState: React.FC<{ message: string; onRetry?: () => void }> = ({ message, onRetry }) => (
  <div className="rounded-xl border border-[#F5C7C7] bg-[#FDF2F2] p-6 text-center">
    <AlertTriangle className="mx-auto mb-2 h-7 w-7 text-status-critical" />
    <h3 className="text-sm font-semibold text-[#992626]">Unable to Load Data</h3>
    <p className="mt-1 text-xs text-[#B43232]">{message}</p>
    {onRetry && (
      <button
        type="button"
        onClick={onRetry}
        className="mt-3 inline-flex items-center gap-1.5 rounded-lg bg-surface px-3 py-1.5 text-xs font-semibold text-ink border border-border hover:border-brand"
      >
        <RefreshCw className="h-3.5 w-3.5" />
        Retry
      </button>
    )}
  </div>
);

export const EmptyState: React.FC<{ title: string; description: string }> = ({ title, description }) => (
  <div className="rounded-xl border border-border bg-surface px-6 py-10 text-center shadow-card">
    <Package className="mx-auto mb-2.5 h-7 w-7 text-muted" />
    <h3 className="text-sm font-semibold text-ink">{title}</h3>
    <p className="mt-1 text-xs text-muted">{description}</p>
  </div>
);

export const AlertBanner: React.FC<{
  count: number;
  text: string;
  actionLabel?: string;
  onAction?: () => void;
}> = ({ count, text, actionLabel = 'View Alerts', onAction }) => {
  if (count <= 0) return null;
  return (
    <div className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#DFDAFA] bg-brand-soft px-4 py-2.5">
      <div className="flex items-center gap-2.5 text-[13.5px] text-ink">
        <AlertTriangle className="h-4 w-4 shrink-0 text-brand" />
        <span>
          <strong className="font-semibold">{count} active alerts</strong> &middot; {text}
        </span>
      </div>
      {onAction && (
        <button
          type="button"
          onClick={onAction}
          className="inline-flex items-center gap-1 text-xs font-semibold text-brand hover:underline"
        >
          <span>{actionLabel}</span>
          <ArrowRight className="h-3.5 w-3.5" />
        </button>
      )}
    </div>
  );
};

export const SectionHeader: React.FC<{ title: string; subtitle?: string; right?: React.ReactNode }> = ({
  title,
  subtitle,
  right,
}) => (
  <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
    <div>
      <h2 className="text-[17px] font-semibold text-ink">{title}</h2>
      {subtitle && <p className="text-[12.5px] text-muted">{subtitle}</p>}
    </div>
    {right}
  </div>
);
