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
    <div className="p-3 bg-white border-t border-gray-100 shrink-0">
      <form
        onSubmit={handleSubmit}
        className="relative flex items-center bg-gray-50 border border-gray-200 rounded-lg p-1 shadow-inner focus-within:ring-2 focus-within:ring-indigo-500 focus-within:bg-white transition-colors"
      >
        <label
          aria-label="Attach complaint file"
          className={`pl-2.5 pr-2 text-gray-500 hover:text-indigo-600 transition-colors ${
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
          className="flex-1 py-2 bg-transparent focus:outline-none text-sm disabled:cursor-not-allowed"
        />
        <button
          type="submit"
          aria-label="Send message to QualiLens Copilot"
          disabled={disabled || !text.trim()}
          className="mr-1 px-2.5 py-2 bg-indigo-700 text-white rounded-md hover:bg-indigo-800 disabled:bg-gray-300 disabled:text-gray-500 transition-colors flex items-center justify-center focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-offset-2 focus-visible:ring-indigo-500"
        >
          <Send className="w-4 h-4" aria-hidden="true" />
        </button>
      </form>
    </div>
  )
}
