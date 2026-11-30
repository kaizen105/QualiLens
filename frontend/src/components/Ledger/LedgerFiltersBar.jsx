import React, { useId } from 'react'
import { Filter, RotateCcw, Search } from 'lucide-react'

export default function LedgerFiltersBar({
  filters,
  onFilterChange,
  onSearchSubmit,
  onReset,
  disabled = false,
}) {
  const searchId = useId()
  const statusId = useId()
  const severityId = useId()
  const reviewId = useId()
  const scopeId = useId()
  const limitId = useId()

  const handleSubmit = (e) => {
    e.preventDefault()
    onSearchSubmit?.()
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="ql-panel p-4 space-y-3"
      aria-label="Complaint Ledger Filters"
    >
      <div className="flex flex-wrap items-end gap-3">
        <div className="flex-1 min-w-[220px]">
          <label htmlFor={searchId} className="block text-xs font-semibold text-slate-300 mb-1.5">
            Search Product, Batch/Lot, or Synthetic ID
          </label>
          <div className="relative flex items-center">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 pointer-events-none" aria-hidden="true" />
            <input
              id={searchId}
              type="text"
              value={filters.q}
              onChange={(e) => onFilterChange({ q: e.target.value })}
              placeholder="e.g. Amoxicillin, LOT-100, SYN-42..."
              className="ql-input pl-9"
            />
          </div>
        </div>

        <div className="w-full sm:w-auto min-w-[135px]">
          <label htmlFor={severityId} className="block text-xs font-semibold text-slate-300 mb-1.5">
            Effective Severity
          </label>
          <select
            id={severityId}
            value={filters.severity}
            onChange={(e) => onFilterChange({ severity: e.target.value, offset: 0 }, true)}
            className="ql-input"
          >
            <option value="">All severities</option>
            <option value="Critical">Critical</option>
            <option value="Major">Major</option>
            <option value="Minor">Minor</option>
            <option value="Unavailable">Unavailable</option>
          </select>
        </div>

        <div className="w-full sm:w-auto min-w-[165px]">
          <label htmlFor={reviewId} className="block text-xs font-semibold text-slate-300 mb-1.5">
            QA Review Status
          </label>
          <select
            id={reviewId}
            value={filters.qa_review_status}
            onChange={(e) => onFilterChange({ qa_review_status: e.target.value, offset: 0 }, true)}
            className="ql-input"
          >
            <option value="">All review states</option>
            <option value="pending_qa_review">Pending QA Review</option>
            <option value="qa_reviewed">QA Reviewed</option>
            <option value="qa_overridden">QA Overridden</option>
          </select>
        </div>

        <div className="w-full sm:w-auto min-w-[130px]">
          <label htmlFor={statusId} className="block text-xs font-semibold text-slate-300 mb-1.5">
            Record Status
          </label>
          <select
            id={statusId}
            value={filters.status}
            onChange={(e) => onFilterChange({ status: e.target.value, offset: 0 }, true)}
            className="ql-input"
          >
            <option value="">All statuses</option>
            <option value="saved">Saved</option>
            <option value="draft">Draft</option>
          </select>
        </div>

        <div className="w-full sm:w-auto min-w-[175px]">
          <label htmlFor={scopeId} className="block text-xs font-semibold text-slate-300 mb-1.5">
            Dataset Scope
          </label>
          <select
            id={scopeId}
            value={filters.syntheticScope}
            onChange={(e) => onFilterChange({ syntheticScope: e.target.value, offset: 0 }, true)}
            className="ql-input"
          >
            <option value="all">All (Real + Synthetic)</option>
            <option value="real_only">Real Records Only</option>
            <option value="synthetic_only">Synthetic Demo Only</option>
          </select>
        </div>

        <div className="w-28">
          <label htmlFor={limitId} className="block text-xs font-semibold text-slate-300 mb-1.5">
            Page Size
          </label>
          <select
            id={limitId}
            value={filters.limit}
            onChange={(e) => onFilterChange({ limit: Number(e.target.value), offset: 0 }, true)}
            className="ql-input"
          >
            <option value={25}>25</option>
            <option value={50}>50</option>
            <option value={100}>100</option>
          </select>
        </div>

        <div className="flex items-center gap-2 pt-1 sm:pt-0">
          <button
            type="submit"
            disabled={disabled}
            className="ql-btn-primary px-4 py-2 text-sm"
          >
            <Filter className="w-4 h-4" aria-hidden="true" />
            <span>Apply</span>
          </button>
          <button
            type="button"
            disabled={disabled}
            onClick={onReset}
            className="ql-btn-secondary px-3 py-2 text-sm"
          >
            <RotateCcw className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Reset</span>
          </button>
        </div>
      </div>
    </form>
  )
}
