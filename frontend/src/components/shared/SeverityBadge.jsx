import React from 'react'
import { AlertOctagon, AlertTriangle, CheckCircle2, FlaskConical, HelpCircle, ShieldCheck, UserCheck } from 'lucide-react'

const SEVERITY_CONFIG = {
  Critical: {
    classes: 'bg-red-950/70 text-red-300 border-red-500/45',
    Icon: AlertOctagon,
  },
  Major: {
    classes: 'bg-amber-950/70 text-amber-300 border-amber-500/45',
    Icon: AlertTriangle,
  },
  Minor: {
    classes: 'bg-emerald-950/70 text-emerald-300 border-emerald-500/45',
    Icon: CheckCircle2,
  },
  Unavailable: {
    classes: 'bg-slate-800/80 text-slate-300 border-slate-600/60',
    Icon: HelpCircle,
  },
}

export function SeverityBadge({ severity, prefix = null }) {
  const label = severity || 'Unassessed'
  const cfg = SEVERITY_CONFIG[severity] || {
    classes: 'bg-slate-800/75 text-slate-300 border-slate-600/50',
    Icon: HelpCircle,
  }
  const Icon = cfg.Icon

  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold border ${cfg.classes}`}
    >
      <Icon className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
      <span>{prefix ? `${prefix}: ${label}` : label}</span>
    </span>
  )
}

const REVIEW_STATUS_CONFIG = {
  pending_qa_review: {
    label: 'Pending QA Review',
    classes: 'bg-amber-950/60 text-amber-300 border-amber-500/40',
    Icon: HelpCircle,
  },
  qa_reviewed: {
    label: 'QA Reviewed (Confirmed)',
    classes: 'bg-emerald-950/60 text-emerald-300 border-emerald-500/40',
    Icon: ShieldCheck,
  },
  qa_overridden: {
    label: 'QA Overridden',
    classes: 'bg-indigo-950/75 text-indigo-200 border-indigo-400/45',
    Icon: UserCheck,
  },
}

export function ReviewStatusBadge({ status }) {
  const cfg = REVIEW_STATUS_CONFIG[status] || REVIEW_STATUS_CONFIG.pending_qa_review
  const Icon = cfg.Icon

  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium border ${cfg.classes}`}
    >
      <Icon className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
      <span>{cfg.label}</span>
    </span>
  )
}

export function SyntheticBadge({ isSynthetic, syntheticRecordId = null }) {
  if (!isSynthetic) return null

  return (
    <span
      className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] font-semibold font-mono bg-amber-950/60 text-amber-300 border border-amber-500/40"
      title="Synthetic demo record generated for pipeline benchmarking — not a real patient or batch complaint"
    >
      <FlaskConical className="w-3.5 h-3.5 shrink-0 text-amber-400" aria-hidden="true" />
      <span>SYNTHETIC DEMO{syntheticRecordId ? ` · ${syntheticRecordId}` : ''}</span>
    </span>
  )
}
