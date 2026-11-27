import React from 'react'
import { AlertCircle, AlertTriangle, CheckCircle2, Info, RotateCcw, X } from 'lucide-react'

const VARIANT_STYLES = {
  error: {
    container: 'bg-red-50 border-red-200 text-red-900',
    Icon: AlertCircle,
    iconColor: 'text-red-600',
  },
  warning: {
    container: 'bg-amber-50 border-amber-200 text-amber-900',
    Icon: AlertTriangle,
    iconColor: 'text-amber-600',
  },
  info: {
    container: 'bg-blue-50 border-blue-200 text-blue-900',
    Icon: Info,
    iconColor: 'text-blue-600',
  },
  success: {
    container: 'bg-emerald-50 border-emerald-200 text-emerald-900',
    Icon: CheckCircle2,
    iconColor: 'text-emerald-600',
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
          <div className="flex flex-wrap items-center gap-2 mb-0.5">
            {title && <span className="font-semibold">{title}</span>}
            {code && (
              <span className="text-[11px] font-mono px-1.5 py-0.5 rounded bg-white/70 border border-current/20">
                {code}
              </span>
            )}
          </div>
        )}
        <p className="leading-relaxed break-words">{message}</p>
        {(actionLabel || retryable) && (
          <div className="mt-2 flex flex-wrap gap-2">
            {retryable && onRetry && (
              <button
                type="button"
                onClick={onRetry}
                className="inline-flex items-center gap-1 px-2.5 py-1 text-xs font-semibold rounded bg-white border border-current/30 hover:bg-white/80 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
              >
                <RotateCcw className="w-3 h-3" aria-hidden="true" />
                <span>Retry</span>
              </button>
            )}
            {actionLabel && onAction && (
              <button
                type="button"
                onClick={onAction}
                className="inline-flex items-center px-2.5 py-1 text-xs font-semibold rounded bg-white border border-current/30 hover:bg-white/80 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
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
          className="p-0.5 rounded hover:bg-black/5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
        >
          <X className="w-4 h-4" aria-hidden="true" />
        </button>
      )}
    </div>
  )
}
