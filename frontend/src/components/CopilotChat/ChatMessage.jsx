import React from 'react'
import { AlertCircle, AlertTriangle, FileText, User, Zap } from 'lucide-react'

function getFileTypeLabel(fileName) {
  const lower = (fileName || '').toLowerCase()
  if (lower.endsWith('.pdf')) return 'PDF Document'
  if (lower.endsWith('.eml')) return 'Email Text (.eml)'
  if (lower.endsWith('.txt')) return 'Text Document (.txt)'
  return 'Uploaded Document'
}

export default function ChatMessage({ message }) {
  const role = message?.sender || 'ai'
  const content = message?.text || ''
  const isUser = role === 'user'
  const warnings = Array.isArray(message?.warnings) ? message.warnings : []
  const error = message?.error || null

  const isFile = Boolean(message?.fileName) || (isUser && content.startsWith('[Uploaded: '))
  const fileName = message?.fileName || (isFile ? content.replace('[Uploaded: ', '').replace(']', '') : '')

  return (
    <div className={`flex w-full ${isUser ? 'justify-end' : 'justify-start'} mb-3 items-end gap-2`}>
      {!isUser && (
        <div
          className={`shrink-0 w-7 h-7 rounded-full flex items-center justify-center mb-1 ${
            error ? 'bg-red-50' : 'bg-indigo-50'
          }`}
        >
          {error ? (
            <AlertCircle className="w-4 h-4 text-red-600" aria-hidden="true" />
          ) : (
            <Zap className="w-4 h-4 text-indigo-600" aria-hidden="true" />
          )}
        </div>
      )}

      {isFile ? (
        <div className="flex items-center gap-3 bg-white border border-gray-200 shadow-sm rounded-xl p-2.5 pr-5">
          <div className="w-9 h-9 rounded bg-indigo-50 flex items-center justify-center">
            <FileText className="w-4 h-4 text-indigo-600" aria-hidden="true" />
          </div>
          <div className="flex flex-col">
            <span className="text-sm font-medium text-gray-800 truncate max-w-[210px]">{fileName}</span>
            <span className="text-xs text-gray-500">{getFileTypeLabel(fileName)}</span>
          </div>
        </div>
      ) : (
        <div
          className={`max-w-[85%] px-3.5 py-2.5 text-sm shadow-sm space-y-2 ${
            isUser
              ? 'bg-indigo-700 text-white rounded-2xl rounded-br-sm'
              : error
                ? 'bg-red-50 border border-red-200 text-red-900 rounded-2xl rounded-bl-sm'
                : 'bg-white border border-gray-200 text-gray-800 rounded-2xl rounded-bl-sm'
          }`}
        >
          {error?.code && (
            <div className="text-[11px] font-mono font-semibold text-red-700">
              {error.code}
            </div>
          )}
          <p className="whitespace-pre-wrap leading-relaxed">{content}</p>
          {warnings.length > 0 && (
            <ul className="border-t border-amber-200 bg-amber-50/80 rounded p-2 text-xs text-amber-900 space-y-1">
              {warnings.map((w, idx) => (
                <li key={idx} className="flex items-start gap-1.5">
                  <AlertTriangle className="w-3.5 h-3.5 text-amber-600 shrink-0 mt-0.5" aria-hidden="true" />
                  <span>{w}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      {isUser && (
        <div className="shrink-0 w-7 h-7 rounded-full bg-gray-200 flex items-center justify-center mb-1">
          <User className="w-4 h-4 text-gray-600" aria-hidden="true" />
        </div>
      )}
    </div>
  )
}
