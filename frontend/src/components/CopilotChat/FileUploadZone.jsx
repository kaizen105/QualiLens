import React, { useRef, useState } from 'react'
import { UploadCloud } from 'lucide-react'

/**
 * FileUploadZone
 * 
 * Calls onUpload prop with the selected file.
 */
export default function FileUploadZone({ onUpload, disabled }) {
  const [selectedFile, setSelectedFile] = useState(null)
  const fileInputRef = useRef(null)

  const handleFileChange = (e) => {
    const file = e.target.files[0]
    if (file) {
      setSelectedFile(file)
      if (onUpload) {
        onUpload(file)
      }
      // Reset so they can upload the same file again if needed
      e.target.value = null
      setTimeout(() => setSelectedFile(null), 2000)
    }
  }

  const handleClick = () => {
    if (!disabled && fileInputRef.current) {
      fileInputRef.current.click()
    }
  }

  return (
    <div className={`mx-4 mt-4 mb-2 shrink-0 ${disabled ? 'opacity-50 cursor-not-allowed' : ''}`}>
      <input 
        type="file" 
        ref={fileInputRef} 
        onChange={handleFileChange} 
        className="hidden" 
        accept=".pdf,.txt,.eml" 
        disabled={disabled}
      />
      <div 
        onClick={handleClick}
        className={`border-2 border-dashed rounded-lg p-4 flex flex-col items-center justify-center transition-colors ${disabled ? '' : 'cursor-pointer'}
          ${selectedFile ? 'border-blue-300 bg-blue-50/50' : 'border-gray-300 bg-gray-50 hover:bg-gray-100'}
        `}
      >
        <UploadCloud className={`w-8 h-8 mb-2 ${selectedFile ? 'text-blue-500' : 'text-gray-400'}`} />
        <p className="text-sm text-gray-600 font-medium">
          {selectedFile ? 'Processing file...' : 'Drag & drop complaint document here'}
        </p>
        {!selectedFile && (
          <p className="text-xs text-gray-400 mt-1">or click to browse</p>
        )}
      </div>
    </div>
  )
}
