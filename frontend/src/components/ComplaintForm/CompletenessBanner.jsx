import React from 'react'
import { AlertCircle, CheckCircle2 } from 'lucide-react'

/**
 * Completeness Checker Banner
 *
 * Wired version. Receives the `completeness_check` object from Redux state.
 */
export default function CompletenessBanner({ check }) {
  if (!check) return null

  if (check.is_complete) {
    return (
      <div className="flex items-center gap-2.5 p-3 bg-emerald-950/45 border border-emerald-500/35 text-emerald-200 rounded-lg text-sm">
        <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" aria-hidden="true" />
        <span>{check.note || 'Complaint record is complete and ready for investigation.'}</span>
      </div>
    )
  }

  return (
    <div className="flex flex-col gap-1 p-3.5 bg-amber-950/45 border border-amber-500/40 text-amber-100 rounded-lg text-sm">
      <div className="flex items-center gap-2 font-semibold text-amber-200">
        <AlertCircle className="w-4 h-4 text-amber-400 shrink-0" aria-hidden="true" />
        <span>Incomplete Record</span>
      </div>
      <div className="ml-6 text-amber-200/90 text-xs sm:text-sm space-y-1">
        <p>{check.note}</p>
        {check.missing_fields && check.missing_fields.length > 0 && (
          <p className="font-medium text-amber-300">
            Missing: <span className="font-mono">{check.missing_fields.join(', ')}</span>
          </p>
        )}
      </div>
    </div>
  )
}
