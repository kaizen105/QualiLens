import React, { useState } from 'react'
import { useDispatch, useSelector } from 'react-redux'
import { ArrowRight, CheckCircle2, Info } from 'lucide-react'
import FormSection from './FormSection'
import CompletenessBanner from './CompletenessBanner'
import ProvenanceField from './ProvenanceField'
import UnverifiedCandidatesPanel from './UnverifiedCandidatesPanel'
import QARiskPanel from './QARiskPanel'
import AlertBanner from '../shared/AlertBanner'
import {
  clearSaveError,
  resetComplaint,
  saveActiveComplaint,
  setManualField,
} from '../../store/complaintSlice'
import { clearMessages } from '../../store/chatSlice'

export default function ComplaintForm({ onOpenSavedComplaint = null }) {
  const dispatch = useDispatch()
  const draftId = useSelector((state) => state.complaint.id)
  const complaint = useSelector((state) => state.complaint.activeComplaint)
  const provenance = useSelector((state) => state.complaint.provenance)
  const savedRecord = useSelector((state) => state.complaint.savedRecord)
  const status = useSelector((state) => state.complaint.status)
  const saveError = useSelector((state) => state.complaint.saveError)

  const [validationError, setValidationError] = useState(null)

  const handleReset = () => {
    setValidationError(null)
    dispatch(resetComplaint())
    dispatch(clearMessages())
  }

  const handleSave = () => {
    const productOk = Boolean(complaint.product_name && complaint.product_name.trim())
    const descOk = Boolean(complaint.complaint_description && complaint.complaint_description.trim())
    if (!productOk || !descOk) {
      const missing = [
        !productOk && 'Product Name',
        !descOk && 'Complaint Description',
      ].filter(Boolean)
      setValidationError(`Required non-empty field(s) missing: ${missing.join(' and ')}.`)
      return
    }
    setValidationError(null)
    dispatch(saveActiveComplaint())
  }

  const fieldEvidence = provenance?.field_evidence || {}
  const interpretations = provenance?.model_interpretations || {}
  const manualEdits = provenance?.manualEdits || {}
  const dateWarnings = savedRecord?.date_warnings || {}

  const quantityDisplay =
    complaint.quantity_affected != null
      ? `${complaint.quantity_affected} ${complaint.quantity_unit || ''}`.trim()
      : ''

  return (
    <div className="bg-white rounded-xl shadow-sm border border-gray-200 flex flex-col h-full lg:max-h-[calc(100vh-8.5rem)] overflow-hidden">
      {/* Header */}
      <div className="px-6 py-4 border-b border-gray-100 flex flex-wrap items-center justify-between gap-2 shrink-0">
        <div>
          <h2 className="text-lg font-bold text-gray-900">Intake &amp; Evidence Workbench</h2>
          <p className="text-xs text-gray-500">
            Draft ID: <span className="font-mono">{draftId}</span>
          </p>
        </div>
        <span
          className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold ${
            status === 'saved'
              ? 'bg-emerald-50 text-emerald-800 border border-emerald-200'
              : status === 'saving'
                ? 'bg-amber-50 text-amber-800 border border-amber-200'
                : status === 'error'
                  ? 'bg-red-50 text-red-800 border border-red-200'
                  : 'bg-slate-100 text-slate-700 border border-slate-200'
          }`}
        >
          {status === 'saved'
            ? 'Committed to QMS Ledger'
            : status === 'saving'
              ? 'Saving...'
              : status === 'error'
                ? 'Save Failed'
                : 'Draft Session'}
        </span>
      </div>

      {/* Scrollable Body */}
      <div className="px-6 py-5 overflow-y-auto flex-1 space-y-5">
        {/* Session Provenance Limitation Notice */}
        <div className="rounded-md bg-blue-50/70 border border-blue-200 px-3 py-2 text-xs text-blue-900 flex items-start gap-2">
          <Info className="w-4 h-4 text-blue-700 shrink-0 mt-0.5" aria-hidden="true" />
          <span>
            Per-field source quotes, quarantined candidates, and extraction warnings are verified during this intake session. Only complaint fields, completeness, date warnings, and preliminary QA assessment are persisted to the database on save.
          </span>
        </div>

        {complaint.completeness_check && <CompletenessBanner check={complaint.completeness_check} />}

        <UnverifiedCandidatesPanel
          unverifiedCandidates={provenance?.unverified_candidates}
          warnings={provenance?.warnings}
        />

        {validationError && (
          <AlertBanner
            variant="warning"
            code="REQUIRED_FIELDS"
            title="Cannot commit incomplete draft"
            message={validationError}
            onDismiss={() => setValidationError(null)}
          />
        )}

        {saveError && (
          <AlertBanner
            variant="error"
            code={saveError.code}
            title="Failed to commit complaint"
            message={saveError.message}
            retryable={saveError.retryable}
            onRetry={handleSave}
            actionLabel={saveError.existingComplaintId && onOpenSavedComplaint ? 'Inspect Existing Record' : null}
            onAction={
              saveError.existingComplaintId && onOpenSavedComplaint
                ? () => onOpenSavedComplaint(saveError.existingComplaintId)
                : null
            }
            onDismiss={() => dispatch(clearSaveError())}
          />
        )}

        {status === 'saved' && savedRecord && (
          <div className="rounded-lg bg-emerald-50 border border-emerald-200 p-4 text-sm text-emerald-950 space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2 font-semibold">
                <CheckCircle2 className="w-5 h-5 text-emerald-700" aria-hidden="true" />
                <span>Saved to QMS Ledger ({savedRecord.id})</span>
              </div>
              {onOpenSavedComplaint && (
                <button
                  type="button"
                  onClick={() => onOpenSavedComplaint(savedRecord.id)}
                  className="inline-flex items-center gap-1 px-3 py-1.5 text-xs font-semibold rounded-md bg-emerald-700 text-white hover:bg-emerald-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500"
                >
                  <span>Open in QMS Ledger &amp; QA Review</span>
                  <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                </button>
              )}
            </div>
            {savedRecord.date_warnings && (
              <p className="text-xs text-amber-800 bg-amber-50 border border-amber-200 rounded p-2">
                Preserved date warnings: {JSON.stringify(savedRecord.date_warnings)}
              </p>
            )}
          </div>
        )}

        <FormSection title="1. Origin & Customer Details">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <ProvenanceField
              label="Complaint Source"
              fieldName="complaint_source"
              value={complaint.complaint_source}
              editable={status !== 'saved'}
              onChange={(val) => dispatch(setManualField({ field: 'complaint_source', value: val }))}
              evidence={fieldEvidence.complaint_source}
              isManual={Boolean(manualEdits.complaint_source)}
            />
            <ProvenanceField
              label="Customer Name"
              fieldName="customer_name"
              value={complaint.customer_name}
              editable={status !== 'saved'}
              onChange={(val) => dispatch(setManualField({ field: 'customer_name', value: val }))}
              evidence={fieldEvidence.customer_name}
              isManual={Boolean(manualEdits.customer_name)}
            />
          </div>
        </FormSection>

        <FormSection title="2. Product & Batch Identification">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
            <ProvenanceField
              label="Product Name"
              fieldName="product_name"
              required
              editable={status !== 'saved'}
              value={complaint.product_name}
              onChange={(val) => dispatch(setManualField({ field: 'product_name', value: val }))}
              evidence={fieldEvidence.product_name}
              isManual={Boolean(manualEdits.product_name)}
            />
            <ProvenanceField
              label="Product Strength / Grade"
              fieldName="product_strength_grade"
              value={complaint.product_strength_grade}
              editable={status !== 'saved'}
              onChange={(val) => dispatch(setManualField({ field: 'product_strength_grade', value: val }))}
              evidence={fieldEvidence.product_strength_grade}
              isManual={Boolean(manualEdits.product_strength_grade)}
            />
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
            <ProvenanceField
              label="Batch / Lot Number"
              fieldName="batch_lot_number"
              value={complaint.batch_lot_number}
              editable={status !== 'saved'}
              onChange={(val) => dispatch(setManualField({ field: 'batch_lot_number', value: val }))}
              evidence={fieldEvidence.batch_lot_number}
              isManual={Boolean(manualEdits.batch_lot_number)}
            />
            <ProvenanceField
              label="Affected Quantity"
              fieldName="quantity_affected"
              value={quantityDisplay}
              evidence={fieldEvidence.quantity_affected}
            />
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <ProvenanceField
              label="Manufacturing Date"
              fieldName="manufacturing_date"
              value={complaint.manufacturing_date}
              editable={status !== 'saved'}
              onChange={(val) => dispatch(setManualField({ field: 'manufacturing_date', value: val }))}
              evidence={fieldEvidence.manufacturing_date}
              isManual={Boolean(manualEdits.manufacturing_date)}
              dateWarning={dateWarnings.manufacturing_date}
            />
            <ProvenanceField
              label="Expiry Date"
              fieldName="expiry_date"
              value={complaint.expiry_date}
              editable={status !== 'saved'}
              onChange={(val) => dispatch(setManualField({ field: 'expiry_date', value: val }))}
              evidence={fieldEvidence.expiry_date}
              isManual={Boolean(manualEdits.expiry_date)}
              dateWarning={dateWarnings.expiry_date}
            />
          </div>
        </FormSection>

        <FormSection title="3. Complaint Details">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
            <ProvenanceField
              label="Complaint Type / Category"
              fieldName="complaint_type"
              value={complaint.complaint_type}
              interpretation={interpretations.complaint_type || (complaint.complaint_type ? { source: 'llm_inferred' } : null)}
            />
            <ProvenanceField
              label="Complaint Date"
              fieldName="complaint_date"
              value={complaint.complaint_date}
              editable={status !== 'saved'}
              onChange={(val) => dispatch(setManualField({ field: 'complaint_date', value: val }))}
              evidence={fieldEvidence.complaint_date}
              isManual={Boolean(manualEdits.complaint_date)}
              dateWarning={dateWarnings.complaint_date}
            />
          </div>
          <ProvenanceField
            label="Complaint Description"
            fieldName="complaint_description"
            required
            multiline
            editable={status !== 'saved'}
            value={complaint.complaint_description}
            onChange={(val) => dispatch(setManualField({ field: 'complaint_description', value: val }))}
            evidence={fieldEvidence.complaint_description}
            isManual={Boolean(manualEdits.complaint_description)}
          />
        </FormSection>

        <QARiskPanel
          mode="draft"
          riskSeverity={complaint.risk_severity}
          recommendedAction={complaint.recommended_action}
          riskRationale={complaint.risk_rationale}
          qaAssessment={complaint.qa_assessment}
          modelInterpretations={interpretations}
        />
      </div>

      {/* Action Bar */}
      <div className="px-6 py-3.5 border-t border-gray-100 bg-gray-50 flex flex-wrap justify-between items-center gap-3 shrink-0">
        <button
          onClick={handleReset}
          type="button"
          className="px-4 py-2 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-md hover:bg-gray-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 transition-colors"
        >
          New Draft / Reset
        </button>
        <button
          onClick={handleSave}
          disabled={status === 'saving' || status === 'saved'}
          type="button"
          className="px-5 py-2.5 text-sm font-bold text-white bg-indigo-800 rounded-md hover:bg-indigo-900 disabled:bg-indigo-400 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-offset-2 focus-visible:ring-indigo-500 transition-colors shadow-sm"
        >
          {status === 'saving' ? 'Committing...' : status === 'saved' ? 'Committed' : 'Commit to QMS Ledger'}
        </button>
      </div>
    </div>
  )
}
