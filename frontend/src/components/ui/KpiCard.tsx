import React, { useEffect, useState } from 'react';
import { motion, useReducedMotion } from 'framer-motion';
import type { LucideIcon } from 'lucide-react';
import type { BadgeTone } from './StatusBadge';

const ICON_TONES: Record<BadgeTone | 'teal', string> = {
  purple: 'bg-[#F3F1FD] text-[#5746D8]',
  teal: 'bg-[#EAF7F4] text-[#16A085]',
  success: 'bg-[#EAF7F2] text-[#199B70]',
  warning: 'bg-[#FEF7EA] text-[#A66E17]',
  critical: 'bg-[#FDF2F2] text-[#DC4C4C]',
  info: 'bg-[#EEF4FC] text-[#4384D8]',
  neutral: 'bg-[#F5F6F8] text-[#697586]',
};

const VALUE_TONES: Record<string, string> = {
  purple: 'text-brand',
  teal: 'text-teal',
  success: 'text-status-success',
  warning: 'text-status-warning',
  critical: 'text-status-critical',
  info: 'text-status-info',
  neutral: 'text-ink',
};

interface KpiCardProps {
  label: string;
  value: number | string;
  subtitle?: string;
  icon: LucideIcon;
  tone?: BadgeTone | 'teal';
  prefix?: string;
  suffix?: string;
  decimals?: number;
  index?: number;
}

export const KpiCard: React.FC<KpiCardProps> = ({
  label,
  value,
  subtitle,
  icon: Icon,
  tone = 'neutral',
  prefix = '',
  suffix = '',
  decimals = 0,
  index = 0,
}) => {
  const prefersReduced = useReducedMotion();
  const isNumeric = typeof value === 'number';
  const [displayNum, setDisplayNum] = useState<number>(isNumeric ? (prefersReduced ? value : 0) : 0);

  useEffect(() => {
    if (!isNumeric) return;
    if (prefersReduced) {
      setDisplayNum(value);
      return;
    }
    let raf = 0;
    const duration = 420;
    const start = performance.now();
    const tick = (now: number) => {
      const t = Math.min(1, (now - start) / duration);
      const eased = 1 - Math.pow(1 - t, 3);
      setDisplayNum(value * eased);
      if (t < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [value, isNumeric, prefersReduced]);

  const formatted = isNumeric
    ? `${prefix}${displayNum.toLocaleString(undefined, {
        minimumFractionDigits: decimals,
        maximumFractionDigits: decimals,
      })}${suffix}`
    : `${prefix}${value}${suffix}`;

  return (
    <motion.div
      initial={prefersReduced ? false : { opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.24, delay: index * 0.04 }}
      className="rounded-xl border border-border bg-surface p-4 shadow-card transition-all duration-150 hover:-translate-y-0.5 hover:shadow-card-hover"
    >
      <div className="mb-2 flex items-center justify-between gap-2">
        <span className="text-[12.5px] font-semibold text-muted">{label}</span>
        <span
          className={`inline-flex h-7 w-7 items-center justify-center rounded-lg ${ICON_TONES[tone] || ICON_TONES.neutral}`}
        >
          <Icon className="h-4 w-4" />
        </span>
      </div>
      <div className={`text-[26px] font-bold leading-tight tabular-nums ${VALUE_TONES[tone] || 'text-ink'}`}>
        {formatted}
      </div>
      {subtitle && <div className="mt-1 text-[12px] text-muted">{subtitle}</div>}
    </motion.div>
  );
};
