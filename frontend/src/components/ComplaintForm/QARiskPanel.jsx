import React, { useState } from 'react'
import { ChevronDown, ChevronUp, Info, Scale, ShieldAlert } from 'lucide-react'
import { ReviewStatusBadge, SeverityBadge } from '../shared/SeverityBadge'

export default function QARiskPanel({
  mode = 'draft', // 'draft' | 'saved'
  riskSeverity,
  recommendedAction,
  riskRationale,
  qaAssessment = null,
  qaReviewStatus = 'pending_qa_review',
  qaReviewerSeverity = null,
  qaOverrideReason = null,
  effectiveSeverity = null,
  modelInterpretations = null,
}) {
  const [showRefs, setShowRefs] = useState(false)

  const resolvedEffective = effectiveSeverity ?? (qaReviewerSeverity || riskSeverity || null)
  const isOverridden = Boolean(qaReviewerSeverity)
  const flags = qaAssessment?.flags || {}
  const contributingFactors = Array.isArray(qaAssessment?.contributing_factors)
    ? qaAssessment.contributing_factors
    : []
  const missingImpacts = Array.isArray(qaAssessment?.missing_data_impacts)
    ? qaAssessment.missing_data_impacts
    : []
  const regulatoryRefs = Array.isArray(qaAssessment?.regulatory_references)
    ? qaAssessment.regulatory_references
    : []

  const activeFlagLabels = [
    flags.qc_review_required && 'QC Unit Review Required',
    flags.potential_far_evaluation_needed && 'Potential FAR Evaluation (21 CFR 314.81)',
    flags.pv_safety_review_needed && 'Pharmacovigilance Safety Review',
    flags.manual_verification_required && 'Manual Verification Required',
  ].filter(Boolean)

  return (
    <section
      aria-label="QA Risk Assessment Breakdown"
      className="mt-6 bg-indigo-50/30 border border-indigo-200 rounded-lg p-5 space-y-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <ShieldAlert className="w-5 h-5 text-indigo-700" aria-hidden="true" />
          <h3 className="text-base font-semibold text-indigo-950">
            Preliminary QA Risk Assessment &amp; Authoritative Severity
          </h3>
        </div>
        {qaAssessment?.rubric_version && (
          <span className="text-xs font-mono px-2 py-0.5 rounded bg-white border border-indigo-200 text-indigo-800">
            Rubric v{qaAssessment.rubric_version}
          </span>
        )}
      </div>

      {/* Three-way clear separation: Effective vs Preliminary vs Human Review */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        <div className="bg-white border border-gray-200 rounded-md p-3">
          <div className="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1.5">
            Effective Severity
          </div>
          <SeverityBadge severity={resolvedEffective} />
          <p className="text-[11px] text-gray-600 mt-1.5">
            {isOverridden
              ? 'Authoritative: Human QA Override'
              : resolvedEffective
                ? 'Authoritative: Preliminary Rubric Tier'
                : 'Awaiting assessment'}
          </p>
        </div>

        <div className="bg-white border border-indigo-200 rounded-md p-3">
          <div className="text-xs font-semibold text-indigo-700 uppercase tracking-wide mb-1.5">
            AI / Deterministic Preliminary
          </div>
          <SeverityBadge severity={riskSeverity} />
          <p className="text-[11px] text-gray-600 mt-1.5">
            Preserved preliminary rubric output
            {qaAssessment?.uncertainty_level ? ` · Uncertainty: ${qaAssessment.uncertainty_level}` : ''}
          </p>
        </div>

        <div className="bg-white border border-gray-200 rounded-md p-3">
          <div className="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1.5">
            Human QA Review
          </div>
          <div className="flex flex-wrap items-center gap-1.5">
            <ReviewStatusBadge status={qaReviewStatus} />
            {qaReviewerSeverity && <SeverityBadge severity={qaReviewerSeverity} prefix="Override" />}
          </div>
          {mode === 'draft' && (
            <p className="text-[11px] text-gray-500 mt-1.5">
              Human QA review &amp; overrides are performed after committing to the QMS Ledger.
            </p>
          )}
          {qaOverrideReason && (
            <p className="text-xs text-gray-800 mt-1.5 bg-indigo-50/60 border border-indigo-100 rounded px-2 py-1">
              <span className="font-semibold">Reason: </span>
              {qaOverrideReason}
            </p>
          )}
        </div>
      </div>

      {/* Category & Signal Source */}
      {(qaAssessment || modelInterpretations?.llm_proposed_category) && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
          {qaAssessment?.category_label && (
            <div className="bg-white border border-indigo-100 rounded p-3">
              <span className="font-semibold text-gray-600">Deterministic Taxonomy Category: </span>
              <span className="text-gray-900 font-medium">{qaAssessment.category_label}</span>
              {qaAssessment.category_code && (
                <span className="ml-1.5 font-mono text-[11px] text-gray-500">
                  ({qaAssessment.category_code})
                </span>
              )}
            </div>
          )}
          <div className="bg-white border border-indigo-100 rounded p-3 space-y-1">
            {qaAssessment?.signal_source && (
              <div>
                <span className="font-semibold text-gray-600">Signal Source: </span>
                <span className="font-mono text-gray-900">{qaAssessment.signal_source}</span>
              </div>
            )}
            {modelInterpretations?.llm_proposed_category?.value && (
              <div>
                <span className="font-semibold text-purple-700">LLM-Proposed Category (Inferred): </span>
                <span className="font-mono text-purple-900">
                  {modelInterpretations.llm_proposed_category.value}
                </span>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Action & Rationale */}
      <div className="grid grid-cols-1 gap-3">
        <div>
          <label className="block text-xs font-semibold text-indigo-950 uppercase tracking-wide mb-1">
            Preliminary Recommended Action (Decision Support Only)
          </label>
          <div className="px-3 py-2 bg-white border border-indigo-100 rounded-md text-sm text-gray-900">
            {recommendedAction || <span className="text-gray-400">Awaiting AI/rubric assessment...</span>}
          </div>
        </div>
        <div>
          <label className="block text-xs font-semibold text-indigo-950 uppercase tracking-wide mb-1">
            Risk Assessment Rationale
          </label>
          <div className="px-3 py-2 bg-white border border-indigo-100 rounded-md text-sm text-gray-800 whitespace-pre-wrap">
            {riskRationale || <span className="text-gray-400">Awaiting rationale...</span>}
          </div>
        </div>
      </div>

      {/* Deterministic Breakdown & Flags */}
      {activeFlagLabels.length > 0 && (
        <div className="flex flex-wrap gap-1.5" aria-label="Advisory QA Flags">
          {activeFlagLabels.map((lbl) => (
            <span
              key={lbl}
              className="inline-flex items-center px-2.5 py-1 rounded-md text-xs font-medium bg-white border border-indigo-200 text-indigo-900"
            >
              {lbl}
            </span>
          ))}
        </div>
      )}

      {(contributingFactors.length > 0 || missingImpacts.length > 0) && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
          {contributingFactors.length > 0 && (
            <div className="bg-white border border-gray-200 rounded p-3">
              <h4 className="font-semibold text-gray-800 mb-1.5">Contributing Factors</h4>
              <ul className="list-disc pl-4 space-y-1 text-gray-700">
                {contributingFactors.map((item, idx) => (
                  <li key={idx}>{item}</li>
                ))}
              </ul>
            </div>
          )}
          {missingImpacts.length > 0 && (
            <div className="bg-amber-50/70 border border-amber-200 rounded p-3">
              <h4 className="font-semibold text-amber-900 mb-1.5">Missing Data &amp; Uncertainty Impacts</h4>
              <ul className="list-disc pl-4 space-y-1 text-amber-900">
                {missingImpacts.map((item, idx) => (
                  <li key={idx}>{item}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}

      {/* MedDRA & Regulatory Advisory Disclaimer */}
      <div className="bg-white/80 border border-gray-200 rounded p-3 text-xs text-gray-600 space-y-1.5">
        <div className="flex items-start gap-2">
          <Scale className="w-4 h-4 text-gray-500 shrink-0 mt-0.5" aria-hidden="true" />
          <span>
            {qaAssessment?.design_basis ||
              'Preliminary decision support only. Automated severity and taxonomy do not perform batch disposition, close investigations, or replace a validated QMS.'}
          </span>
        </div>
        {qaAssessment?.meddra_coding_note && (
          <div className="flex items-start gap-2 text-gray-500">
            <Info className="w-3.5 h-3.5 shrink-0 mt-0.5" aria-hidden="true" />
            <span>{qaAssessment.meddra_coding_note}</span>
          </div>
        )}
        {regulatoryRefs.length > 0 && (
          <div>
            <button
              type="button"
              onClick={() => setShowRefs((prev) => !prev)}
              aria-expanded={showRefs}
              className="inline-flex items-center gap-1 font-medium text-indigo-700 hover:text-indigo-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 rounded"
            >
              <span>{showRefs ? 'Hide advisory regulatory references' : `Show advisory regulatory references (${regulatoryRefs.length})`}</span>
              {showRefs ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
            </button>
            {showRefs && (
              <ul className="mt-2 space-y-1 border-t border-gray-100 pt-2">
                {regulatoryRefs.map((ref, idx) => (
                  <li key={idx}>
                    <span className="font-semibold text-gray-800">{ref.source}: </span>
                    <span>{ref.topic}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
      </div>
    </section>
  )
}
