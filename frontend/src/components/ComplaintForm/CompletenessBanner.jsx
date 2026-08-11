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
      <div className="flex items-center gap-2 p-3 mb-6 bg-green-50 border border-green-200 text-green-700 rounded-md text-sm">
        <CheckCircle2 className="w-4 h-4 shrink-0" />
        <span>{check.note || "Complaint record is complete and ready for investigation."}</span>
      </div>
    )
  }

  return (
    <div className="flex flex-col gap-1 p-3 mb-6 bg-amber-50 border border-amber-200 text-amber-800 rounded-md text-sm">
      <div className="flex items-center gap-2 font-medium">
        <AlertCircle className="w-4 h-4 text-amber-600 shrink-0" />
        <span>Incomplete Record</span>
      </div>
      <div className="ml-6 text-amber-700">
        <p>{check.note}</p>
        {check.missing_fields && check.missing_fields.length > 0 && (
          <p className="mt-1 font-medium">Missing: {check.missing_fields.join(', ')}</p>
        )}
      </div>
    </div>
  )
}
