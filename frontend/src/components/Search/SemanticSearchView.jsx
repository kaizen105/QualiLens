import React, { useId, useState } from 'react'
import { useDispatch, useSelector } from 'react-redux'
import { Cpu, ExternalLink, FlaskConical, Search } from 'lucide-react'
import AlertBanner from '../shared/AlertBanner'
import { SeverityBadge, SyntheticBadge } from '../shared/SeverityBadge'
import { runSemanticSearch, setSearchParams } from '../../store/semanticSearchSlice'

export default function SemanticSearchView({ onOpenComplaint }) {
  const dispatch = useDispatch()
  const {
    params,
    results,
    total_returned,
    model_name,
    model_version,
    vector_dimension,
    latency_ms,
    hasSearched,
    status,
    error,
  } = useSelector((state) => state.semanticSearch)

  const [validationError, setValidationError] = useState(null)

  const queryId = useId()
  const topKId = useId()
  const prodId = useId()
  const batchId = useId()
  const statusId = useId()
  const syntheticId = useId()

  const handleSubmit = (e) => {
    e.preventDefault()
    if (!params.query || params.query.trim().length < 2) {
      setValidationError('Enter a search query with at least 2 characters.')
      return
    }
    const topKNum = Number(params.top_k)
    if (Number.isNaN(topKNum) || topKNum < 1 || topKNum > 50) {
      setValidationError('Top-K must be between 1 and 50.')
      return
    }
    setValidationError(null)
    dispatch(runSemanticSearch())
  }

  return (
    <div className="space-y-4">
      <form
        onSubmit={handleSubmit}
        className="ql-panel p-5 space-y-4"
        aria-label="Semantic Complaint Search"
      >
        <div className="pb-3 border-b border-[var(--ql-border-subtle)]">
          <h2 className="text-lg font-bold text-slate-100 tracking-tight">Semantic Complaint Retrieval</h2>
          <p className="text-xs text-[var(--ql-text-secondary)] mt-1 leading-relaxed">
            Queries PostgreSQL{' '}
            <code className="font-mono text-indigo-300 bg-[#0D1424] px-1.5 py-0.5 rounded border border-[var(--ql-border-subtle)]">
              pgvector
            </code>{' '}
            embeddings using a pinned embedding model and revision. Cosine similarity scores support QA pattern discovery only, not calibrated probability.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-12 gap-3.5">
          <div className="md:col-span-9">
            <label htmlFor={queryId} className="block text-xs font-semibold text-slate-300 mb-1.5">
              Natural-Language Defect / Narrative Query <span className="text-red-400">*</span>
            </label>
            <input
              id={queryId}
              type="text"
              value={params.query}
              onChange={(e) => dispatch(setSearchParams({ query: e.target.value }))}
              placeholder="e.g. cracked glass vial particulate matter sterile fill"
              className="ql-input"
            />
          </div>

          <div className="md:col-span-3">
            <label htmlFor={topKId} className="block text-xs font-semibold text-slate-300 mb-1.5">
              Top-K Results (1–50)
            </label>
            <input
              id={topKId}
              type="number"
              min={1}
              max={50}
              value={params.top_k}
              onChange={(e) => dispatch(setSearchParams({ top_k: Number(e.target.value) }))}
              className="ql-input font-mono"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3.5">
          <div>
            <label htmlFor={prodId} className="block text-xs font-semibold text-slate-300 mb-1.5">
              Product Filter (optional)
            </label>
            <input
              id={prodId}
              type="text"
              value={params.product_name}
              onChange={(e) => dispatch(setSearchParams({ product_name: e.target.value }))}
              placeholder="e.g. Amoxicillin"
              className="ql-input"
            />
          </div>

          <div>
            <label htmlFor={batchId} className="block text-xs font-semibold text-slate-300 mb-1.5">
              Batch / Lot Filter (optional)
            </label>
            <input
              id={batchId}
              type="text"
              value={params.batch_lot_number}
              onChange={(e) => dispatch(setSearchParams({ batch_lot_number: e.target.value }))}
              placeholder="e.g. SYN-ANOM-VIAL-07"
              className="ql-input font-mono"
            />
          </div>

          <div>
            <label htmlFor={statusId} className="block text-xs font-semibold text-slate-300 mb-1.5">
              Status Filter (optional)
            </label>
            <select
              id={statusId}
              value={params.status}
              onChange={(e) => dispatch(setSearchParams({ status: e.target.value }))}
              className="ql-input"
            >
              <option value="">All statuses</option>
              <option value="saved">Saved</option>
              <option value="draft">Draft</option>
            </select>
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
          <label
            htmlFor={syntheticId}
            className="inline-flex items-center gap-2 text-xs font-medium text-amber-200 bg-amber-950/35 border border-amber-500/35 hover:border-amber-400/50 rounded-lg px-3 py-2 cursor-pointer transition-colors"
          >
            <input
              id={syntheticId}
              type="checkbox"
              checked={params.include_synthetic}
              onChange={(e) => dispatch(setSearchParams({ include_synthetic: e.target.checked }))}
              className="rounded border-amber-500/60 bg-[#0B1120] accent-indigo-500 focus:ring-2 focus:ring-[#818CF8]"
            />
            <FlaskConical className="w-4 h-4 text-amber-400 shrink-0" aria-hidden="true" />
            <span>Include synthetic demo records in semantic retrieval</span>
          </label>

          <button
            type="submit"
            disabled={status === 'loading'}
            className="ql-btn-primary px-5 py-2.5 text-sm"
          >
            <Search className="w-4 h-4" aria-hidden="true" />
            <span>{status === 'loading' ? 'Searching Vectors...' : 'Search Similar Complaints'}</span>
          </button>
        </div>

        {validationError && (
          <AlertBanner
            variant="warning"
            code="INVALID_QUERY"
            message={validationError}
            onDismiss={() => setValidationError(null)}
          />
        )}
      </form>

      {error && (
        <AlertBanner
          variant="error"
          code={error.code}
          title="Semantic search failed"
          message={error.message}
          retryable={error.retryable}
          onRetry={handleSubmit}
        />
      )}

      {/* Embedding Model Provenance & Latency Strip */}
      {hasSearched && model_name && (
        <div className="bg-[#141D2F] border border-[var(--ql-border-subtle)] rounded-lg px-4 py-2.5 text-xs text-slate-400 flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
            <span className="inline-flex items-center gap-1.5">
              <Cpu className="w-4 h-4 text-indigo-400 shrink-0" aria-hidden="true" />
              <strong className="text-slate-300">Model:</strong>{' '}
              <code className="font-mono text-slate-200">{model_name}</code>
            </span>
            {model_version && (
              <span>
                <strong className="text-slate-300">Revision:</strong>{' '}
                <code className="font-mono text-slate-200">{model_version.slice(0, 12)}</code>
              </span>
            )}
            {vector_dimension != null && (
              <span>
                <strong className="text-slate-300">Dims:</strong>{' '}
                <span className="font-mono text-slate-200">{vector_dimension}</span>
              </span>
            )}
          </div>
          <div className="font-mono text-slate-300">
            <strong className="text-slate-100">{total_returned}</strong> result(s) in{' '}
            <strong className="text-indigo-300">{latency_ms} ms</strong>
          </div>
        </div>
      )}

      {status === 'loading' && (
        <div className="ql-panel p-8 text-center text-sm text-slate-400 animate-pulse">
          Embedding query text and scanning pgvector index...
        </div>
      )}

      {status === 'succeeded' && results.length === 0 && (
        <div className="ql-panel p-8 text-center space-y-2">
          <p className="text-sm font-medium text-slate-200">No indexed complaints matched your query and filters.</p>
          {!params.include_synthetic && (
            <p className="text-xs text-slate-400">
              Synthetic demo records are currently excluded. Enable &ldquo;Include synthetic demo records&rdquo; to search the 47k synthetic benchmark corpus.
            </p>
          )}
        </div>
      )}

      {results.length > 0 && (
        <div className="space-y-3">
          {results.map((item) => {
            const rawScore = Number(item.similarity_score)
            const scorePct = Number.isFinite(rawScore) ? Math.max(0, Math.min(100, rawScore * 100)) : 0

            return (
              <article
                key={item.complaint_id}
                className="ql-panel p-4 sm:p-5 space-y-3 hover:border-[var(--ql-border-strong)] transition-colors"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="space-y-2 min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold font-mono bg-indigo-950/70 text-indigo-200 border border-indigo-400/40">
                        Similarity {scorePct.toFixed(1)}% ({item.similarity_score})
                      </span>
                      <div
                        className="w-24 h-1.5 bg-[#0B1120] border border-[#263449] rounded-full overflow-hidden shrink-0"
                        aria-hidden="true"
                        title={`Cosine similarity ${item.similarity_score}`}
                      >
                        <div
                          className="h-full bg-gradient-to-r from-indigo-500 to-indigo-300 rounded-full"
                          style={{ width: `${scorePct}%` }}
                        />
                      </div>
                      <SeverityBadge severity={item.effective_severity || item.risk_severity} prefix="Effective" />
                      {item.risk_severity && item.effective_severity !== item.risk_severity && (
                        <span className="text-xs text-slate-400">Prelim: {item.risk_severity}</span>
                      )}
                      <SyntheticBadge
                        isSynthetic={item.is_synthetic}
                        syntheticRecordId={item.synthetic_record_id}
                      />
                    </div>
                    <h3 className="text-base font-semibold text-slate-100">
                      {item.product_name || 'Unnamed Product'}
                      {item.batch_lot_number && (
                        <span className="ml-2 text-xs font-mono text-slate-400">
                          Batch: {item.batch_lot_number}
                        </span>
                      )}
                    </h3>
                    {item.complaint_type && (
                      <p className="text-xs text-slate-400">Category: {item.complaint_type}</p>
                    )}
                  </div>

                  {onOpenComplaint && (
                    <button
                      type="button"
                      onClick={() => onOpenComplaint(item.complaint_id)}
                      className="ql-btn-indigo-subtle px-3 py-1.5 text-xs shrink-0"
                    >
                      <span>Open Record</span>
                      <ExternalLink className="w-3.5 h-3.5" aria-hidden="true" />
                    </button>
                  )}
                </div>

                <p className="text-sm text-slate-200 ql-well p-3 leading-relaxed">
                  {item.complaint_description || '—'}
                </p>

                <div className="text-[11px] font-mono text-slate-500 flex flex-wrap gap-x-4 gap-y-1">
                  <span className="break-all">ID: {item.complaint_id}</span>
                  <span>
                    Index: {item.model_name}@{item.model_version?.slice(0, 12)}
                  </span>
                </div>
              </article>
            )
          })}
        </div>
      )}
    </div>
  )
}
