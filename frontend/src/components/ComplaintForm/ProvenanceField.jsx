import React, { useId, useState } from 'react'
import { AlertTriangle, CheckCircle2, ChevronDown, ChevronUp, Edit3, Sparkles } from 'lucide-react'

export default function ProvenanceField({
  label,
  fieldName,
  value,
  placeholder = 'Awaiting extraction or manual entry...',
  required = false,
  multiline = false,
  editable = false,
  onChange = null,
  evidence = null,
  interpretation = null,
  isManual = false,
  dateWarning = null,
}) {
  const inputId = useId()
  const [showQuote, setShowQuote] = useState(false)

  const status = evidence?.evidence_status
  const quote = evidence?.evidence_quote
  const pageNum = evidence?.page_number

  const renderBadge = () => {
    if (isManual) {
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-medium bg-sky-950/60 text-sky-300 border border-sky-500/40">
          <Edit3 className="w-3 h-3" aria-hidden="true" />
          <span>Manual QA Entry</span>
        </span>
      )
    }
    if (interpretation) {
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-medium bg-violet-950/60 text-violet-300 border border-violet-500/40">
          <Sparkles className="w-3 h-3" aria-hidden="true" />
          <span>Model-Inferred</span>
        </span>
      )
    }
    if (status === 'verified') {
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-medium bg-emerald-950/60 text-emerald-300 border border-emerald-500/40">
          <CheckCircle2 className="w-3 h-3" aria-hidden="true" />
          <span>Verified Source Quote{pageNum != null ? ` · p.${pageNum}` : ''}</span>
        </span>
      )
    }
    if (status === 'missing_evidence' || status === 'unverified_quote') {
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-medium bg-amber-950/60 text-amber-300 border border-amber-500/45">
          <AlertTriangle className="w-3 h-3" aria-hidden="true" />
          <span>Quarantined ({status === 'missing_evidence' ? 'No Quote' : 'Quote Mismatch'})</span>
        </span>
      )
    }
    if (status === 'not_mentioned') {
      return (
        <span className="inline-flex items-center px-2 py-0.5 rounded text-[11px] font-medium bg-[#172033] text-slate-400 border border-[var(--ql-border-subtle)]">
          Not in source
        </span>
      )
    }
    return null
  }

  const inputClass = editable
    ? `ql-input ${value ? 'border-indigo-400/40 bg-[#0F172A] text-slate-100' : ''}`
    : value
      ? 'w-full px-3 py-2 border border-[#2C3C57] rounded-lg text-sm text-slate-100 bg-[#141E30] cursor-default focus:outline-none focus:ring-2 focus:ring-[#818CF8]/40'
      : 'w-full px-3 py-2 border border-[#1E2B40] rounded-lg text-sm text-slate-500 bg-[#0C1220] cursor-default focus:outline-none'

  return (
    <div className="flex flex-col">
      <div className="flex flex-wrap items-center justify-between gap-1.5 mb-1.5">
        <label htmlFor={inputId} className="block text-xs font-semibold text-slate-300 tracking-wide">
          {label}
          {required && <span className="text-red-400 ml-1" aria-hidden="true">*</span>}
        </label>
        <div className="flex items-center gap-1.5">
          {renderBadge()}
          {quote && (
            <button
              type="button"
              onClick={() => setShowQuote((prev) => !prev)}
              aria-expanded={showQuote}
              className="inline-flex items-center gap-0.5 text-[11px] font-medium text-indigo-300 hover:text-indigo-200 hover:bg-indigo-500/15 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#818CF8] rounded px-1.5 py-0.5 transition-colors"
            >
              <span>{showQuote ? 'Hide quote' : 'Quote'}</span>
              {showQuote ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
            </button>
          )}
        </div>
      </div>

      {multiline ? (
        <textarea
          id={inputId}
          name={fieldName}
          rows={3}
          readOnly={!editable}
          required={required}
          value={value ?? ''}
          placeholder={placeholder}
          onChange={editable && onChange ? (e) => onChange(e.target.value) : undefined}
          className={`${inputClass} resize-y leading-relaxed`}
        />
      ) : (
        <input
          id={inputId}
          name={fieldName}
          type="text"
          readOnly={!editable}
          required={required}
          value={value ?? ''}
          placeholder={placeholder}
          onChange={editable && onChange ? (e) => onChange(e.target.value) : undefined}
          className={inputClass}
        />
      )}

      {showQuote && quote && (
        <blockquote className="mt-2 px-3 py-2 text-xs text-slate-200 bg-emerald-950/35 border-l-2 border-emerald-400 rounded-r-md leading-relaxed">
          <span className="font-semibold text-emerald-300">
            Source Quote{pageNum != null ? ` (Page ${pageNum})` : ''}:{' '}
          </span>
          &ldquo;{quote}&rdquo;
        </blockquote>
      )}

      {dateWarning && (
        <p className="mt-1.5 text-xs text-amber-300 flex items-start gap-1.5">
          <AlertTriangle className="w-3.5 h-3.5 mt-0.5 shrink-0 text-amber-400" aria-hidden="true" />
          <span>{dateWarning}</span>
        </p>
      )}
    </div>
  )
}
