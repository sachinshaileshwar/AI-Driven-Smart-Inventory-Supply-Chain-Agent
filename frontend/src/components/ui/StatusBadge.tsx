import React from 'react';
import { AlertCircle, AlertTriangle, CheckCircle2, Info } from 'lucide-react';

export type BadgeTone = 'critical' | 'warning' | 'success' | 'info' | 'purple' | 'neutral';

const TONE_CLASSES: Record<BadgeTone, string> = {
  critical: 'bg-[#FDF2F2] text-[#B43232] border-[#F5C7C7]',
  warning: 'bg-[#FEF7EA] text-[#A66E17] border-[#F7DFB3]',
  success: 'bg-[#EAF7F2] text-[#147B59] border-[#B7E4D3]',
  info: 'bg-[#EEF4FC] text-[#2D64AD] border-[#C5DAF6]',
  purple: 'bg-[#F3F1FD] text-[#5746D8] border-[#DFDAFA]',
  neutral: 'bg-[#F2F4F7] text-[#4E5866] border-[#D9DFE7]',
};

export function riskStatusToTone(status: string): BadgeTone {
  switch (status) {
    case 'CONFIRMED_DELAY':
      return 'critical';
    case 'POTENTIAL_DISRUPTION':
      return 'warning';
    case 'NORMAL_STATUS':
      return 'success';
    default:
      return 'neutral';
  }
}

export function stockStatusToTone(status: string): BadgeTone {
  switch (status) {
    case 'OUT_OF_STOCK':
    case 'REORDER_TRIGGERED':
      return 'critical';
    case 'LOW_BUFFER':
      return 'warning';
    case 'SUFFICIENT':
      return 'success';
    default:
      return 'neutral';
  }
}

export function priorityToTone(priority: string): BadgeTone {
  switch (priority) {
    case 'CRITICAL':
      return 'critical';
    case 'HIGH':
      return 'warning';
    case 'MEDIUM':
      return 'purple';
    default:
      return 'neutral';
  }
}

interface StatusBadgeProps {
  label: string;
  tone?: BadgeTone;
  withIcon?: boolean;
}

export const StatusBadge: React.FC<StatusBadgeProps> = ({
  label,
  tone = 'neutral',
  withIcon = false,
}) => {
  const Icon =
    tone === 'critical'
      ? AlertCircle
      : tone === 'warning'
        ? AlertTriangle
        : tone === 'success'
          ? CheckCircle2
          : Info;

  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold whitespace-nowrap ${TONE_CLASSES[tone]}`}
    >
      {withIcon && <Icon className="h-3 w-3 shrink-0" />}
      <span>{label}</span>
    </span>
  );
};
