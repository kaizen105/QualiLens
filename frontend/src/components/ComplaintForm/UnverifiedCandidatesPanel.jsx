import React from 'react'
import { AlertTriangle, ShieldAlert } from 'lucide-react'

export default function UnverifiedCandidatesPanel({ unverifiedCandidates, warnings = [] }) {
  const candidateEntries = Object.entries(unverifiedCandidates || {})
  const warningList = Array.isArray(warnings) ? warnings : []

  if (candidateEntries.length === 0 && warningList.length === 0) {
    return null
  }

  return (
    <section
      aria-label="Extraction Warnings and Quarantined Candidates"
      className="mb-6 rounded-lg border border-amber-300 bg-amber-50/70 p-4 space-y-3"
    >
      <div className="flex items-start gap-2">
        <ShieldAlert className="w-5 h-5 text-amber-700 shrink-0 mt-0.5" aria-hidden="true" />
        <div>
          <h3 className="text-sm font-semibold text-amber-900">
            Quarantined Candidates &amp; Extraction Warnings
          </h3>
          <p className="text-xs text-amber-800 mt-0.5">
            Candidates below lacked a verbatim quote match in the source text and were withheld from verified fields. Verify manually before committing.
          </p>
        </div>
      </div>

      {warningList.length > 0 && (
        <ul className="space-y-1 text-xs text-amber-900 bg-white/70 border border-amber-200 rounded p-2.5">
          {warningList.map((w, idx) => (
            <li key={`${idx}-${String(w).slice(0, 24)}`} className="flex items-start gap-1.5">
              <AlertTriangle className="w-3.5 h-3.5 text-amber-600 shrink-0 mt-0.5" aria-hidden="true" />
              <span>{w}</span>
            </li>
          ))}
        </ul>
      )}

      {candidateEntries.length > 0 && (
        <div className="space-y-2">
          {candidateEntries.map(([field, entry]) => (
            <div
              key={field}
              className="rounded border border-amber-200 bg-white p-2.5 text-xs space-y-1"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-mono font-semibold text-gray-900">{field}</span>
                <span className="px-2 py-0.5 rounded bg-amber-100 text-amber-900 font-medium">
                  {entry?.reason || 'unverified'}
                  {entry?.page_number != null ? ` · Page ${entry.page_number}` : ''}
                </span>
              </div>
              <p className="text-gray-800">
                <span className="font-medium text-gray-600">Withheld candidate value: </span>
                <span className="font-medium">{String(entry?.candidate_value ?? '—')}</span>
              </p>
              {entry?.evidence_quote && (
                <p className="text-gray-600 italic">
                  Unmatched quote: &ldquo;{entry.evidence_quote}&rdquo;
                </p>
              )}
            </div>
          ))}
        </div>
      )}
    </section>
  )
}
