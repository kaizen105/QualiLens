import React from 'react'

/**
 * Reusable section grouping for the QA Intake Workbench form.
 */
export default function FormSection({ title, children }) {
  return (
    <section className="mb-6 last:mb-0">
      <h3 className="text-xs font-semibold text-indigo-300/95 uppercase tracking-wider mb-3.5 pb-2 border-b border-[var(--ql-border-subtle)] flex items-center gap-2">
        <span className="w-1.5 h-1.5 rounded-full bg-[#818CF8]" aria-hidden="true" />
        <span>{title}</span>
      </h3>
      <div className="flex flex-col">{children}</div>
    </section>
  )
}
