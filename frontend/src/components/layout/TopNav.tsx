import React from 'react';
import { useNavigate } from 'react-router-dom';
import { Bell, Calendar, Download, Menu, RefreshCw } from 'lucide-react';

interface TopNavProps {
  title: string;
  alertCount: number;
  isRefreshing: boolean;
  onRefresh: () => void;
  onExport?: () => void;
  onToggleMobileMenu: () => void;
}

export const TopNav: React.FC<TopNavProps> = ({
  title,
  alertCount,
  isRefreshing,
  onRefresh,
  onExport,
  onToggleMobileMenu,
}) => {
  const navigate = useNavigate();
  const today = new Date().toLocaleDateString('en-US', {
    month: 'short',
    day: '2-digit',
    year: 'numeric',
  });

  return (
    <header className="flex h-16 shrink-0 items-center justify-between border-b border-border bg-surface px-5 lg:px-7">
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={onToggleMobileMenu}
          aria-label="Toggle navigation"
          className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-border text-ink hover:bg-canvas lg:hidden"
        >
          <Menu className="h-4 w-4" />
        </button>
        <h1 className="text-[19px] font-semibold tracking-tight text-ink">{title}</h1>
      </div>

      <div className="flex items-center gap-2.5">
        <span className="hidden items-center gap-1.5 rounded-lg border border-border bg-canvas px-2.5 py-1.5 text-xs font-medium text-ink sm:inline-flex">
          <Calendar className="h-3.5 w-3.5 text-muted" />
          {today}
        </span>

        <button
          type="button"
          onClick={() => navigate('/suppliers')}
          className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-semibold transition-colors ${
            alertCount > 0
              ? 'border-[#F5C7C7] bg-[#FDF2F2] text-[#B43232] hover:bg-[#FADAD9]'
              : 'border-border bg-canvas text-ink hover:bg-surface'
          }`}
        >
          <Bell className="h-3.5 w-3.5" />
          <span>{alertCount} Alerts</span>
        </button>

        <button
          type="button"
          onClick={onRefresh}
          disabled={isRefreshing}
          className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-surface px-3 py-1.5 text-xs font-semibold text-ink transition-colors hover:border-brand hover:text-brand disabled:opacity-60"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${isRefreshing ? 'animate-spin' : ''}`} />
          <span className="hidden sm:inline">Refresh</span>
        </button>

        {onExport && (
          <button
            type="button"
            onClick={onExport}
            className="inline-flex items-center gap-1.5 rounded-lg bg-brand px-3.5 py-1.5 text-xs font-semibold text-white shadow-sm transition-all hover:bg-brand-hover active:scale-[0.98]"
          >
            <Download className="h-3.5 w-3.5" />
            <span>Export</span>
          </button>
        )}
      </div>
    </header>
  );
};
