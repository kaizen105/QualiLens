import React, { useEffect, useId, useState } from 'react'
import { CheckCircle2, Info, ShieldCheck } from 'lucide-react'
import AlertBanner from '../shared/AlertBanner'

export default function QAReviewControlPanel({
  complaint,
  submitStatus,
  submitError,
  onSubmitReview,
  onClearStatus,
}) {
  const statusSelectId = useId()
  const severitySelectId = useId()
  const reasonId = useId()
  const reasonErrId = useId()

  const [reviewStatus, setReviewStatus] = useState(complaint?.qa_review_status || 'pending_qa_review')
  const [reviewerSeverity, setReviewerSeverity] = useState(complaint?.qa_reviewer_severity || '')
  const [overrideReason, setOverrideReason] = useState(complaint?.qa_override_reason || '')
  const [clientError, setClientError] = useState(null)

  useEffect(() => {
    setReviewStatus(complaint?.qa_review_status || 'pending_qa_review')
    setReviewerSeverity(complaint?.qa_reviewer_severity || '')
    setOverrideReason(complaint?.qa_override_reason || '')
    setClientError(null)
  }, [complaint?.id, complaint?.qa_review_status, complaint?.qa_reviewer_severity, complaint?.qa_override_reason])

  const requiresOverride = reviewStatus === 'qa_overridden' || Boolean(reviewerSeverity)

  const handleStatusChange = (nextStatus) => {
    setReviewStatus(nextStatus)
    setClientError(null)
    onClearStatus?.()
    if (nextStatus === 'qa_reviewed' || nextStatus === 'pending_qa_review') {
      setReviewerSeverity('')
    } else if (nextStatus === 'qa_overridden' && !reviewerSeverity) {
      setReviewerSeverity(
        complaint?.risk_severity && ['Minor', 'Major', 'Critical'].includes(complaint.risk_severity)
          ? complaint.risk_severity
          : 'Major'
      )
    }
  }

  const handleSeverityChange = (nextSev) => {
    setReviewerSeverity(nextSev)
    setClientError(null)
    onClearStatus?.()
    if (nextSev) {
      setReviewStatus('qa_overridden')
    }
  }

  const handleSubmit = (e) => {
    e.preventDefault()
    setClientError(null)

    if (requiresOverride) {
      if (!reviewerSeverity) {
        setClientError('Select an override severity (Minor, Major, or Critical).')
        return
      }
      if (!overrideReason || !overrideReason.trim()) {
        setClientError('A non-empty override reason is required whenever reviewer severity is supplied.')
        return
      }
    }

    onSubmitReview({
      complaintId: complaint.id,
      qa_review_status: requiresOverride ? 'qa_overridden' : reviewStatus,
      qa_reviewer_severity: requiresOverride ? reviewerSeverity : null,
      qa_override_reason: requiresOverride ? overrideReason.trim() : null,
    })
  }

  const isSubmitting = submitStatus === 'submitting'

  return (
    <section
      aria-label="Human QA Review Controls"
      className="ql-panel p-5 space-y-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-[var(--ql-border-subtle)]">
        <div className="flex items-center gap-2">
          <ShieldCheck className="w-5 h-5 text-indigo-400 shrink-0" aria-hidden="true" />
          <h3 className="text-base font-bold text-slate-100">Human QA Review &amp; Severity Override</h3>
        </div>
        <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-[#0D1424] border border-[var(--ql-border-subtle)] text-slate-400">
          PATCH /qa-review
        </span>
      </div>

      <div className="rounded-lg bg-[#172033]/80 border border-[var(--ql-border-subtle)] px-3.5 py-2.5 text-xs text-slate-300 flex items-start gap-2.5 leading-relaxed">
        <Info className="w-4 h-4 text-indigo-300 shrink-0 mt-0.5" aria-hidden="true" />
        <span>
          Submitting a review preserves the original preliminary AI/deterministic assessment (
          <code className="font-mono text-indigo-300">risk_severity</code>:{' '}
          <strong className="text-slate-100">{complaint?.risk_severity || 'Unset'}</strong>) and writes an audit trail entry recorded under placeholder{' '}
          <code className="font-mono text-indigo-300">actor=qa_reviewer_unauthenticated</code>. Not a 21 CFR Part 11 electronic signature.
        </span>
      </div>

      {submitError && (
        <AlertBanner
          variant="error"
          code={submitError.code}
          title="QA review update failed"
          message={submitError.message}
          retryable={submitError.retryable}
          onRetry={handleSubmit}
          onDismiss={onClearStatus}
        />
      )}

      {submitStatus === 'succeeded' && (
        <div
          role="status"
          className="rounded-lg bg-emerald-950/50 border border-emerald-500/40 px-3.5 py-2.5 text-xs font-medium text-emerald-200 flex items-center gap-2"
        >
          <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" aria-hidden="true" />
          <span>QA review decision saved and recorded in the audit timeline.</span>
        </div>
      )}

      <form onSubmit={handleSubmit} className="space-y-4" noValidate>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label htmlFor={statusSelectId} className="block text-xs font-semibold text-slate-300 mb-1.5">
              QA Review Action / Status
            </label>
            <select
              id={statusSelectId}
              value={reviewStatus}
              disabled={isSubmitting}
              onChange={(e) => handleStatusChange(e.target.value)}
              className="ql-input"
            >
              <option value="pending_qa_review">Pending QA Review</option>
              <option value="qa_reviewed">Confirm Preliminary Tier (QA Reviewed)</option>
              <option value="qa_overridden">Override Severity (QA Overridden)</option>
            </select>
          </div>

          <div>
            <label htmlFor={severitySelectId} className="block text-xs font-semibold text-slate-300 mb-1.5">
              Human Reviewer Override Severity
            </label>
            <select
              id={severitySelectId}
              value={reviewerSeverity}
              disabled={isSubmitting || reviewStatus !== 'qa_overridden'}
              onChange={(e) => handleSeverityChange(e.target.value)}
              className="ql-input"
            >
              <option value="">None (use preliminary tier)</option>
              <option value="Minor">Minor</option>
              <option value="Major">Major</option>
              <option value="Critical">Critical</option>
            </select>
          </div>
        </div>

        {requiresOverride && (
          <div>
            <label htmlFor={reasonId} className="block text-xs font-semibold text-slate-300 mb-1.5">
              Override Reason <span className="text-red-400" aria-hidden="true">*</span>
            </label>
            <textarea
              id={reasonId}
              rows={3}
              required
              disabled={isSubmitting}
              value={overrideReason}
              aria-invalid={Boolean(clientError)}
              aria-describedby={clientError ? reasonErrId : undefined}
              onChange={(e) => {
                setOverrideReason(e.target.value)
                if (clientError) setClientError(null)
              }}
              placeholder="Document the QA rationale for overriding preliminary severity..."
              className={`ql-input resize-y leading-relaxed ${
                clientError ? 'border-red-500/70 bg-red-950/25 focus:border-red-400' : ''
              }`}
            />
          </div>
        )}

        {clientError && (
          <p id={reasonErrId} role="alert" className="text-xs font-medium text-red-300">
            {clientError}
          </p>
        )}

        <div className="flex justify-end pt-1">
          <button
            type="submit"
            disabled={isSubmitting}
            className="ql-btn-primary px-5 py-2.5 text-sm"
          >
            {isSubmitting ? 'Saving QA Review...' : 'Submit QA Review Decision'}
          </button>
        </div>
      </form>
    </section>
  )
}
