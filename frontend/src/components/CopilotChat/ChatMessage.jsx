import React from 'react'
import { FileText, User, Zap } from 'lucide-react'

export default function ChatMessage({ role, content }) {
  const isUser = role === 'user'
  
  const isFile = isUser && content.startsWith('[Uploaded: ')
  const fileName = isFile ? content.replace('[Uploaded: ', '').replace(']', '') : ''

  return (
    <div className={`flex w-full ${isUser ? 'justify-end' : 'justify-start'} mb-4 items-end gap-2`}>
      
      {!isUser && (
        <div className="flex-shrink-0 w-8 h-8 rounded-full bg-indigo-50 flex items-center justify-center mb-1">
          <Zap className="w-4 h-4 text-indigo-600" />
        </div>
      )}
      
      {isFile ? (
        <div className="flex items-center gap-3 bg-white border border-gray-100 shadow-sm rounded-xl p-3 pr-8">
          <div className="w-10 h-10 rounded bg-red-50 flex items-center justify-center">
            <FileText className="w-5 h-5 text-red-500" />
          </div>
          <div className="flex flex-col">
            <span className="text-sm font-medium text-gray-800 truncate max-w-[200px]">{fileName}</span>
            <span className="text-xs text-gray-400">PDF Document</span>
          </div>
        </div>
      ) : (
        <div 
          className={`max-w-[80%] px-4 py-3 text-sm shadow-sm
            ${isUser 
              ? 'bg-indigo-600 text-white rounded-2xl rounded-br-sm' 
              : 'bg-white border border-gray-100 text-gray-800 rounded-2xl rounded-bl-sm'
            }
          `}
        >
          <p className="whitespace-pre-wrap leading-relaxed">{content}</p>
        </div>
      )}

      {isUser && (
        <div className="flex-shrink-0 w-8 h-8 rounded-full bg-gray-100 flex items-center justify-center mb-1">
          <User className="w-4 h-4 text-gray-500" />
        </div>
      )}
    </div>
  )
}
