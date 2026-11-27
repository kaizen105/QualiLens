import React from 'react'
import { AlertOctagon, AlertTriangle, CheckCircle2, FlaskConical, HelpCircle, ShieldCheck, UserCheck } from 'lucide-react'

const SEVERITY_CONFIG = {
  Critical: {
    classes: 'bg-red-50 text-red-800 border-red-200',
    Icon: AlertOctagon,
  },
  Major: {
    classes: 'bg-amber-50 text-amber-800 border-amber-200',
    Icon: AlertTriangle,
  },
  Minor: {
    classes: 'bg-emerald-50 text-emerald-800 border-emerald-200',
    Icon: CheckCircle2,
  },
  Unavailable: {
    classes: 'bg-slate-100 text-slate-700 border-slate-300',
    Icon: HelpCircle,
  },
}

export function SeverityBadge({ severity, prefix = null }) {
  const label = severity || 'Unassessed'
  const cfg = SEVERITY_CONFIG[severity] || {
    classes: 'bg-gray-100 text-gray-700 border-gray-200',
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
    classes: 'bg-amber-50 text-amber-800 border-amber-200',
    Icon: HelpCircle,
  },
  qa_reviewed: {
    label: 'QA Reviewed (Confirmed)',
    classes: 'bg-emerald-50 text-emerald-800 border-emerald-200',
    Icon: ShieldCheck,
  },
  qa_overridden: {
    label: 'QA Overridden',
    classes: 'bg-indigo-50 text-indigo-800 border-indigo-200',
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
      className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-xs font-semibold bg-amber-100 text-amber-900 border border-amber-300"
      title="Synthetic demo record generated for pipeline benchmarking — not a real patient or batch complaint"
    >
      <FlaskConical className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
      <span>SYNTHETIC DEMO{syntheticRecordId ? ` · ${syntheticRecordId}` : ''}</span>
    </span>
  )
}
