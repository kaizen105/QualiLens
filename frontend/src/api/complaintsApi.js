const DEFAULT_API_BASE = 'http://localhost:8000'

export function getApiBaseUrl() {
  return (import.meta.env?.VITE_API_BASE_URL || DEFAULT_API_BASE).replace(/\/+$/, '')
}

export class ApiError extends Error {
  constructor({ status, code, message, retryable = false, existingComplaintId = null }) {
    super(message || 'Request failed')
    this.name = 'ApiError'
    this.status = status
    this.code = code || `HTTP_${status || 'ERROR'}`
    this.retryable = Boolean(retryable)
    this.existingComplaintId = existingComplaintId || null
  }
}

async function parseErrorResponse(response) {
  let payload = null
  try {
    payload = await response.json()
  } catch {
    payload = null
  }

  const detail = payload?.detail
  if (detail && typeof detail === 'object' && !Array.isArray(detail)) {
    return new ApiError({
      status: response.status,
      code: detail.code || `HTTP_${response.status}`,
      message: detail.message || response.statusText || 'Request failed',
      retryable: Boolean(detail.retryable),
      existingComplaintId: detail.existing_complaint_id || null,
    })
  }

  if (Array.isArray(detail) && detail.length > 0) {
    const messages = detail
      .map((item) => {
        const loc = Array.isArray(item.loc) ? item.loc.slice(1).join('.') : ''
        return loc ? `${loc}: ${item.msg}` : item.msg
      })
      .filter(Boolean)
    return new ApiError({
      status: response.status,
      code: 'VALIDATION_ERROR',
      message: messages.join('; ') || 'Validation failed.',
      retryable: false,
    })
  }

  return new ApiError({
    status: response.status,
    code: `HTTP_${response.status}`,
    message: typeof detail === 'string' ? detail : response.statusText || 'Request failed',
    retryable: response.status >= 500,
  })
}

async function requestJson(path, options = {}) {
  let response
  try {
    response = await fetch(`${getApiBaseUrl()}${path}`, options)
  } catch {
    throw new ApiError({
      status: 0,
      code: 'NETWORK_ERROR',
      message: 'Unable to reach the QualiLens API server. Check that the backend is running.',
      retryable: true,
    })
  }

  if (!response.ok) {
    throw await parseErrorResponse(response)
  }

  return response.json()
}

export async function sendCopilotMessage({ sessionId, text = null, file = null, currentState = {} }) {
  const formData = new FormData()
  formData.append('session_id', sessionId)
  if (file) {
    formData.append('file', file)
  } else if (text != null) {
    formData.append('text', text)
  }
  formData.append('current_state_json', JSON.stringify(currentState || {}))

  return requestJson('/api/complaints/message', {
    method: 'POST',
    body: formData,
  })
}

export async function saveComplaintRecord({ complaintId, payload }) {
  return requestJson(`/api/complaints/${complaintId}/save`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}

export async function listComplaints({
  limit = 25,
  offset = 0,
  q = '',
  status = '',
  severity = '',
  qa_review_status = '',
  is_synthetic = null,
} = {}) {
  const params = new URLSearchParams()
  params.set('limit', String(limit))
  params.set('offset', String(offset))
  if (q && q.trim()) params.set('q', q.trim())
  if (status) params.set('status', status)
  if (severity) params.set('severity', severity)
  if (qa_review_status) params.set('qa_review_status', qa_review_status)
  if (typeof is_synthetic === 'boolean') params.set('is_synthetic', String(is_synthetic))

  return requestJson(`/api/complaints?${params.toString()}`)
}

export async function getComplaintDetail(complaintId) {
  return requestJson(`/api/complaints/${complaintId}`)
}

export async function getComplaintAuditLogs(complaintId) {
  return requestJson(`/api/complaints/${complaintId}/audit`)
}

export async function updateQaReview({
  complaintId,
  qa_review_status,
  qa_reviewer_severity = null,
  qa_override_reason = null,
}) {
  return requestJson(`/api/complaints/${complaintId}/qa-review`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      qa_review_status,
      qa_reviewer_severity: qa_reviewer_severity || null,
      qa_override_reason: qa_override_reason?.trim() ? qa_override_reason.trim() : null,
    }),
  })
}

export async function semanticSearchComplaints({
  query,
  top_k = 10,
  product_name = '',
  batch_lot_number = '',
  status = '',
  include_synthetic = true,
  model_name = null,
  model_version = null,
}) {
  const body = {
    query: query.trim(),
    top_k: Number(top_k) || 10,
    include_synthetic: Boolean(include_synthetic),
  }
  if (product_name && product_name.trim()) body.product_name = product_name.trim()
  if (batch_lot_number && batch_lot_number.trim()) body.batch_lot_number = batch_lot_number.trim()
  if (status) body.status = status
  if (model_name) body.model_name = model_name
  if (model_version) body.model_version = model_version

  return requestJson('/api/complaints/search/semantic', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
}
