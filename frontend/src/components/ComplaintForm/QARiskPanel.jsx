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
      className="bg-[#131C2E] border border-[#2C3C57] rounded-xl p-4 sm:p-5 space-y-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-[var(--ql-border-subtle)]">
        <div className="flex items-center gap-2">
          <ShieldAlert className="w-5 h-5 text-indigo-400 shrink-0" aria-hidden="true" />
          <h3 className="text-sm sm:text-base font-semibold text-slate-100">
            Preliminary QA Risk Assessment &amp; Authoritative Severity
          </h3>
        </div>
        {qaAssessment?.rubric_version && (
          <span className="text-xs font-mono px-2 py-0.5 rounded bg-[#0B1120] border border-[var(--ql-border-subtle)] text-indigo-300">
            Rubric v{qaAssessment.rubric_version}
          </span>
        )}
      </div>

      {/* Three-way clear separation: Effective vs Preliminary vs Human Review */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        <div className="bg-[#0D1424] border border-indigo-400/40 rounded-lg p-3.5">
          <div className="text-[11px] font-semibold text-indigo-300 uppercase tracking-wider mb-2">
            Effective Severity
          </div>
          <SeverityBadge severity={resolvedEffective} />
          <p className="text-xs text-slate-300 mt-2">
            {isOverridden
              ? 'Authoritative: Human QA Override'
              : resolvedEffective
                ? 'Authoritative: Preliminary Rubric Tier'
                : 'Awaiting assessment'}
          </p>
        </div>

        <div className="bg-[#0D1424] border border-[var(--ql-border-subtle)] rounded-lg p-3.5">
          <div className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider mb-2">
            AI / Deterministic Preliminary
          </div>
          <SeverityBadge severity={riskSeverity} />
          <p className="text-xs text-slate-400 mt-2">
            Preserved preliminary rubric output
            {qaAssessment?.uncertainty_level ? ` · Uncertainty: ${qaAssessment.uncertainty_level}` : ''}
          </p>
        </div>

        <div className="bg-[#0D1424] border border-[var(--ql-border-subtle)] rounded-lg p-3.5">
          <div className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider mb-2">
            Human QA Review
          </div>
          <div className="flex flex-wrap items-center gap-1.5">
            <ReviewStatusBadge status={qaReviewStatus} />
            {qaReviewerSeverity && <SeverityBadge severity={qaReviewerSeverity} prefix="Override" />}
          </div>
          {mode === 'draft' && (
            <p className="text-xs text-slate-400 mt-2 leading-relaxed">
              Human QA review &amp; overrides are performed after committing to the QMS Ledger.
            </p>
          )}
          {qaOverrideReason && (
            <p className="text-xs text-indigo-100 mt-2 bg-indigo-950/55 border border-indigo-400/35 rounded px-2.5 py-1.5">
              <span className="font-semibold text-indigo-300">Reason: </span>
              {qaOverrideReason}
            </p>
          )}
        </div>
      </div>

      {/* Category & Signal Source */}
      {(qaAssessment || modelInterpretations?.llm_proposed_category) && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
          {qaAssessment?.category_label && (
            <div className="ql-well px-3.5 py-2.5">
              <span className="font-semibold text-slate-400">Deterministic Taxonomy Category: </span>
              <span className="text-slate-100 font-medium">{qaAssessment.category_label}</span>
              {qaAssessment.category_code && (
                <span className="ml-1.5 font-mono text-[11px] text-slate-400">
                  ({qaAssessment.category_code})
                </span>
              )}
            </div>
          )}
          <div className="ql-well px-3.5 py-2.5 space-y-1">
            {qaAssessment?.signal_source && (
              <div>
                <span className="font-semibold text-slate-400">Signal Source: </span>
                <span className="font-mono text-slate-200">{qaAssessment.signal_source}</span>
              </div>
            )}
            {modelInterpretations?.llm_proposed_category?.value && (
              <div>
                <span className="font-semibold text-violet-300">LLM-Proposed Category (Inferred): </span>
                <span className="font-mono text-violet-200">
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
          <div className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider mb-1.5">
            Preliminary Recommended Action (Decision Support Only)
          </div>
          <div className="px-3.5 py-2.5 bg-[#0B1120] border border-[var(--ql-border-subtle)] rounded-lg text-sm text-slate-100 leading-relaxed">
            {recommendedAction || <span className="text-slate-500">Awaiting AI/rubric assessment...</span>}
          </div>
        </div>
        <div>
          <div className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider mb-1.5">
            Risk Assessment Rationale
          </div>
          <div className="px-3.5 py-2.5 bg-[#0B1120] border border-[var(--ql-border-subtle)] rounded-lg text-sm text-slate-200 whitespace-pre-wrap leading-relaxed">
            {riskRationale || <span className="text-slate-500">Awaiting rationale...</span>}
          </div>
        </div>
      </div>

      {/* Deterministic Breakdown & Flags */}
      {activeFlagLabels.length > 0 && (
        <div className="flex flex-wrap gap-2" aria-label="Advisory QA Flags">
          {activeFlagLabels.map((lbl) => (
            <span
              key={lbl}
              className="inline-flex items-center px-2.5 py-1 rounded-md text-xs font-medium bg-[#172033] border border-indigo-400/35 text-indigo-200"
            >
              {lbl}
            </span>
          ))}
        </div>
      )}

      {(contributingFactors.length > 0 || missingImpacts.length > 0) && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
          {contributingFactors.length > 0 && (
            <div className="ql-well p-3.5">
              <h4 className="font-semibold text-slate-200 mb-2">Contributing Factors</h4>
              <ul className="list-disc pl-4 space-y-1 text-slate-300 leading-relaxed">
                {contributingFactors.map((item, idx) => (
                  <li key={idx}>{item}</li>
                ))}
              </ul>
            </div>
          )}
          {missingImpacts.length > 0 && (
            <div className="bg-amber-950/35 border border-amber-500/35 rounded-lg p-3.5">
              <h4 className="font-semibold text-amber-200 mb-2">Missing Data &amp; Uncertainty Impacts</h4>
              <ul className="list-disc pl-4 space-y-1 text-amber-200/90 leading-relaxed">
                {missingImpacts.map((item, idx) => (
                  <li key={idx}>{item}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}

      {/* MedDRA & Regulatory Advisory Disclaimer */}
      <div className="bg-[#0B1120]/75 border border-[#1E2B40] rounded-lg p-3.5 text-xs text-slate-400 space-y-2">
        <div className="flex items-start gap-2">
          <Scale className="w-4 h-4 text-slate-400 shrink-0 mt-0.5" aria-hidden="true" />
          <span className="leading-relaxed">
            {qaAssessment?.design_basis ||
              'Preliminary decision support only. Automated severity and taxonomy do not perform batch disposition, close investigations, or replace a validated QMS.'}
          </span>
        </div>
        {qaAssessment?.meddra_coding_note && (
          <div className="flex items-start gap-2 text-slate-400">
            <Info className="w-3.5 h-3.5 shrink-0 mt-0.5 text-slate-500" aria-hidden="true" />
            <span className="leading-relaxed">{qaAssessment.meddra_coding_note}</span>
          </div>
        )}
        {regulatoryRefs.length > 0 && (
          <div>
            <button
              type="button"
              onClick={() => setShowRefs((prev) => !prev)}
              aria-expanded={showRefs}
              className="inline-flex items-center gap-1 font-medium text-indigo-300 hover:text-indigo-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#818CF8] rounded px-1 py-0.5"
            >
              <span>
                {showRefs
                  ? 'Hide advisory regulatory references'
                  : `Show advisory regulatory references (${regulatoryRefs.length})`}
              </span>
              {showRefs ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
            </button>
            {showRefs && (
              <ul className="mt-2 space-y-1.5 border-t border-[#1E2B40] pt-2.5 text-slate-300">
                {regulatoryRefs.map((ref, idx) => (
                  <li key={idx}>
                    <span className="font-semibold text-slate-100">{ref.source}: </span>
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
