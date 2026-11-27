import React from 'react'
import { History } from 'lucide-react'
import AlertBanner from '../shared/AlertBanner'

export default function AuditHistoryPanel({ logs, status, error, onRetry }) {
  return (
    <section
      aria-label="Complaint Audit History"
      className="bg-white border border-gray-200 rounded-xl p-5 shadow-sm space-y-3"
    >
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <History className="w-5 h-5 text-gray-600" aria-hidden="true" />
          <h3 className="text-base font-bold text-gray-900">Record Audit History</h3>
        </div>
        <span className="text-xs text-gray-500">{logs.length} event(s)</span>
      </div>

      {status === 'loading' && (
        <p className="text-sm text-gray-500 animate-pulse">Loading audit timeline...</p>
      )}

      {status === 'failed' && error && (
        <AlertBanner
          variant="error"
          code={error.code}
          message={error.message}
          retryable={error.retryable}
          onRetry={onRetry}
        />
      )}

      {status === 'succeeded' && logs.length === 0 && (
        <p className="text-sm text-gray-500">
          No audit entries recorded for this record (synthetic bulk-loaded records do not create per-field intake audit logs).
        </p>
      )}

      {logs.length > 0 && (
        <div className="overflow-x-auto">
          <table className="min-w-full text-xs border-collapse">
            <thead>
              <tr className="border-b border-gray-200 text-left text-gray-600">
                <th className="py-2 pr-3 font-semibold">Timestamp</th>
                <th className="py-2 pr-3 font-semibold">Actor</th>
                <th className="py-2 pr-3 font-semibold">Field</th>
                <th className="py-2 pr-3 font-semibold">Old Value</th>
                <th className="py-2 font-semibold">New Value</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {logs.map((entry) => (
                <tr key={entry.id} className="align-top">
                  <td className="py-2 pr-3 font-mono text-gray-600 whitespace-nowrap">
                    {entry.changed_at ? new Date(entry.changed_at).toLocaleString() : '—'}
                  </td>
                  <td className="py-2 pr-3">
                    <span
                      className={`inline-block px-2 py-0.5 rounded font-mono ${
                        entry.actor === 'qa_reviewer_unauthenticated'
                          ? 'bg-indigo-50 text-indigo-800 border border-indigo-200'
                          : 'bg-gray-100 text-gray-700'
                      }`}
                    >
                      {entry.actor}
                    </span>
                  </td>
                  <td className="py-2 pr-3 font-mono text-gray-900">{entry.field_name}</td>
                  <td className="py-2 pr-3 text-gray-500 max-w-[200px] break-words">
                    {entry.old_value ?? '—'}
                  </td>
                  <td className="py-2 text-gray-900 max-w-[260px] break-words">
                    {entry.new_value ?? '—'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
