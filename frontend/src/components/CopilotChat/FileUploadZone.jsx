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
    <div className="mx-4 mt-3 mb-2 shrink-0">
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
        className={`w-full border border-dashed rounded-lg px-4 py-3 flex items-center justify-center gap-3 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#818CF8] ${
          disabled
            ? 'opacity-50 cursor-not-allowed border-[#263449] bg-[#0D1424]'
            : isDragOver
              ? 'border-[#818CF8] bg-indigo-950/40 cursor-pointer'
              : selectedFileName
                ? 'border-indigo-400/60 bg-indigo-950/25 cursor-pointer'
                : 'border-[#334460] bg-[#0D1424] hover:bg-[#141E33] hover:border-[#818CF8]/70 cursor-pointer'
        }`}
      >
        <div className="w-9 h-9 rounded-lg bg-[#172033] border border-[#263449] flex items-center justify-center shrink-0">
          <UploadCloud
            className={`w-5 h-5 ${selectedFileName || isDragOver ? 'text-indigo-300' : 'text-indigo-400/80'}`}
            aria-hidden="true"
          />
        </div>
        <div className="min-w-0">
          <p className="text-xs font-medium text-slate-200 truncate">
            {selectedFileName
              ? `Uploading ${selectedFileName}...`
              : 'Drop .pdf, .txt, or .eml complaint document or click to browse'}
          </p>
          <p className="text-[11px] text-slate-400 mt-0.5">
            Text-based PDFs and UTF-8 text/.eml supported (no OCR on scanned PDFs)
          </p>
        </div>
      </button>
    </div>
  )
}
