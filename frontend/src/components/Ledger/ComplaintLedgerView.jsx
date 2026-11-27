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
        <div className="rounded-lg bg-amber-50/70 border border-amber-200 px-3.5 py-2 text-xs text-amber-900 flex items-center gap-2">
          <FlaskConical className="w-4 h-4 text-amber-700 shrink-0" aria-hidden="true" />
          <span>
            Synthetic demo records are visibly tagged with <strong>SYNTHETIC DEMO</strong> badges. Switch Dataset Scope to &ldquo;Real Records Only&rdquo; to inspect only non-synthetic complaints.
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

      <div className="bg-white border border-gray-200 rounded-xl shadow-sm overflow-hidden">
        <div className="px-4 py-3 border-b border-gray-100 flex flex-wrap items-center justify-between gap-2 text-xs text-gray-600">
          <span>
            Showing <strong>{startIdx}</strong>–<strong>{endIdx}</strong> of{' '}
            <strong>{total.toLocaleString()}</strong> matching complaint(s)
          </span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={!hasPrev || listStatus === 'loading'}
              onClick={() => handleFilterChange({ offset: Math.max(0, filters.offset - filters.limit) }, true)}
              className="inline-flex items-center gap-1 px-2.5 py-1 border border-gray-300 rounded bg-white hover:bg-gray-50 disabled:opacity-40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
            >
              <ChevronLeft className="w-3.5 h-3.5" aria-hidden="true" />
              <span>Previous</span>
            </button>
            <button
              type="button"
              disabled={!hasNext || listStatus === 'loading'}
              onClick={() => handleFilterChange({ offset: filters.offset + filters.limit }, true)}
              className="inline-flex items-center gap-1 px-2.5 py-1 border border-gray-300 rounded bg-white hover:bg-gray-50 disabled:opacity-40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
            >
              <span>Next</span>
              <ChevronRight className="w-3.5 h-3.5" aria-hidden="true" />
            </button>
          </div>
        </div>

        {listStatus === 'loading' && (
          <div className="p-8 text-center text-sm text-gray-500 animate-pulse">
            Querying complaint records...
          </div>
        )}

        {listStatus !== 'loading' && items.length === 0 && (
          <div className="p-8 text-center space-y-3">
            <p className="text-sm font-medium text-gray-700">No complaints match your current filters.</p>
            {filters.syntheticScope === 'real_only' && (
              <button
                type="button"
                onClick={() => handleFilterChange({ syntheticScope: 'all', offset: 0 }, true)}
                className="px-3.5 py-1.5 text-xs font-semibold text-indigo-800 bg-indigo-50 border border-indigo-200 rounded-md hover:bg-indigo-100"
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
                <thead className="bg-gray-50 text-xs text-gray-600 uppercase tracking-wider">
                  <tr>
                    <th className="px-4 py-3 text-left font-semibold">Effective Severity</th>
                    <th className="px-4 py-3 text-left font-semibold">QA Review</th>
                    <th className="px-4 py-3 text-left font-semibold">Product &amp; Batch</th>
                    <th className="px-4 py-3 text-left font-semibold">Category</th>
                    <th className="px-4 py-3 text-left font-semibold">Dataset / Status</th>
                    <th className="px-4 py-3 text-right font-semibold">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-100">
                  {items.map((row) => (
                    <tr key={row.id} className="hover:bg-gray-50/70">
                      <td className="px-4 py-3 whitespace-nowrap">
                        <div className="flex flex-col gap-1 items-start">
                          <SeverityBadge severity={row.effective_severity} />
                          {row.qa_reviewer_severity && row.risk_severity && (
                            <span className="text-[11px] text-gray-500">
                              Prelim: {row.risk_severity}
                            </span>
                          )}
                        </div>
                      </td>
                      <td className="px-4 py-3 whitespace-nowrap">
                        <ReviewStatusBadge status={row.qa_review_status} />
                      </td>
                      <td className="px-4 py-3">
                        <div className="font-medium text-gray-900">{row.product_name || '—'}</div>
                        <div className="text-xs text-gray-500 font-mono">
                          Batch: {row.batch_lot_number || '—'}
                        </div>
                      </td>
                      <td className="px-4 py-3 text-xs text-gray-700 max-w-[240px]">
                        {row.complaint_type || '—'}
                      </td>
                      <td className="px-4 py-3 whitespace-nowrap">
                        <div className="flex flex-col gap-1 items-start">
                          {row.is_synthetic ? (
                            <SyntheticBadge
                              isSynthetic={row.is_synthetic}
                              syntheticRecordId={row.synthetic_record_id}
                            />
                          ) : (
                            <span className="text-xs font-medium text-emerald-700 bg-emerald-50 border border-emerald-200 px-2 py-0.5 rounded">
                              Real Record
                            </span>
                          )}
                          <span className="text-[11px] text-gray-500 uppercase">{row.status}</span>
                        </div>
                      </td>
                      <td className="px-4 py-3 text-right whitespace-nowrap">
                        <button
                          type="button"
                          onClick={() => handleOpenRecord(row.id)}
                          className="inline-flex items-center gap-1 px-3 py-1.5 text-xs font-semibold text-indigo-800 bg-indigo-50 border border-indigo-200 rounded hover:bg-indigo-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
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
            <div className="md:hidden divide-y divide-gray-100">
              {items.map((row) => (
                <div key={row.id} className="p-4 space-y-2.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <SeverityBadge severity={row.effective_severity} prefix="Effective" />
                    <ReviewStatusBadge status={row.qa_review_status} />
                  </div>
                  <div>
                    <div className="font-semibold text-gray-900">{row.product_name || '—'}</div>
                    <div className="text-xs text-gray-500 font-mono">
                      Batch: {row.batch_lot_number || '—'}
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <SyntheticBadge
                      isSynthetic={row.is_synthetic}
                      syntheticRecordId={row.synthetic_record_id}
                    />
                    <button
                      type="button"
                      onClick={() => handleOpenRecord(row.id)}
                      className="inline-flex items-center gap-1 px-3 py-1.5 text-xs font-semibold text-indigo-800 bg-indigo-50 border border-indigo-200 rounded"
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
