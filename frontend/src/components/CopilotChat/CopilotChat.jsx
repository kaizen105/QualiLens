import React, { useRef } from 'react'
import { useDispatch, useSelector } from 'react-redux'
import { BotMessageSquare } from 'lucide-react'
import ChatMessage from './ChatMessage'
import ChatInputBar from './ChatInputBar'
import FileUploadZone from './FileUploadZone'
import AlertBanner from '../shared/AlertBanner'
import { ApiError, sendCopilotMessage } from '../../api/complaintsApi'
import { addMessage, setLastFailedInput, setProcessing } from '../../store/chatSlice'
import { applyExtractionState } from '../../store/complaintSlice'

export default function CopilotChat() {
  const dispatch = useDispatch()
  const messages = useSelector((state) => state.chat.messages)
  const isProcessing = useSelector((state) => state.chat.isProcessing)
  const lastFailedInput = useSelector((state) => state.chat.lastFailedInput)
  const sessionId = useSelector((state) => state.complaint.session_id)
  const activeComplaint = useSelector((state) => state.complaint.activeComplaint)
  const provenance = useSelector((state) => state.complaint.provenance)

  // Keep reference to last failed File object in memory so retry works without Redux serialization warning
  const lastFailedFileRef = useRef(null)

  const buildCurrentStatePayload = () => ({
    ...activeComplaint,
    field_evidence: provenance.field_evidence,
    unverified_candidates: provenance.unverified_candidates,
    model_interpretations: provenance.model_interpretations,
    warnings: provenance.warnings,
    qa_signals: provenance.qa_signals,
    complaint_category: provenance.complaint_category,
  })

  const executeRequest = async ({ text = null, file = null, skipUserMessage = false }) => {
    if (!skipUserMessage) {
      if (file) {
        dispatch(addMessage({ sender: 'user', text: `[Uploaded: ${file.name}]`, fileName: file.name }))
      } else {
        dispatch(addMessage({ sender: 'user', text }))
      }
    }

    dispatch(setProcessing(true))
    dispatch(setLastFailedInput(null))

    try {
      const data = await sendCopilotMessage({
        sessionId,
        text,
        file,
        currentState: buildCurrentStatePayload(),
      })

      dispatch(applyExtractionState(data))
      dispatch(
        addMessage({
          sender: 'ai',
          text: data.chat_reply || 'Processed complaint input.',
          warnings: data.warnings || [],
        })
      )
      lastFailedFileRef.current = null
    } catch (err) {
      const normalized =
        err instanceof ApiError
          ? { code: err.code, message: err.message, retryable: err.retryable }
          : { code: 'COPILOT_ERROR', message: err?.message || 'Unable to process input.', retryable: true }

      if (file) {
        lastFailedFileRef.current = file
        dispatch(setLastFailedInput({ type: 'file', fileName: file.name, error: normalized }))
      } else {
        lastFailedFileRef.current = null
        dispatch(setLastFailedInput({ type: 'text', text, error: normalized }))
      }

      dispatch(
        addMessage({
          sender: 'ai',
          text: normalized.message,
          error: normalized,
        })
      )
    } finally {
      dispatch(setProcessing(false))
    }
  }

  const handleRetryLast = () => {
    if (!lastFailedInput || isProcessing) return
    if (lastFailedInput.type === 'file' && lastFailedFileRef.current) {
      executeRequest({ file: lastFailedFileRef.current, skipUserMessage: true })
    } else if (lastFailedInput.type === 'text' && lastFailedInput.text) {
      executeRequest({ text: lastFailedInput.text, skipUserMessage: true })
    }
  }

  return (
    <div className="ql-panel flex flex-col h-full lg:h-[calc(100vh-8.25rem)] overflow-hidden">
      {/* Header */}
      <div className="px-5 py-3.5 bg-[#141D2F] border-b border-[var(--ql-border-subtle)] flex items-center justify-between gap-2.5 shrink-0">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <BotMessageSquare className="w-5 h-5 text-indigo-400 shrink-0" aria-hidden="true" />
            <h2 className="text-base font-bold text-slate-100 tracking-tight truncate">
              QualiLens Extraction Copilot
            </h2>
          </div>
          <p className="text-xs text-[var(--ql-text-secondary)] mt-0.5">
            AI proposes structured fields and signals; source quotes &amp; QA review govern.
          </p>
        </div>
        <span className="inline-flex items-center gap-1.5 text-[11px] font-medium text-emerald-300 bg-emerald-950/60 border border-emerald-500/40 px-2.5 py-0.5 rounded-full shrink-0">
          <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
          <span>Active</span>
        </span>
      </div>

      {/* Upload Dropzone */}
      <FileUploadZone onUpload={(file) => executeRequest({ file })} disabled={isProcessing} />

      {/* Retry Banner when last turn failed */}
      {lastFailedInput?.error && (
        <div className="mx-4 mt-2 shrink-0">
          <AlertBanner
            variant="error"
            code={lastFailedInput.error.code}
            message={lastFailedInput.error.message}
            retryable={lastFailedInput.error.retryable}
            onRetry={handleRetryLast}
            onDismiss={() => dispatch(setLastFailedInput(null))}
          />
        </div>
      )}

      {/* Message List */}
      <div className="flex-1 overflow-y-auto p-4 bg-[#0B1120]/70 min-h-[260px]" aria-live="polite">
        {messages.map((msg) => (
          <ChatMessage key={msg.id} message={msg} />
        ))}
        {isProcessing && (
          <div className="flex w-full justify-start mb-4 items-end gap-2">
            <div className="shrink-0 w-7 h-7 rounded-full bg-[#172033] border border-indigo-400/30 flex items-center justify-center mb-1">
              <BotMessageSquare className="w-4 h-4 text-indigo-300" aria-hidden="true" />
            </div>
            <div className="bg-[#172033] border border-[var(--ql-border-subtle)] rounded-2xl rounded-bl-sm p-3.5 shadow-sm w-64">
              <div className="text-xs font-medium text-slate-200 mb-2">
                {messages[messages.length - 1]?.fileName
                  ? 'Extracting document text & verifying quotes...'
                  : 'Analyzing input & verifying evidence...'}
              </div>
              <div className="w-full bg-[#0D1424] rounded-full h-1.5 overflow-hidden border border-[#263449]">
                <div className="bg-[#818CF8] h-1.5 rounded-full w-2/3 animate-pulse" />
              </div>
            </div>
          </div>
        )}
      </div>

      <ChatInputBar
        onSend={(text) => executeRequest({ text })}
        onUpload={(file) => executeRequest({ file })}
        disabled={isProcessing}
      />
    </div>
  )
}
