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
        className="bg-white border border-gray-200 rounded-xl p-5 shadow-sm space-y-4"
        aria-label="Semantic Complaint Search"
      >
        <div>
          <h2 className="text-lg font-bold text-gray-900">Semantic Complaint Retrieval</h2>
          <p className="text-xs text-gray-500 mt-0.5">
            Queries PostgreSQL <code className="font-mono">pgvector</code> embeddings using a pinned embedding model and revision. Similarity scores support QA pattern discovery only.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-12 gap-3">
          <div className="md:col-span-9">
            <label htmlFor={queryId} className="block text-xs font-semibold text-gray-700 mb-1">
              Natural-Language Defect / Narrative Query <span className="text-red-600">*</span>
            </label>
            <input
              id={queryId}
              type="text"
              value={params.query}
              onChange={(e) => dispatch(setSearchParams({ query: e.target.value }))}
              placeholder="e.g. cracked glass vial particulate matter sterile fill"
              className="w-full px-3 py-2 text-sm border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>

          <div className="md:col-span-3">
            <label htmlFor={topKId} className="block text-xs font-semibold text-gray-700 mb-1">
              Top-K Results (1–50)
            </label>
            <input
              id={topKId}
              type="number"
              min={1}
              max={50}
              value={params.top_k}
              onChange={(e) => dispatch(setSearchParams({ top_k: Number(e.target.value) }))}
              className="w-full px-3 py-2 text-sm border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div>
            <label htmlFor={prodId} className="block text-xs font-semibold text-gray-700 mb-1">
              Product Filter (optional)
            </label>
            <input
              id={prodId}
              type="text"
              value={params.product_name}
              onChange={(e) => dispatch(setSearchParams({ product_name: e.target.value }))}
              placeholder="e.g. Amoxicillin"
              className="w-full px-3 py-2 text-sm border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>

          <div>
            <label htmlFor={batchId} className="block text-xs font-semibold text-gray-700 mb-1">
              Batch / Lot Filter (optional)
            </label>
            <input
              id={batchId}
              type="text"
              value={params.batch_lot_number}
              onChange={(e) => dispatch(setSearchParams({ batch_lot_number: e.target.value }))}
              placeholder="e.g. SYN-ANOM-VIAL-07"
              className="w-full px-3 py-2 text-sm border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>

          <div>
            <label htmlFor={statusId} className="block text-xs font-semibold text-gray-700 mb-1">
              Status Filter (optional)
            </label>
            <select
              id={statusId}
              value={params.status}
              onChange={(e) => dispatch(setSearchParams({ status: e.target.value }))}
              className="w-full px-3 py-2 text-sm border border-gray-300 rounded-md bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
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
            className="inline-flex items-center gap-2 text-xs font-medium text-amber-900 bg-amber-50 border border-amber-200 rounded-md px-3 py-2 cursor-pointer"
          >
            <input
              id={syntheticId}
              type="checkbox"
              checked={params.include_synthetic}
              onChange={(e) => dispatch(setSearchParams({ include_synthetic: e.target.checked }))}
              className="rounded border-amber-400 text-indigo-700 focus:ring-indigo-500"
            />
            <FlaskConical className="w-4 h-4 text-amber-700 shrink-0" aria-hidden="true" />
            <span>Include synthetic demo records in semantic retrieval</span>
          </label>

          <button
            type="submit"
            disabled={status === 'loading'}
            className="inline-flex items-center gap-2 px-5 py-2.5 text-sm font-semibold text-white bg-indigo-800 rounded-md hover:bg-indigo-900 disabled:bg-indigo-400 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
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
        <div className="bg-white border border-gray-200 rounded-lg px-4 py-2.5 text-xs text-gray-700 flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <Cpu className="w-4 h-4 text-indigo-700 shrink-0" aria-hidden="true" />
            <span>
              <strong>Model:</strong> <code className="font-mono">{model_name}</code>
            </span>
            {model_version && (
              <span>
                <strong>Revision:</strong> <code className="font-mono">{model_version.slice(0, 12)}</code>
              </span>
            )}
            {vector_dimension != null && (
              <span>
                <strong>Dims:</strong> {vector_dimension}
              </span>
            )}
          </div>
          <div>
            <strong>{total_returned}</strong> result(s) in <strong>{latency_ms} ms</strong>
          </div>
        </div>
      )}

      {status === 'loading' && (
        <div className="bg-white border border-gray-200 rounded-xl p-8 text-center text-sm text-gray-600 animate-pulse">
          Embedding query text and scanning pgvector index...
        </div>
      )}

      {status === 'succeeded' && results.length === 0 && (
        <div className="bg-white border border-gray-200 rounded-xl p-8 text-center space-y-2">
          <p className="text-sm font-medium text-gray-800">No indexed complaints matched your query and filters.</p>
          {!params.include_synthetic && (
            <p className="text-xs text-gray-500">
              Synthetic demo records are currently excluded. Enable &ldquo;Include synthetic demo records&rdquo; to search the 47k synthetic benchmark corpus.
            </p>
          )}
        </div>
      )}

      {results.length > 0 && (
        <div className="space-y-3">
          {results.map((item) => (
            <article
              key={item.complaint_id}
              className="bg-white border border-gray-200 rounded-xl p-4 shadow-sm space-y-2.5"
            >
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-bold bg-indigo-50 text-indigo-900 border border-indigo-200">
                      Similarity {(Number(item.similarity_score) * 100).toFixed(1)}% ({item.similarity_score})
                    </span>
                    <SeverityBadge severity={item.effective_severity || item.risk_severity} prefix="Effective" />
                    {item.risk_severity && item.effective_severity !== item.risk_severity && (
                      <span className="text-xs text-gray-500">Prelim: {item.risk_severity}</span>
                    )}
                    <SyntheticBadge
                      isSynthetic={item.is_synthetic}
                      syntheticRecordId={item.synthetic_record_id}
                    />
                  </div>
                  <h3 className="text-base font-semibold text-gray-900">
                    {item.product_name || 'Unnamed Product'}
                    {item.batch_lot_number && (
                      <span className="ml-2 text-xs font-mono text-gray-500">
                        Batch: {item.batch_lot_number}
                      </span>
                    )}
                  </h3>
                  {item.complaint_type && (
                    <p className="text-xs text-gray-600">Category: {item.complaint_type}</p>
                  )}
                </div>

                {onOpenComplaint && (
                  <button
                    type="button"
                    onClick={() => onOpenComplaint(item.complaint_id)}
                    className="inline-flex items-center gap-1 px-3 py-1.5 text-xs font-semibold text-indigo-800 bg-indigo-50 border border-indigo-200 rounded hover:bg-indigo-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
                  >
                    <span>Open Record</span>
                    <ExternalLink className="w-3.5 h-3.5" aria-hidden="true" />
                  </button>
                )}
              </div>

              <p className="text-sm text-gray-800 bg-gray-50 border border-gray-100 rounded p-2.5">
                {item.complaint_description || '—'}
              </p>

              <div className="text-[11px] font-mono text-gray-400 flex flex-wrap gap-3">
                <span>ID: {item.complaint_id}</span>
                <span>Index: {item.model_name}@{item.model_version?.slice(0, 12)}</span>
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  )
}
