import React, { useRef, useState } from 'react'
import { UploadCloud } from 'lucide-react'

export default function FileUploadZone({ onUpload, disabled }) {
  const [selectedFileName, setSelectedFileName] = useState(null)
  const [isDragOver, setIsDragOver] = useState(false)
  const fileInputRef = useRef(null)

  const handleSelectedFile = (file) => {
    if (!file || disabled) return
    setSelectedFileName(file.name)
    if (onUpload) {
      onUpload(file)
    }
    setTimeout(() => setSelectedFileName(null), 1500)
  }

  const handleFileChange = (e) => {
    const file = e.target.files?.[0]
    handleSelectedFile(file)
    e.target.value = ''
  }

  const handleDrop = (e) => {
    e.preventDefault()
    setIsDragOver(false)
    if (disabled) return
    const file = e.dataTransfer?.files?.[0]
    handleSelectedFile(file)
  }

  return (
    <div className="mx-4 mt-3 mb-1 shrink-0">
      <input
        type="file"
        ref={fileInputRef}
        onChange={handleFileChange}
        className="hidden"
        accept=".pdf,.txt,.eml"
        disabled={disabled}
        aria-label="Upload complaint file (.pdf, .txt, .eml)"
      />
      <button
        type="button"
        disabled={disabled}
        onClick={() => fileInputRef.current?.click()}
        onDragOver={(e) => {
          e.preventDefault()
          if (!disabled) setIsDragOver(true)
        }}
        onDragLeave={() => setIsDragOver(false)}
        onDrop={handleDrop}
        className={`w-full border-2 border-dashed rounded-lg px-4 py-3 flex items-center justify-center gap-3 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 ${
          disabled
            ? 'opacity-50 cursor-not-allowed border-gray-200 bg-gray-50'
            : isDragOver
              ? 'border-indigo-500 bg-indigo-50/70 cursor-pointer'
              : selectedFileName
                ? 'border-blue-300 bg-blue-50/50 cursor-pointer'
                : 'border-gray-300 bg-gray-50 hover:bg-gray-100 cursor-pointer'
        }`}
      >
        <UploadCloud
          className={`w-6 h-6 shrink-0 ${selectedFileName || isDragOver ? 'text-indigo-600' : 'text-gray-400'}`}
          aria-hidden="true"
        />
        <div>
          <p className="text-xs font-medium text-gray-700">
            {selectedFileName
              ? `Uploading ${selectedFileName}...`
              : 'Drop .pdf, .txt, or .eml complaint document or click to browse'}
          </p>
          <p className="text-[11px] text-gray-500">
            Text-based PDFs and UTF-8 text/.eml supported (no OCR on scanned PDFs)
          </p>
        </div>
      </button>
    </div>
  )
}
