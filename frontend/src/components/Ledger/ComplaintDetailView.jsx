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
      <div className="ql-panel p-8 text-center text-sm text-slate-400 animate-pulse">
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
          className="ql-btn-secondary px-3 py-1.5 text-sm"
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
          className="ql-btn-secondary px-3.5 py-2 text-sm"
        >
          <ArrowLeft className="w-4 h-4" aria-hidden="true" />
          <span>Back to Ledger</span>
        </button>

        {onFindSimilar && (
          <button
            type="button"
            onClick={() => onFindSimilar(complaint)}
            className="ql-btn-indigo-subtle px-4 py-2 text-sm"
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
          className="rounded-lg border border-amber-500/45 bg-amber-950/40 p-4 text-sm text-amber-100 flex items-start gap-3"
        >
          <FlaskConical className="w-5 h-5 text-amber-400 shrink-0 mt-0.5" aria-hidden="true" />
          <div>
            <p className="font-semibold text-amber-200">
              Synthetic Benchmark Record ({complaint.synthetic_record_id || 'Synthetic ID'})
            </p>
            <p className="text-xs text-amber-200/85 mt-1 leading-relaxed">
              This record belongs to the Phase 5 synthetic dataset for retrieval and pipeline validation. It must not be treated as a real patient or production lot complaint.
            </p>
          </div>
        </div>
      )}

      {/* Header & Record Card */}
      <div className="ql-panel p-5 space-y-5">
        <div className="flex flex-wrap items-start justify-between gap-3 border-b border-[var(--ql-border-subtle)] pb-4">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2.5 mb-1.5">
              <h2 className="text-xl font-bold text-slate-50 tracking-tight">
                {complaint.product_name || 'Unnamed Product'}
              </h2>
              <SyntheticBadge
                isSynthetic={complaint.is_synthetic}
                syntheticRecordId={complaint.synthetic_record_id}
              />
            </div>
            <p className="text-xs text-slate-400 font-mono break-all">ID: {complaint.id}</p>
            {complaint.dedup_hash && (
              <p className="text-[11px] text-slate-500 font-mono mt-0.5">
                Dedup SHA-256: {complaint.dedup_hash.slice(0, 16)}…
              </p>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <SeverityBadge severity={complaint.effective_severity} prefix="Effective" />
            <ReviewStatusBadge status={complaint.qa_review_status} />
            <span className="px-2.5 py-0.5 rounded-full text-xs font-mono font-medium bg-[#172033] text-slate-300 border border-[var(--ql-border-subtle)] uppercase">
              {complaint.status}
            </span>
          </div>
        </div>

        {/* Non-Persisted Session Provenance Disclosure */}
        <div className="rounded-lg bg-[#172033]/85 border border-[var(--ql-border-subtle)] px-3.5 py-2.5 text-xs text-slate-300 flex items-start gap-2.5 leading-relaxed">
          <Info className="w-4 h-4 text-indigo-300 shrink-0 mt-0.5" aria-hidden="true" />
          <span>
            <strong className="text-slate-100">Provenance Scope Notice:</strong> Field-level extraction evidence quotes, unverified candidates, model interpretations, and extraction warnings from the AI Copilot session are{' '}
            <strong className="text-slate-100">not persisted</strong> in the QMS database. This detail view shows persisted record fields,{' '}
            <code className="font-mono text-indigo-300 bg-[#0B1120] px-1 py-0.5 rounded border border-[#263449]">completeness_check</code>,{' '}
            <code className="font-mono text-indigo-300 bg-[#0B1120] px-1 py-0.5 rounded border border-[#263449]">date_warnings</code>,{' '}
            <code className="font-mono text-indigo-300 bg-[#0B1120] px-1 py-0.5 rounded border border-[#263449]">qa_assessment</code>, human QA review fields, and audit logs.
          </span>
        </div>

        {complaint.completeness_check && <CompletenessBanner check={complaint.completeness_check} />}

        {dateWarningEntries.length > 0 && (
          <div className="rounded-lg bg-amber-950/40 border border-amber-500/40 p-3.5 text-xs text-amber-200 space-y-1.5">
            <div className="font-semibold flex items-center gap-1.5 text-amber-200">
              <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0" aria-hidden="true" />
              <span>Date Normalization Warnings (Original Text Preserved)</span>
            </div>
            <ul className="list-disc pl-5 space-y-0.5">
              {dateWarningEntries.map(([field, msg]) => (
                <li key={field}>
                  <span className="font-mono font-semibold text-amber-100">{field}: </span>
                  {msg}
                </li>
              ))}
            </ul>
          </div>
        )}

        {/* Structured Persisted Fields */}
        <dl className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 text-sm">
          <div className="ql-well px-3.5 py-2.5">
            <dt className="text-[11px] font-semibold text-slate-400 uppercase tracking-wide">
              Product Strength / Grade
            </dt>
            <dd className="text-slate-100 mt-1">{complaint.product_strength_grade || '—'}</dd>
          </div>
          <div className="ql-well px-3.5 py-2.5">
            <dt className="text-[11px] font-semibold text-slate-400 uppercase tracking-wide">
              Batch / Lot Number
            </dt>
            <dd className="text-slate-100 font-mono mt-1">{complaint.batch_lot_number || '—'}</dd>
          </div>
          <div className="ql-well px-3.5 py-2.5">
            <dt className="text-[11px] font-semibold text-slate-400 uppercase tracking-wide">
              Affected Quantity
            </dt>
            <dd className="text-slate-100 mt-1">
              {complaint.quantity_affected != null
                ? `${complaint.quantity_affected} ${complaint.quantity_unit || ''}`.trim()
                : '—'}
            </dd>
          </div>
          <div className="ql-well px-3.5 py-2.5">
            <dt className="text-[11px] font-semibold text-slate-400 uppercase tracking-wide">
              Customer Name
            </dt>
            <dd className="text-slate-100 mt-1">{complaint.customer_name || '—'}</dd>
          </div>
          <div className="ql-well px-3.5 py-2.5">
            <dt className="text-[11px] font-semibold text-slate-400 uppercase tracking-wide">
              Complaint Source
            </dt>
            <dd className="text-slate-100 mt-1">{complaint.complaint_source || '—'}</dd>
          </div>
          <div className="ql-well px-3.5 py-2.5">
            <dt className="text-[11px] font-semibold text-slate-400 uppercase tracking-wide">
              Complaint Category / Type
            </dt>
            <dd className="text-slate-100 mt-1">{complaint.complaint_type || '—'}</dd>
          </div>
          <div className="ql-well px-3.5 py-2.5">
            <dt className="text-[11px] font-semibold text-slate-400 uppercase tracking-wide">
              Manufacturing Date
            </dt>
            <dd className="text-slate-100 font-mono mt-1">{complaint.manufacturing_date || '—'}</dd>
          </div>
          <div className="ql-well px-3.5 py-2.5">
            <dt className="text-[11px] font-semibold text-slate-400 uppercase tracking-wide">
              Expiry Date
            </dt>
            <dd className="text-slate-100 font-mono mt-1">{complaint.expiry_date || '—'}</dd>
          </div>
          <div className="ql-well px-3.5 py-2.5">
            <dt className="text-[11px] font-semibold text-slate-400 uppercase tracking-wide">
              Complaint Date
            </dt>
            <dd className="text-slate-100 font-mono mt-1">{complaint.complaint_date || '—'}</dd>
          </div>
        </dl>

        <div>
          <h3 className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider mb-1.5">
            Complaint Description
          </h3>
          <div className="p-3.5 bg-[#0B1120] border border-[var(--ql-border-subtle)] rounded-lg text-sm text-slate-200 whitespace-pre-wrap leading-relaxed">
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
