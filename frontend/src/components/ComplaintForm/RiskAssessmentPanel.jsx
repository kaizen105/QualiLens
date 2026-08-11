import React from 'react'
import { ShieldAlert } from 'lucide-react'

/**
 * AI Co-Pilot Risk Assessment Panel
 * 
 * Wired version. Receives assessment fields via props from the parent.
 */
export default function RiskAssessmentPanel({ severity, action, rationale }) {
  const getInputStyles = (val) => {
    if (val) {
      return "w-full px-3 py-2 bg-indigo-50/80 border border-indigo-200 rounded-md shadow-sm text-sm text-indigo-900 cursor-default focus:outline-none"
    }
    return "w-full px-3 py-2 bg-white border border-indigo-100 rounded-md shadow-sm text-sm text-gray-400 cursor-not-allowed focus:outline-none"
  }

  return (
    <div className="mt-8 bg-indigo-50/30 border border-indigo-200 rounded-lg p-5">
      <div className="flex items-center gap-2 mb-4">
        <ShieldAlert className="w-5 h-5 text-indigo-600" />
        <h3 className="text-md font-semibold text-indigo-800">
          AI Co-Pilot Risk Assessment
        </h3>
      </div>
      
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {/* Severity (Suggested) */}
        <div>
          <label className="block text-sm font-medium text-indigo-900 mb-1">
            Severity (Suggested)
          </label>
          <input 
            type="text" 
            readOnly
            value={severity || ''}
            placeholder="Awaiting AI assessment..."
            className={getInputStyles(severity)}
          />
        </div>

        {/* Suggested Next Action */}
        <div>
          <label className="block text-sm font-medium text-indigo-900 mb-1">
            Suggested Next Action
          </label>
          <input 
            type="text" 
            readOnly
            value={action || ''}
            placeholder="Awaiting AI assessment..."
            className={getInputStyles(action)}
          />
        </div>

        {/* Initial Risk Assessment / Rationale */}
        <div className="md:col-span-2">
          <label className="block text-sm font-medium text-indigo-900 mb-1">
            Initial Risk Assessment
          </label>
          <textarea 
            readOnly
            value={rationale || ''}
            rows={3}
            placeholder="Awaiting AI assessment..."
            className={`${getInputStyles(rationale)} resize-none`}
          />
        </div>
      </div>
    </div>
  )
}
