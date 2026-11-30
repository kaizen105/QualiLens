import React, { useRef, useState } from 'react'
import { Paperclip, Send } from 'lucide-react'

export default function ChatInputBar({ onSend, onUpload, disabled }) {
  const [text, setText] = useState('')
  const fileInputRef = useRef(null)

  const handleSubmit = (e) => {
    e.preventDefault()
    if (text.trim() && !disabled) {
      onSend(text.trim())
      setText('')
    }
  }

  const handleFileChange = (e) => {
    const file = e.target.files?.[0]
    if (file && onUpload) {
      onUpload(file)
    }
    e.target.value = ''
  }

  return (
    <div className="p-3 bg-[#0D1424] border-t border-[var(--ql-border-subtle)] shrink-0">
      <form
        onSubmit={handleSubmit}
        className="relative flex items-center bg-[#111827] border border-[var(--ql-border-subtle)] rounded-lg p-1 focus-within:border-[#818CF8] focus-within:ring-2 focus-within:ring-indigo-500/25 transition-colors"
      >
        <label
          aria-label="Attach complaint file"
          className={`pl-2.5 pr-2 text-slate-400 hover:text-indigo-300 transition-colors ${
            disabled ? 'cursor-not-allowed opacity-50' : 'cursor-pointer'
          }`}
        >
          <Paperclip className="w-4 h-4" aria-hidden="true" />
          <input
            type="file"
            accept=".pdf,.txt,.eml"
            className="hidden"
            ref={fileInputRef}
            onChange={handleFileChange}
            disabled={disabled}
          />
        </label>
        <input
          type="text"
          aria-label="Complaint text or correction instruction"
          value={text}
          onChange={(e) => setText(e.target.value)}
          disabled={disabled}
          placeholder={disabled ? 'AI is processing...' : 'Paste complaint text or request a field correction...'}
          className="flex-1 py-2 bg-transparent text-slate-100 placeholder:text-slate-500 focus:outline-none text-sm disabled:cursor-not-allowed"
        />
        <button
          type="submit"
          aria-label="Send message to QualiLens Copilot"
          disabled={disabled || !text.trim()}
          className="ql-btn-primary mr-0.5 px-3 py-2 text-sm"
        >
          <Send className="w-4 h-4" aria-hidden="true" />
        </button>
      </form>
    </div>
  )
}
