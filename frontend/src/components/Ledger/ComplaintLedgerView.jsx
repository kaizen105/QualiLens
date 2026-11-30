import React, { useEffect } from 'react'
import { useDispatch, useSelector } from 'react-redux'
import { ChevronLeft, ChevronRight, ExternalLink, FlaskConical } from 'lucide-react'
import LedgerFiltersBar from './LedgerFiltersBar'
import ComplaintDetailView from './ComplaintDetailView'
import AlertBanner from '../shared/AlertBanner'
import { ReviewStatusBadge, SeverityBadge, SyntheticBadge } from '../shared/SeverityBadge'
import {
  clearReviewSubmitState,
  fetchComplaintAuditLogs,
  fetchComplaintDetail,
  fetchComplaints,
  resetLedgerFilters,
  selectComplaintId,
  setLedgerFilters,
  submitQaReview,
} from '../../store/ledgerSlice'

export default function ComplaintLedgerView({ onOpenComplaintHash, onFindSimilar }) {
  const dispatch = useDispatch()
  const {
    items,
    total,
    filters,
    listStatus,
    listError,
    selectedComplaintId,
    selectedComplaint,
    detailStatus,
    detailError,
    auditLogs,
    auditStatus,
    auditError,
    reviewSubmitStatus,
    reviewSubmitError,
  } = useSelector((state) => state.ledger)

  useEffect(() => {
    if (listStatus === 'idle') {
      dispatch(fetchComplaints())
    }
  }, [dispatch, listStatus])

  const handleFilterChange = (patch, fetchImmediately = false) => {
    dispatch(setLedgerFilters(patch))
    if (fetchImmediately) {
      dispatch(fetchComplaints({ ...filters, ...patch }))
    }
  }

  const handleResetFilters = () => {
    dispatch(resetLedgerFilters())
    dispatch(
      fetchComplaints({
        limit: 25,
        offset: 0,
        q: '',
        status: '',
        severity: '',
        qa_review_status: '',
        syntheticScope: 'all',
      })
    )
  }

  const handleOpenRecord = (id) => {
    dispatch(fetchComplaintDetail(id))
    dispatch(fetchComplaintAuditLogs(id))
    onOpenComplaintHash?.(id)
  }

  const handleBackToList = () => {
    dispatch(selectComplaintId(null))
    onOpenComplaintHash?.(null)
  }

  if (selectedComplaintId) {
    return (
      <ComplaintDetailView
        complaint={selectedComplaint}
        detailStatus={detailStatus}
        detailError={detailError}
        auditLogs={auditLogs}
        auditStatus={auditStatus}
        auditError={auditError}
        reviewSubmitStatus={reviewSubmitStatus}
        reviewSubmitError={reviewSubmitError}
        onBack={handleBackToList}
        onRetryDetail={() => dispatch(fetchComplaintDetail(selectedComplaintId))}
        onRetryAudit={() => dispatch(fetchComplaintAuditLogs(selectedComplaintId))}
        onSubmitReview={(payload) => dispatch(submitQaReview(payload))}
        onClearReviewState={() => dispatch(clearReviewSubmitState())}
        onFindSimilar={onFindSimilar}
      />
    )
  }

  const startIdx = total === 0 ? 0 : filters.offset + 1
  const endIdx = Math.min(total, filters.offset + items.length)
  const hasPrev = filters.offset > 0
  const hasNext = filters.offset + filters.limit < total

  return (
    <div className="space-y-4">
      <LedgerFiltersBar
        filters={filters}
        disabled={listStatus === 'loading'}
        onFilterChange={handleFilterChange}
        onSearchSubmit={() => {
          dispatch(setLedgerFilters({ offset: 0 }))
          dispatch(fetchComplaints({ ...filters, offset: 0 }))
        }}
        onReset={handleResetFilters}
      />

      {filters.syntheticScope !== 'real_only' && (
        <div className="rounded-lg bg-amber-950/35 border border-amber-500/35 px-3.5 py-2.5 text-xs text-amber-200 flex items-center gap-2.5">
          <FlaskConical className="w-4 h-4 text-amber-400 shrink-0" aria-hidden="true" />
          <span>
            Synthetic demo records are visibly tagged with <strong className="text-amber-100">SYNTHETIC DEMO</strong> badges. Switch Dataset Scope to &ldquo;Real Records Only&rdquo; to inspect only non-synthetic complaints.
          </span>
        </div>
      )}

      {listStatus === 'failed' && listError && (
        <AlertBanner
          variant="error"
          code={listError.code}
          title="Unable to load QMS Complaint Ledger"
          message={listError.message}
          retryable={listError.retryable}
          onRetry={() => dispatch(fetchComplaints())}
        />
      )}

      <div className="ql-panel overflow-hidden">
        <div className="px-4 py-3 bg-[#141D2F] border-b border-[var(--ql-border-subtle)] flex flex-wrap items-center justify-between gap-2 text-xs text-slate-300">
          <span>
            Showing <strong className="text-slate-100">{startIdx}</strong>–
            <strong className="text-slate-100">{endIdx}</strong> of{' '}
            <strong className="text-slate-100">{total.toLocaleString()}</strong> matching complaint(s)
          </span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={!hasPrev || listStatus === 'loading'}
              onClick={() => handleFilterChange({ offset: Math.max(0, filters.offset - filters.limit) }, true)}
              className="ql-btn-secondary px-2.5 py-1 text-xs"
            >
              <ChevronLeft className="w-3.5 h-3.5" aria-hidden="true" />
              <span>Previous</span>
            </button>
            <button
              type="button"
              disabled={!hasNext || listStatus === 'loading'}
              onClick={() => handleFilterChange({ offset: filters.offset + filters.limit }, true)}
              className="ql-btn-secondary px-2.5 py-1 text-xs"
            >
              <span>Next</span>
              <ChevronRight className="w-3.5 h-3.5" aria-hidden="true" />
            </button>
          </div>
        </div>

        {listStatus === 'loading' && (
          <div className="p-8 text-center text-sm text-slate-400 animate-pulse">
            Querying complaint records...
          </div>
        )}

        {listStatus !== 'loading' && items.length === 0 && (
          <div className="p-8 text-center space-y-3">
            <p className="text-sm font-medium text-slate-300">No complaints match your current filters.</p>
            {filters.syntheticScope === 'real_only' && (
              <button
                type="button"
                onClick={() => handleFilterChange({ syntheticScope: 'all', offset: 0 }, true)}
                className="ql-btn-indigo-subtle px-3.5 py-1.5 text-xs"
              >
                Include Synthetic Demo Records
              </button>
            )}
          </div>
        )}

        {listStatus !== 'loading' && items.length > 0 && (
          <>
            {/* Desktop Table */}
            <div className="hidden md:block overflow-x-auto">
              <table className="min-w-full text-sm border-collapse">
                <thead className="bg-[#172033] text-[11px] text-slate-300 uppercase tracking-wider border-b border-[var(--ql-border-subtle)]">
                  <tr>
                    <th className="px-4 py-3 text-left font-semibold">Effective Severity</th>
                    <th className="px-4 py-3 text-left font-semibold">QA Review</th>
                    <th className="px-4 py-3 text-left font-semibold">Product &amp; Batch</th>
                    <th className="px-4 py-3 text-left font-semibold">Category</th>
                    <th className="px-4 py-3 text-left font-semibold">Dataset / Status</th>
                    <th className="px-4 py-3 text-right font-semibold">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#1E2B40]">
                  {items.map((row) => (
                    <tr key={row.id} className="hover:bg-[#172033]/75 transition-colors">
                      <td className="px-4 py-3.5 whitespace-nowrap">
                        <div className="flex flex-col gap-1 items-start">
                          <SeverityBadge severity={row.effective_severity} />
                          {row.qa_reviewer_severity && row.risk_severity && (
                            <span className="text-[11px] text-slate-400">
                              Prelim: {row.risk_severity}
                            </span>
                          )}
                        </div>
                      </td>
                      <td className="px-4 py-3.5 whitespace-nowrap">
                        <ReviewStatusBadge status={row.qa_review_status} />
                      </td>
                      <td className="px-4 py-3.5">
                        <div className="font-semibold text-slate-100">{row.product_name || '—'}</div>
                        <div className="text-xs text-slate-400 font-mono mt-0.5">
                          Batch: {row.batch_lot_number || '—'}
                        </div>
                      </td>
                      <td className="px-4 py-3.5 text-xs text-slate-300 max-w-[240px] leading-relaxed">
                        {row.complaint_type || '—'}
                      </td>
                      <td className="px-4 py-3.5 whitespace-nowrap">
                        <div className="flex flex-col gap-1.5 items-start">
                          {row.is_synthetic ? (
                            <SyntheticBadge
                              isSynthetic={row.is_synthetic}
                              syntheticRecordId={row.synthetic_record_id}
                            />
                          ) : (
                            <span className="text-[11px] font-medium text-emerald-300 bg-emerald-950/55 border border-emerald-500/35 px-2 py-0.5 rounded-md">
                              Real Record
                            </span>
                          )}
                          <span className="text-[11px] font-mono text-slate-400 uppercase">{row.status}</span>
                        </div>
                      </td>
                      <td className="px-4 py-3.5 text-right whitespace-nowrap">
                        <button
                          type="button"
                          onClick={() => handleOpenRecord(row.id)}
                          className="ql-btn-indigo-subtle px-3 py-1.5 text-xs"
                        >
                          <span>Inspect / Review</span>
                          <ExternalLink className="w-3.5 h-3.5" aria-hidden="true" />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* Mobile Cards */}
            <div className="md:hidden divide-y divide-[#1E2B40]">
              {items.map((row) => (
                <div key={row.id} className="p-4 space-y-2.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <SeverityBadge severity={row.effective_severity} prefix="Effective" />
                    <ReviewStatusBadge status={row.qa_review_status} />
                  </div>
                  <div>
                    <div className="font-semibold text-slate-100">{row.product_name || '—'}</div>
                    <div className="text-xs text-slate-400 font-mono mt-0.5">
                      Batch: {row.batch_lot_number || '—'}
                    </div>
                  </div>
                  {row.complaint_type && (
                    <div className="text-xs text-slate-300">{row.complaint_type}</div>
                  )}
                  <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                    {row.is_synthetic ? (
                      <SyntheticBadge
                        isSynthetic={row.is_synthetic}
                        syntheticRecordId={row.synthetic_record_id}
                      />
                    ) : (
                      <span className="text-[11px] font-medium text-emerald-300 bg-emerald-950/55 border border-emerald-500/35 px-2 py-0.5 rounded-md">
                        Real Record
                      </span>
                    )}
                    <button
                      type="button"
                      onClick={() => handleOpenRecord(row.id)}
                      className="ql-btn-indigo-subtle px-3 py-1.5 text-xs"
                    >
                      <span>Inspect / Review</span>
                      <ExternalLink className="w-3.5 h-3.5" aria-hidden="true" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </>
        )}
      </div>
    </div>
  )
}
