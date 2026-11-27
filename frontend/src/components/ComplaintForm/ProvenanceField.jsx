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
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-medium bg-blue-50 text-blue-700 border border-blue-200">
          <Edit3 className="w-3 h-3" aria-hidden="true" />
          <span>Manual QA Entry</span>
        </span>
      )
    }
    if (interpretation) {
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-medium bg-purple-50 text-purple-800 border border-purple-200">
          <Sparkles className="w-3 h-3" aria-hidden="true" />
          <span>Model-Inferred</span>
        </span>
      )
    }
    if (status === 'verified') {
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-medium bg-emerald-50 text-emerald-800 border border-emerald-200">
          <CheckCircle2 className="w-3 h-3" aria-hidden="true" />
          <span>Verified Source Quote{pageNum != null ? ` · p.${pageNum}` : ''}</span>
        </span>
      )
    }
    if (status === 'missing_evidence' || status === 'unverified_quote') {
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-medium bg-amber-50 text-amber-800 border border-amber-200">
          <AlertTriangle className="w-3 h-3" aria-hidden="true" />
          <span>Quarantined ({status === 'missing_evidence' ? 'No Quote' : 'Quote Mismatch'})</span>
        </span>
      )
    }
    if (status === 'not_mentioned') {
      return (
        <span className="inline-flex items-center px-2 py-0.5 rounded text-[11px] font-medium bg-gray-100 text-gray-600 border border-gray-200">
          Not in source
        </span>
      )
    }
    return null
  }

  const inputClass = editable
    ? `w-full px-3 py-2 border rounded-md shadow-sm text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-indigo-500 ${
        value ? 'border-blue-300 bg-blue-50/40' : 'border-gray-300 bg-white'
      }`
    : value
      ? 'w-full px-3 py-2 border border-blue-200 rounded-md shadow-sm text-sm text-gray-900 bg-blue-50/40 cursor-default focus:outline-none'
      : 'w-full px-3 py-2 border border-gray-200 rounded-md shadow-sm text-sm text-gray-400 bg-gray-50 cursor-default focus:outline-none'

  return (
    <div className="flex flex-col">
      <div className="flex flex-wrap items-center justify-between gap-1.5 mb-1">
        <label htmlFor={inputId} className="block text-sm font-medium text-gray-700">
          {label}
          {required && <span className="text-red-600 ml-0.5" aria-hidden="true">*</span>}
        </label>
        <div className="flex items-center gap-1.5">
          {renderBadge()}
          {quote && (
            <button
              type="button"
              onClick={() => setShowQuote((prev) => !prev)}
              aria-expanded={showQuote}
              className="inline-flex items-center gap-0.5 text-[11px] font-medium text-indigo-700 hover:text-indigo-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 rounded px-1"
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
          className={`${inputClass} resize-y`}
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
        <blockquote className="mt-1.5 px-3 py-2 text-xs text-gray-700 bg-emerald-50/60 border-l-2 border-emerald-400 rounded-r">
          <span className="font-semibold text-emerald-900">Source Quote{pageNum != null ? ` (Page ${pageNum})` : ''}: </span>
          &ldquo;{quote}&rdquo;
        </blockquote>
      )}

      {dateWarning && (
        <p className="mt-1 text-xs text-amber-700 flex items-start gap-1">
          <AlertTriangle className="w-3.5 h-3.5 mt-0.5 shrink-0" aria-hidden="true" />
          <span>{dateWarning}</span>
        </p>
      )}
    </div>
  )
}
