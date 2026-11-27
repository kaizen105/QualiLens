import { createAsyncThunk, createSlice, nanoid } from '@reduxjs/toolkit'
import { ApiError, saveComplaintRecord } from '../api/complaintsApi'

function createDraftUuid() {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID()
  }
  return '00000000-0000-4000-8000-' + nanoid(12).replace(/[^a-f0-9]/gi, 'a').slice(0, 12).padEnd(12, '0')
}

const CORE_COMPLAINT_KEYS = [
  'complaint_source',
  'customer_name',
  'product_name',
  'product_strength_grade',
  'batch_lot_number',
  'manufacturing_date',
  'expiry_date',
  'quantity_affected',
  'quantity_unit',
  'complaint_type',
  'complaint_date',
  'complaint_description',
  'initial_severity',
  'priority',
  'risk_severity',
  'recommended_action',
  'risk_rationale',
  'completeness_check',
  'qa_assessment',
]

const generateInitialState = () => ({
  session_id: nanoid(),
  id: createDraftUuid(),
  activeComplaint: {
    complaint_source: null,
    customer_name: null,
    product_name: null,
    product_strength_grade: null,
    batch_lot_number: null,
    manufacturing_date: null,
    expiry_date: null,
    quantity_affected: null,
    quantity_unit: null,
    complaint_type: null,
    complaint_date: null,
    complaint_description: null,
    initial_severity: null,
    priority: null,
    risk_severity: null,
    recommended_action: null,
    risk_rationale: null,
    completeness_check: null,
    qa_assessment: null,
  },
  provenance: {
    field_evidence: null,
    unverified_candidates: null,
    model_interpretations: null,
    warnings: [],
    qa_signals: null,
    complaint_category: null,
    manualEdits: {},
  },
  savedRecord: null,
  status: 'draft', // 'draft' | 'saving' | 'saved' | 'error'
  saveError: null,
})

export const saveActiveComplaint = createAsyncThunk(
  'complaint/saveActiveComplaint',
  async (_, { getState, rejectWithValue }) => {
    const state = getState().complaint
    try {
      const data = await saveComplaintRecord({
        complaintId: state.id,
        payload: state.activeComplaint,
      })
      return data
    } catch (err) {
      if (err instanceof ApiError) {
        return rejectWithValue({
          status: err.status,
          code: err.code,
          message: err.message,
          retryable: err.retryable,
          existingComplaintId: err.existingComplaintId,
        })
      }
      return rejectWithValue({
        status: 500,
        code: 'UNKNOWN_ERROR',
        message: err?.message || 'Failed to save complaint.',
        retryable: true,
        existingComplaintId: null,
      })
    }
  }
)

export const complaintSlice = createSlice({
  name: 'complaint',
  initialState: generateInitialState(),
  reducers: {
    applyExtractionState: (state, action) => {
      const incoming = action.payload?.state || action.payload || {}
      const extraWarnings = Array.isArray(action.payload?.warnings) ? action.payload.warnings : []

      CORE_COMPLAINT_KEYS.forEach((key) => {
        if (key in incoming) {
          state.activeComplaint[key] = incoming[key]
        }
      })

      if ('field_evidence' in incoming) {
        state.provenance.field_evidence = incoming.field_evidence
      }
      if ('unverified_candidates' in incoming) {
        state.provenance.unverified_candidates = incoming.unverified_candidates
      }
      if ('model_interpretations' in incoming) {
        state.provenance.model_interpretations = incoming.model_interpretations
      }
      if ('qa_signals' in incoming) {
        state.provenance.qa_signals = incoming.qa_signals
      }
      if ('complaint_category' in incoming) {
        state.provenance.complaint_category = incoming.complaint_category
      }

      const combinedWarnings = [
        ...(Array.isArray(incoming.warnings) ? incoming.warnings : []),
        ...extraWarnings,
      ]
      if (combinedWarnings.length > 0) {
        state.provenance.warnings = Array.from(new Set(combinedWarnings))
      } else if ('warnings' in incoming || action.payload?.warnings) {
        state.provenance.warnings = []
      }

      state.saveError = null
      if (state.status === 'error') {
        state.status = 'draft'
      }
    },
    setManualField: (state, action) => {
      const { field, value } = action.payload
      state.activeComplaint[field] = value
      state.provenance.manualEdits[field] = true
      state.saveError = null
      if (state.status === 'error') {
        state.status = 'draft'
      }
    },
    clearSaveError: (state) => {
      state.saveError = null
      if (state.status === 'error') {
        state.status = 'draft'
      }
    },
    resetComplaint: () => generateInitialState(),
    setStatus: (state, action) => {
      state.status = action.payload
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(saveActiveComplaint.pending, (state) => {
        state.status = 'saving'
        state.saveError = null
      })
      .addCase(saveActiveComplaint.fulfilled, (state, action) => {
        state.status = 'saved'
        state.savedRecord = action.payload
        state.saveError = null
      })
      .addCase(saveActiveComplaint.rejected, (state, action) => {
        state.status = 'error'
        state.saveError = action.payload || {
          code: 'SAVE_FAILED',
          message: 'Failed to save complaint.',
          retryable: true,
        }
      })
  },
})

export const {
  applyExtractionState,
  setManualField,
  clearSaveError,
  resetComplaint,
  setStatus,
} = complaintSlice.actions
export default complaintSlice.reducer
