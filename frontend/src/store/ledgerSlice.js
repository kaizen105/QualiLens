import { createAsyncThunk, createSlice } from '@reduxjs/toolkit'
import {
  ApiError,
  getComplaintAuditLogs,
  getComplaintDetail,
  listComplaints,
  updateQaReview,
} from '../api/complaintsApi'

function normalizeError(err, fallbackMsg) {
  if (err instanceof ApiError) {
    return {
      status: err.status,
      code: err.code,
      message: err.message,
      retryable: err.retryable,
      existingComplaintId: err.existingComplaintId,
    }
  }
  return {
    status: 500,
    code: 'UNKNOWN_ERROR',
    message: err?.message || fallbackMsg,
    retryable: true,
    existingComplaintId: null,
  }
}

export const fetchComplaints = createAsyncThunk(
  'ledger/fetchComplaints',
  async (overrideFilters = null, { getState, rejectWithValue }) => {
    const current = getState().ledger.filters
    const filters = overrideFilters ? { ...current, ...overrideFilters } : current
    const isSyntheticParam =
      filters.syntheticScope === 'real_only'
        ? false
        : filters.syntheticScope === 'synthetic_only'
          ? true
          : null

    try {
      return await listComplaints({
        limit: filters.limit,
        offset: filters.offset,
        q: filters.q,
        status: filters.status,
        severity: filters.severity,
        qa_review_status: filters.qa_review_status,
        is_synthetic: isSyntheticParam,
      })
    } catch (err) {
      return rejectWithValue(normalizeError(err, 'Failed to fetch complaints ledger.'))
    }
  }
)

export const fetchComplaintDetail = createAsyncThunk(
  'ledger/fetchComplaintDetail',
  async (complaintId, { rejectWithValue }) => {
    try {
      return await getComplaintDetail(complaintId)
    } catch (err) {
      return rejectWithValue(normalizeError(err, 'Failed to load complaint details.'))
    }
  }
)

export const fetchComplaintAuditLogs = createAsyncThunk(
  'ledger/fetchComplaintAuditLogs',
  async (complaintId, { rejectWithValue }) => {
    try {
      return await getComplaintAuditLogs(complaintId)
    } catch (err) {
      return rejectWithValue(normalizeError(err, 'Failed to fetch audit history.'))
    }
  }
)

export const submitQaReview = createAsyncThunk(
  'ledger/submitQaReview',
  async ({ complaintId, qa_review_status, qa_reviewer_severity, qa_override_reason }, { dispatch, rejectWithValue }) => {
    try {
      const updated = await updateQaReview({
        complaintId,
        qa_review_status,
        qa_reviewer_severity,
        qa_override_reason,
      })
      dispatch(fetchComplaintAuditLogs(complaintId))
      return updated
    } catch (err) {
      return rejectWithValue(normalizeError(err, 'Failed to submit QA review update.'))
    }
  }
)

const initialState = {
  items: [],
  total: 0,
  filters: {
    limit: 25,
    offset: 0,
    q: '',
    status: '',
    severity: '',
    qa_review_status: '',
    syntheticScope: 'all', // 'all' | 'real_only' | 'synthetic_only'
  },
  listStatus: 'idle',
  listError: null,
  selectedComplaintId: null,
  selectedComplaint: null,
  detailStatus: 'idle',
  detailError: null,
  auditLogs: [],
  auditStatus: 'idle',
  auditError: null,
  reviewSubmitStatus: 'idle',
  reviewSubmitError: null,
}

export const ledgerSlice = createSlice({
  name: 'ledger',
  initialState,
  reducers: {
    setLedgerFilters: (state, action) => {
      state.filters = {
        ...state.filters,
        ...action.payload,
      }
    },
    resetLedgerFilters: (state) => {
      state.filters = { ...initialState.filters }
    },
    selectComplaintId: (state, action) => {
      state.selectedComplaintId = action.payload
      if (!action.payload) {
        state.selectedComplaint = null
        state.detailStatus = 'idle'
        state.detailError = null
        state.auditLogs = []
        state.auditStatus = 'idle'
        state.auditError = null
        state.reviewSubmitStatus = 'idle'
        state.reviewSubmitError = null
      }
    },
    clearReviewSubmitState: (state) => {
      state.reviewSubmitStatus = 'idle'
      state.reviewSubmitError = null
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(fetchComplaints.pending, (state) => {
        state.listStatus = 'loading'
        state.listError = null
      })
      .addCase(fetchComplaints.fulfilled, (state, action) => {
        state.listStatus = 'succeeded'
        state.items = action.payload.items || []
        state.total = action.payload.total ?? 0
        state.filters.limit = action.payload.limit ?? state.filters.limit
        state.filters.offset = action.payload.offset ?? state.filters.offset
      })
      .addCase(fetchComplaints.rejected, (state, action) => {
        state.listStatus = 'failed'
        state.listError = action.payload || { code: 'LIST_ERROR', message: 'Failed to load complaints.' }
      })
      .addCase(fetchComplaintDetail.pending, (state, action) => {
        state.detailStatus = 'loading'
        state.detailError = null
        state.selectedComplaintId = action.meta.arg
        state.reviewSubmitStatus = 'idle'
        state.reviewSubmitError = null
      })
      .addCase(fetchComplaintDetail.fulfilled, (state, action) => {
        state.detailStatus = 'succeeded'
        state.selectedComplaint = action.payload
        state.selectedComplaintId = action.payload.id
      })
      .addCase(fetchComplaintDetail.rejected, (state, action) => {
        state.detailStatus = 'failed'
        state.detailError = action.payload || { code: 'DETAIL_ERROR', message: 'Failed to load complaint.' }
      })
      .addCase(fetchComplaintAuditLogs.pending, (state) => {
        state.auditStatus = 'loading'
        state.auditError = null
      })
      .addCase(fetchComplaintAuditLogs.fulfilled, (state, action) => {
        state.auditStatus = 'succeeded'
        state.auditLogs = Array.isArray(action.payload) ? action.payload : []
      })
      .addCase(fetchComplaintAuditLogs.rejected, (state, action) => {
        state.auditStatus = 'failed'
        state.auditError = action.payload || { code: 'AUDIT_ERROR', message: 'Failed to load audit logs.' }
      })
      .addCase(submitQaReview.pending, (state) => {
        state.reviewSubmitStatus = 'submitting'
        state.reviewSubmitError = null
      })
      .addCase(submitQaReview.fulfilled, (state, action) => {
        state.reviewSubmitStatus = 'succeeded'
        state.selectedComplaint = action.payload
        const idx = state.items.findIndex((item) => item.id === action.payload.id)
        if (idx !== -1) {
          state.items[idx] = action.payload
        }
      })
      .addCase(submitQaReview.rejected, (state, action) => {
        state.reviewSubmitStatus = 'failed'
        state.reviewSubmitError = action.payload || {
          code: 'REVIEW_ERROR',
          message: 'Failed to submit QA review.',
        }
      })
  },
})

export const {
  setLedgerFilters,
  resetLedgerFilters,
  selectComplaintId,
  clearReviewSubmitState,
} = ledgerSlice.actions
export default ledgerSlice.reducer
