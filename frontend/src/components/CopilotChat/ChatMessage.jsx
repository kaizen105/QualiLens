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
    <div className={`flex w-full ${isUser ? 'justify-end' : 'justify-start'} mb-3.5 items-end gap-2`}>
      {!isUser && (
        <div
          className={`shrink-0 w-7 h-7 rounded-full flex items-center justify-center mb-1 border ${
            error
              ? 'bg-red-950/60 border-red-500/40'
              : 'bg-[#172033] border-indigo-400/35'
          }`}
        >
          {error ? (
            <AlertCircle className="w-4 h-4 text-red-400" aria-hidden="true" />
          ) : (
            <Zap className="w-4 h-4 text-indigo-300" aria-hidden="true" />
          )}
        </div>
      )}

      {isFile ? (
        <div className="flex items-center gap-3 bg-[#172033] border border-[#2C3C57] rounded-xl p-2.5 pr-4">
          <div className="w-9 h-9 rounded-lg bg-indigo-500/15 border border-indigo-400/30 flex items-center justify-center shrink-0">
            <FileText className="w-4 h-4 text-indigo-300" aria-hidden="true" />
          </div>
          <div className="flex flex-col min-w-0">
            <span className="text-sm font-medium text-slate-100 truncate max-w-[210px]">{fileName}</span>
            <span className="text-xs text-slate-400">{getFileTypeLabel(fileName)}</span>
          </div>
        </div>
      ) : (
        <div
          className={`max-w-[85%] px-3.5 py-2.5 text-sm space-y-2 ${
            isUser
              ? 'bg-[#4338CA] text-white border border-indigo-400/35 rounded-2xl rounded-br-sm'
              : error
                ? 'bg-red-950/55 border border-red-500/40 text-red-100 rounded-2xl rounded-bl-sm'
                : 'bg-[#172033] border border-[var(--ql-border-subtle)] text-slate-200 rounded-2xl rounded-bl-sm'
          }`}
        >
          {error?.code && (
            <div className="text-[11px] font-mono font-semibold text-red-300">
              {error.code}
            </div>
          )}
          <p className="whitespace-pre-wrap leading-relaxed break-words">{content}</p>
          {warnings.length > 0 && (
            <ul className="border-t border-amber-500/35 bg-amber-950/45 rounded-md p-2.5 text-xs text-amber-200 space-y-1">
              {warnings.map((w, idx) => (
                <li key={idx} className="flex items-start gap-1.5">
                  <AlertTriangle className="w-3.5 h-3.5 text-amber-400 shrink-0 mt-0.5" aria-hidden="true" />
                  <span>{w}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      {isUser && (
        <div className="shrink-0 w-7 h-7 rounded-full bg-[#172033] border border-[#2C3C57] flex items-center justify-center mb-1">
          <User className="w-4 h-4 text-slate-300" aria-hidden="true" />
        </div>
      )}
    </div>
  )
}
