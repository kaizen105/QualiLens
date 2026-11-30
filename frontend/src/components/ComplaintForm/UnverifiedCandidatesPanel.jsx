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
      className="rounded-lg border border-amber-500/45 bg-amber-950/35 p-4 space-y-3"
    >
      <div className="flex items-start gap-2.5">
        <ShieldAlert className="w-5 h-5 text-amber-400 shrink-0 mt-0.5" aria-hidden="true" />
        <div>
          <h3 className="text-sm font-semibold text-amber-200">
            Quarantined Candidates &amp; Extraction Warnings
          </h3>
          <p className="text-xs text-amber-200/80 mt-0.5 leading-relaxed">
            Candidates below lacked a verbatim quote match in the source text and were withheld from verified fields. Verify manually before committing.
          </p>
        </div>
      </div>

      {warningList.length > 0 && (
        <ul className="space-y-1.5 text-xs text-amber-100 bg-[#0D1424] border border-amber-500/30 rounded-md p-3">
          {warningList.map((w, idx) => (
            <li key={`${idx}-${String(w).slice(0, 24)}`} className="flex items-start gap-2">
              <AlertTriangle className="w-3.5 h-3.5 text-amber-400 shrink-0 mt-0.5" aria-hidden="true" />
              <span className="leading-relaxed">{w}</span>
            </li>
          ))}
        </ul>
      )}

      {candidateEntries.length > 0 && (
        <div className="space-y-2">
          {candidateEntries.map(([field, entry]) => (
            <div
              key={field}
              className="rounded-md border border-amber-500/35 bg-[#111827] p-3 text-xs space-y-1.5"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-mono font-semibold text-slate-100">{field}</span>
                <span className="px-2 py-0.5 rounded bg-amber-950/70 text-amber-300 border border-amber-500/35 font-medium">
                  {entry?.reason || 'unverified'}
                  {entry?.page_number != null ? ` · Page ${entry.page_number}` : ''}
                </span>
              </div>
              <p className="text-slate-200">
                <span className="font-medium text-slate-400">Withheld candidate value: </span>
                <span className="font-semibold text-amber-200">{String(entry?.candidate_value ?? '—')}</span>
              </p>
              {entry?.evidence_quote && (
                <p className="text-slate-400 italic">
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
