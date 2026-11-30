import React from 'react'
import { AlertCircle, AlertTriangle, CheckCircle2, Info, RotateCcw, X } from 'lucide-react'

const VARIANT_STYLES = {
  error: {
    container: 'bg-red-950/55 border-red-500/40 text-red-100',
    Icon: AlertCircle,
    iconColor: 'text-red-400',
  },
  warning: {
    container: 'bg-amber-950/50 border-amber-500/40 text-amber-100',
    Icon: AlertTriangle,
    iconColor: 'text-amber-400',
  },
  info: {
    container: 'bg-sky-950/45 border-sky-500/35 text-sky-100',
    Icon: Info,
    iconColor: 'text-sky-400',
  },
  success: {
    container: 'bg-emerald-950/50 border-emerald-500/40 text-emerald-100',
    Icon: CheckCircle2,
    iconColor: 'text-emerald-400',
  },
}

export default function AlertBanner({
  variant = 'error',
  code = null,
  title = null,
  message,
  actionLabel = null,
  onAction = null,
  retryable = false,
  onRetry = null,
  onDismiss = null,
}) {
  if (!message) return null
  const style = VARIANT_STYLES[variant] || VARIANT_STYLES.error
  const Icon = style.Icon

  return (
    <div
      role={variant === 'error' ? 'alert' : 'status'}
      aria-live={variant === 'error' ? 'assertive' : 'polite'}
      className={`border rounded-lg p-3.5 text-sm flex items-start gap-3 ${style.container}`}
    >
      <Icon className={`w-4 h-4 mt-0.5 shrink-0 ${style.iconColor}`} aria-hidden="true" />
      <div className="flex-1 min-w-0">
        {(title || code) && (
          <div className="flex flex-wrap items-center gap-2 mb-1">
            {title && <span className="font-semibold text-slate-100">{title}</span>}
            {code && (
              <span className="text-[11px] font-mono px-1.5 py-0.5 rounded bg-[#0B1120]/80 border border-current/25">
                {code}
              </span>
            )}
          </div>
        )}
        <p className="leading-relaxed break-words text-sm/relaxed opacity-95">{message}</p>
        {(actionLabel || retryable) && (
          <div className="mt-2.5 flex flex-wrap gap-2">
            {retryable && onRetry && (
              <button
                type="button"
                onClick={onRetry}
                className="inline-flex items-center gap-1.5 px-2.5 py-1 text-xs font-semibold rounded-md bg-[#111827] text-slate-100 border border-current/35 hover:bg-[#172033] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#818CF8]"
              >
                <RotateCcw className="w-3 h-3" aria-hidden="true" />
                <span>Retry</span>
              </button>
            )}
            {actionLabel && onAction && (
              <button
                type="button"
                onClick={onAction}
                className="inline-flex items-center px-2.5 py-1 text-xs font-semibold rounded-md bg-[#111827] text-slate-100 border border-current/35 hover:bg-[#172033] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#818CF8]"
              >
                {actionLabel}
              </button>
            )}
          </div>
        )}
      </div>
      {onDismiss && (
        <button
          type="button"
          onClick={onDismiss}
          aria-label="Dismiss message"
          className="p-1 rounded-md text-current/80 hover:text-white hover:bg-white/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#818CF8]"
        >
          <X className="w-4 h-4" aria-hidden="true" />
        </button>
      )}
    </div>
  )
}
