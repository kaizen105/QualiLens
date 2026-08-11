import React, { useState, useRef } from 'react'
import { Check, Paperclip } from 'lucide-react'

export default function ChatInputBar({ onSend, onUpload, disabled }) {
  const [text, setText] = useState('')
  const fileInputRef = useRef(null)

  const handleSubmit = (e) => {
    e.preventDefault()
    if (text.trim() && !disabled) {
      onSend(text)
      setText('')
    }
  }

  const handleFileChange = (e) => {
    const file = e.target.files[0]
    if (file && onUpload) {
      onUpload(file)
    }
    // Reset the input so the same file can be selected again
    e.target.value = null
  }

  return (
    <div className="p-4 bg-white border-t border-gray-100 shrink-0">
      <form onSubmit={handleSubmit} className="relative flex items-center bg-gray-50 border border-gray-200 rounded-lg p-1 shadow-inner focus-within:ring-2 focus-within:ring-indigo-500 focus-within:bg-white transition-colors">
        <label className="pl-3 pr-2 text-gray-400 hover:text-indigo-600 cursor-pointer transition-colors">
          <Paperclip className="w-5 h-5" />
          <input 
            type="file" 
            className="hidden" 
            ref={fileInputRef} 
            onChange={handleFileChange} 
            disabled={disabled}
          />
        </label>
        <input
          type="text"
          value={text}
          onChange={(e) => setText(e.target.value)}
          disabled={disabled}
          placeholder={disabled ? "AI is processing..." : "Type a message or paste a complaint..."}
          className="flex-1 py-2 bg-transparent focus:outline-none text-sm disabled:cursor-not-allowed"
        />
        <button 
          type="submit"
          disabled={disabled || !text.trim()}
          className="mr-1 p-2 bg-indigo-700 text-white rounded-md hover:bg-indigo-800 disabled:bg-gray-300 disabled:text-gray-500 transition-colors flex items-center justify-center focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500"
        >
          <Check className="w-4 h-4" />
        </button>
      </form>
    </div>
  )
}
