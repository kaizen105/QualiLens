import React from 'react'
import { ArrowLeft, AlertTriangle, FlaskConical, Info, Search } from 'lucide-react'
import CompletenessBanner from '../ComplaintForm/CompletenessBanner'
import QARiskPanel from '../ComplaintForm/QARiskPanel'
import QAReviewControlPanel from './QAReviewControlPanel'
import AuditHistoryPanel from './AuditHistoryPanel'
import AlertBanner from '../shared/AlertBanner'
import { ReviewStatusBadge, SeverityBadge, SyntheticBadge } from '../shared/SeverityBadge'

export default function ComplaintDetailView({
  complaint,
  detailStatus,
  detailError,
  auditLogs,
  auditStatus,
  auditError,
  reviewSubmitStatus,
  reviewSubmitError,
  onBack,
  onRetryDetail,
  onRetryAudit,
  onSubmitReview,
  onClearReviewState,
  onFindSimilar,
}) {
  if (detailStatus === 'loading') {
    return (
      <div className="bg-white border border-gray-200 rounded-xl p-8 text-center text-sm text-gray-600 animate-pulse">
        Loading persisted QMS complaint record...
      </div>
    )
  }

  if (detailStatus === 'failed' && detailError) {
    return (
      <div className="space-y-4">
        <button
          type="button"
          onClick={onBack}
          className="inline-flex items-center gap-1.5 text-sm font-medium text-indigo-700 hover:text-indigo-900"
        >
          <ArrowLeft className="w-4 h-4" aria-hidden="true" />
          <span>Back to Complaint Ledger</span>
        </button>
        <AlertBanner
          variant="error"
          code={detailError.code}
          title="Unable to load complaint detail"
          message={detailError.message}
          retryable={detailError.retryable}
          onRetry={onRetryDetail}
        />
      </div>
    )
  }

  if (!complaint) return null

  const dateWarningEntries = Object.entries(complaint.date_warnings || {})

  return (
    <div className="space-y-5">
      {/* Top Action Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <button
          type="button"
          onClick={onBack}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-md hover:bg-gray-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
        >
          <ArrowLeft className="w-4 h-4" aria-hidden="true" />
          <span>Back to Ledger</span>
        </button>

        {onFindSimilar && (
          <button
            type="button"
            onClick={() => onFindSimilar(complaint)}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 text-sm font-semibold text-indigo-800 bg-indigo-50 border border-indigo-200 rounded-md hover:bg-indigo-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
          >
            <Search className="w-4 h-4" aria-hidden="true" />
            <span>Find Similar Complaints</span>
          </button>
        )}
      </div>

      {/* Prominent Synthetic Record Banner */}
      {complaint.is_synthetic && (
        <div
          role="note"
          className="rounded-lg border border-amber-300 bg-amber-50 p-4 text-sm text-amber-950 flex items-start gap-3"
        >
          <FlaskConical className="w-5 h-5 text-amber-700 shrink-0 mt-0.5" aria-hidden="true" />
          <div>
            <p className="font-semibold">
              Synthetic Benchmark Record ({complaint.synthetic_record_id || 'Synthetic ID'})
            </p>
            <p className="text-xs text-amber-900 mt-0.5">
              This record belongs to the Phase 5 synthetic dataset for retrieval and pipeline validation. It must not be treated as a real patient or production lot complaint.
            </p>
          </div>
        </div>
      )}

      {/* Header Card */}
      <div className="bg-white border border-gray-200 rounded-xl p-5 shadow-sm space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-3 border-b border-gray-100 pb-4">
          <div>
            <div className="flex flex-wrap items-center gap-2 mb-1">
              <h2 className="text-xl font-bold text-gray-900">
                {complaint.product_name || 'Unnamed Product'}
              </h2>
              <SyntheticBadge
                isSynthetic={complaint.is_synthetic}
                syntheticRecordId={complaint.synthetic_record_id}
              />
            </div>
            <p className="text-xs text-gray-500 font-mono">ID: {complaint.id}</p>
            {complaint.dedup_hash && (
              <p className="text-[11px] text-gray-400 font-mono mt-0.5">
                Dedup SHA-256: {complaint.dedup_hash.slice(0, 16)}…
              </p>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <SeverityBadge severity={complaint.effective_severity} prefix="Effective" />
            <ReviewStatusBadge status={complaint.qa_review_status} />
            <span className="px-2.5 py-0.5 rounded-full text-xs font-medium bg-gray-100 text-gray-700 border border-gray-200 uppercase">
              {complaint.status}
            </span>
          </div>
        </div>

        {/* Non-Persisted Session Provenance Disclosure */}
        <div className="rounded-md bg-slate-50 border border-slate-200 px-3.5 py-2.5 text-xs text-slate-700 flex items-start gap-2">
          <Info className="w-4 h-4 text-slate-500 shrink-0 mt-0.5" aria-hidden="true" />
          <span>
            <strong>Provenance Scope Notice:</strong> Field-level extraction evidence quotes, unverified candidates, model interpretations, and extraction warnings from the AI Copilot session are{' '}
            <strong>not persisted</strong> in the QMS database. This detail view shows persisted record fields,{' '}
            <code className="font-mono">completeness_check</code>, <code className="font-mono">date_warnings</code>,{' '}
            <code className="font-mono">qa_assessment</code>, human QA review fields, and audit logs.
          </span>
        </div>

        {complaint.completeness_check && <CompletenessBanner check={complaint.completeness_check} />}

        {dateWarningEntries.length > 0 && (
          <div className="rounded-md bg-amber-50 border border-amber-200 p-3 text-xs text-amber-900 space-y-1">
            <div className="font-semibold flex items-center gap-1.5">
              <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0" aria-hidden="true" />
              <span>Date Normalization Warnings (Original Text Preserved)</span>
            </div>
            <ul className="list-disc pl-5 space-y-0.5">
              {dateWarningEntries.map(([field, msg]) => (
                <li key={field}>
                  <span className="font-mono font-semibold">{field}: </span>
                  {msg}
                </li>
              ))}
            </ul>
          </div>
        )}

        {/* Structured Persisted Fields */}
        <dl className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 text-sm">
          <div>
            <dt className="text-xs font-medium text-gray-500">Product Strength / Grade</dt>
            <dd className="text-gray-900 mt-0.5">{complaint.product_strength_grade || '—'}</dd>
          </div>
          <div>
            <dt className="text-xs font-medium text-gray-500">Batch / Lot Number</dt>
            <dd className="text-gray-900 font-mono mt-0.5">{complaint.batch_lot_number || '—'}</dd>
          </div>
          <div>
            <dt className="text-xs font-medium text-gray-500">Affected Quantity</dt>
            <dd className="text-gray-900 mt-0.5">
              {complaint.quantity_affected != null
                ? `${complaint.quantity_affected} ${complaint.quantity_unit || ''}`.trim()
                : '—'}
            </dd>
          </div>
          <div>
            <dt className="text-xs font-medium text-gray-500">Customer Name</dt>
            <dd className="text-gray-900 mt-0.5">{complaint.customer_name || '—'}</dd>
          </div>
          <div>
            <dt className="text-xs font-medium text-gray-500">Complaint Source</dt>
            <dd className="text-gray-900 mt-0.5">{complaint.complaint_source || '—'}</dd>
          </div>
          <div>
            <dt className="text-xs font-medium text-gray-500">Complaint Category / Type</dt>
            <dd className="text-gray-900 mt-0.5">{complaint.complaint_type || '—'}</dd>
          </div>
          <div>
            <dt className="text-xs font-medium text-gray-500">Manufacturing Date</dt>
            <dd className="text-gray-900 font-mono mt-0.5">{complaint.manufacturing_date || '—'}</dd>
          </div>
          <div>
            <dt className="text-xs font-medium text-gray-500">Expiry Date</dt>
            <dd className="text-gray-900 font-mono mt-0.5">{complaint.expiry_date || '—'}</dd>
          </div>
          <div>
            <dt className="text-xs font-medium text-gray-500">Complaint Date</dt>
            <dd className="text-gray-900 font-mono mt-0.5">{complaint.complaint_date || '—'}</dd>
          </div>
        </dl>

        <div>
          <h3 className="text-xs font-medium text-gray-500 uppercase tracking-wide mb-1">
            Complaint Description
          </h3>
          <div className="p-3 bg-gray-50 border border-gray-200 rounded-md text-sm text-gray-900 whitespace-pre-wrap">
            {complaint.complaint_description || '—'}
          </div>
        </div>

        <QARiskPanel
          mode="saved"
          riskSeverity={complaint.risk_severity}
          recommendedAction={complaint.recommended_action}
          riskRationale={complaint.risk_rationale}
          qaAssessment={complaint.qa_assessment}
          qaReviewStatus={complaint.qa_review_status}
          qaReviewerSeverity={complaint.qa_reviewer_severity}
          qaOverrideReason={complaint.qa_override_reason}
          effectiveSeverity={complaint.effective_severity}
        />
      </div>

      {/* QA Review Controls */}
      <QAReviewControlPanel
        complaint={complaint}
        submitStatus={reviewSubmitStatus}
        submitError={reviewSubmitError}
        onSubmitReview={onSubmitReview}
        onClearStatus={onClearReviewState}
      />

      {/* Audit History */}
      <AuditHistoryPanel
        logs={auditLogs}
        status={auditStatus}
        error={auditError}
        onRetry={onRetryAudit}
      />
    </div>
  )
}
