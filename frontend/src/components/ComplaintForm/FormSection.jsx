import React from 'react'

/**
 * Reusable wrapper for different sections of the form.
 * 
 * Why this structure?
 * Forms can become visually cluttered. Wrapping sections in a consistent container
 * with a title and a grid layout ensures vertical rhythm and consistent spacing.
 * This component accepts `children` so we can easily inject any inputs we want.
 */
export default function FormSection({ title, children }) {
  return (
    <div className="mb-8">
      <h3 className="text-sm font-semibold text-gray-700 uppercase tracking-wider mb-4 border-b pb-2">
        {title}
      </h3>
      <div className="flex flex-col">
        {children}
      </div>
    </div>
  )
}
