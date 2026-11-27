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
      className="bg-white border border-gray-200 rounded-xl p-5 shadow-sm space-y-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <ShieldCheck className="w-5 h-5 text-indigo-700" aria-hidden="true" />
          <h3 className="text-base font-bold text-gray-900">Human QA Review &amp; Severity Override</h3>
        </div>
        <span className="text-[11px] font-mono text-gray-500">PATCH /qa-review</span>
      </div>

      <div className="rounded-md bg-slate-50 border border-slate-200 px-3 py-2 text-xs text-slate-700 flex items-start gap-2">
        <Info className="w-4 h-4 text-slate-500 shrink-0 mt-0.5" aria-hidden="true" />
        <span>
          Submitting a review preserves the original preliminary AI/deterministic assessment (`risk_severity`:{' '}
          <strong>{complaint?.risk_severity || 'Unset'}</strong>) and writes an audit trail entry recorded under placeholder{' '}
          <code className="font-mono">actor=qa_reviewer_unauthenticated</code>. Not a 21 CFR Part 11 electronic signature.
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
          className="rounded-md bg-emerald-50 border border-emerald-200 px-3 py-2 text-xs font-medium text-emerald-900 flex items-center gap-2"
        >
          <CheckCircle2 className="w-4 h-4 text-emerald-700 shrink-0" aria-hidden="true" />
          <span>QA review decision saved and recorded in the audit timeline.</span>
        </div>
      )}

      <form onSubmit={handleSubmit} className="space-y-4" noValidate>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label htmlFor={statusSelectId} className="block text-sm font-medium text-gray-700 mb-1">
              QA Review Action / Status
            </label>
            <select
              id={statusSelectId}
              value={reviewStatus}
              disabled={isSubmitting}
              onChange={(e) => handleStatusChange(e.target.value)}
              className="w-full px-3 py-2 text-sm border border-gray-300 rounded-md bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
            >
              <option value="pending_qa_review">Pending QA Review</option>
              <option value="qa_reviewed">Confirm Preliminary Tier (QA Reviewed)</option>
              <option value="qa_overridden">Override Severity (QA Overridden)</option>
            </select>
          </div>

          <div>
            <label htmlFor={severitySelectId} className="block text-sm font-medium text-gray-700 mb-1">
              Human Reviewer Override Severity
            </label>
            <select
              id={severitySelectId}
              value={reviewerSeverity}
              disabled={isSubmitting || reviewStatus !== 'qa_overridden'}
              onChange={(e) => handleSeverityChange(e.target.value)}
              className="w-full px-3 py-2 text-sm border border-gray-300 rounded-md bg-white disabled:bg-gray-100 disabled:text-gray-500 focus:outline-none focus:ring-2 focus:ring-indigo-500"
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
            <label htmlFor={reasonId} className="block text-sm font-medium text-gray-700 mb-1">
              Override Reason <span className="text-red-600" aria-hidden="true">*</span>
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
              className={`w-full px-3 py-2 text-sm border rounded-md focus:outline-none focus:ring-2 focus:ring-indigo-500 ${
                clientError ? 'border-red-400 bg-red-50/40' : 'border-gray-300 bg-white'
              }`}
            />
          </div>
        )}

        {clientError && (
          <p id={reasonErrId} role="alert" className="text-xs font-medium text-red-700">
            {clientError}
          </p>
        )}

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={isSubmitting}
            className="px-5 py-2.5 text-sm font-semibold text-white bg-indigo-800 rounded-md hover:bg-indigo-900 disabled:bg-indigo-400 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
          >
            {isSubmitting ? 'Saving QA Review...' : 'Submit QA Review Decision'}
          </button>
        </div>
      </form>
    </section>
  )
}
