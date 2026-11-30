import React from 'react'
import { ArrowRight, History } from 'lucide-react'
import AlertBanner from '../shared/AlertBanner'

export default function AuditHistoryPanel({ logs, status, error, onRetry }) {
  return (
    <section
      aria-label="Complaint Audit History"
      className="ql-panel p-5 space-y-4"
    >
      <div className="flex items-center justify-between gap-2 pb-3 border-b border-[var(--ql-border-subtle)]">
        <div className="flex items-center gap-2">
          <History className="w-5 h-5 text-indigo-400 shrink-0" aria-hidden="true" />
          <h3 className="text-base font-bold text-slate-100">Record Audit History</h3>
        </div>
        <span className="text-xs font-mono px-2.5 py-0.5 rounded-full bg-[#172033] border border-[var(--ql-border-subtle)] text-slate-300">
          {logs.length} event(s)
        </span>
      </div>

      {status === 'loading' && (
        <p className="text-sm text-slate-400 animate-pulse">Loading audit timeline...</p>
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
        <p className="text-sm text-slate-400">
          No audit entries recorded for this record (synthetic bulk-loaded records do not create per-field intake audit logs).
        </p>
      )}

      {logs.length > 0 && (
        <>
          {/* Desktop Chronological Table */}
          <div className="hidden md:block overflow-x-auto">
            <table className="min-w-full text-xs border-collapse">
              <thead>
                <tr className="border-b border-[var(--ql-border-subtle)] text-left text-[11px] uppercase tracking-wider text-slate-400">
                  <th className="py-2.5 pr-4 font-semibold">Timestamp</th>
                  <th className="py-2.5 pr-4 font-semibold">Actor</th>
                  <th className="py-2.5 pr-4 font-semibold">Field</th>
                  <th className="py-2.5 pr-4 font-semibold">Previous Value</th>
                  <th className="py-2.5 font-semibold">Updated Value</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#1E2B40]">
                {logs.map((entry) => (
                  <tr key={entry.id} className="align-top hover:bg-[#172033]/50 transition-colors">
                    <td className="py-3 pr-4 font-mono text-slate-300 whitespace-nowrap">
                      <span className="inline-flex items-center gap-2">
                        <span className="w-1.5 h-1.5 rounded-full bg-indigo-400 shrink-0" aria-hidden="true" />
                        <span>{entry.changed_at ? new Date(entry.changed_at).toLocaleString() : '—'}</span>
                      </span>
                    </td>
                    <td className="py-3 pr-4 whitespace-nowrap">
                      <span
                        className={`inline-block px-2 py-0.5 rounded font-mono text-[11px] border ${
                          entry.actor === 'qa_reviewer_unauthenticated'
                            ? 'bg-indigo-950/70 text-indigo-200 border-indigo-400/40'
                            : 'bg-[#172033] text-slate-300 border-[var(--ql-border-subtle)]'
                        }`}
                      >
                        {entry.actor}
                      </span>
                    </td>
                    <td className="py-3 pr-4 font-mono font-semibold text-slate-100 whitespace-nowrap">
                      {entry.field_name}
                    </td>
                    <td className="py-3 pr-4 max-w-[220px] break-words">
                      <span className="inline-block px-2 py-0.5 rounded bg-[#0D1424] border border-[#1E2B40] text-slate-400 font-mono">
                        {entry.old_value ?? '—'}
                      </span>
                    </td>
                    <td className="py-3 max-w-[260px] break-words">
                      <span className="inline-block px-2 py-0.5 rounded bg-indigo-950/40 border border-indigo-400/30 text-slate-100 font-mono">
                        {entry.new_value ?? '—'}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Mobile Chronological Timeline */}
          <div className="md:hidden space-y-3 border-l border-[#2C3C57] pl-3.5 ml-1">
            {logs.map((entry) => (
              <div key={entry.id} className="relative ql-well p-3 text-xs space-y-1.5">
                <span
                  className="w-2 h-2 rounded-full bg-indigo-400 absolute -left-[18.5px] top-4 ring-4 ring-[#111827]"
                  aria-hidden="true"
                />
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-mono text-[11px] text-slate-400">
                    {entry.changed_at ? new Date(entry.changed_at).toLocaleString() : '—'}
                  </span>
                  <span
                    className={`px-2 py-0.5 rounded font-mono text-[11px] border ${
                      entry.actor === 'qa_reviewer_unauthenticated'
                        ? 'bg-indigo-950/70 text-indigo-200 border-indigo-400/40'
                        : 'bg-[#172033] text-slate-300 border-[var(--ql-border-subtle)]'
                    }`}
                  >
                    {entry.actor}
                  </span>
                </div>
                <div className="font-mono font-semibold text-slate-100">{entry.field_name}</div>
                <div className="flex flex-wrap items-center gap-1.5 font-mono text-[11px]">
                  <span className="px-2 py-0.5 rounded bg-[#0B1120] border border-[#1E2B40] text-slate-400 break-all">
                    {entry.old_value ?? '—'}
                  </span>
                  <ArrowRight className="w-3 h-3 text-slate-500 shrink-0" aria-hidden="true" />
                  <span className="px-2 py-0.5 rounded bg-indigo-950/40 border border-indigo-400/30 text-slate-100 break-all">
                    {entry.new_value ?? '—'}
                  </span>
                </div>
              </div>
            ))}
          </div>
        </>
      )}
    </section>
  )
}
