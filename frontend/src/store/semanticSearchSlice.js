import { createAsyncThunk, createSlice } from '@reduxjs/toolkit'
import { ApiError, semanticSearchComplaints } from '../api/complaintsApi'

export const runSemanticSearch = createAsyncThunk(
  'semanticSearch/runSemanticSearch',
  async (overrideParams = null, { getState, rejectWithValue }) => {
    const params = overrideParams
      ? { ...getState().semanticSearch.params, ...overrideParams }
      : getState().semanticSearch.params
    try {
      return await semanticSearchComplaints(params)
    } catch (err) {
      if (err instanceof ApiError) {
        return rejectWithValue({
          status: err.status,
          code: err.code,
          message: err.message,
          retryable: err.retryable,
        })
      }
      return rejectWithValue({
        status: 500,
        code: 'SEARCH_ERROR',
        message: err?.message || 'Semantic search failed.',
        retryable: true,
      })
    }
  }
)

const initialState = {
  params: {
    query: '',
    top_k: 10,
    product_name: '',
    batch_lot_number: '',
    status: '',
    include_synthetic: true,
  },
  results: [],
  total_returned: 0,
  model_name: null,
  model_version: null,
  vector_dimension: null,
  latency_ms: null,
  hasSearched: false,
  status: 'idle', // 'idle' | 'loading' | 'succeeded' | 'failed'
  error: null,
}

export const semanticSearchSlice = createSlice({
  name: 'semanticSearch',
  initialState,
  reducers: {
    setSearchParams: (state, action) => {
      state.params = {
        ...state.params,
        ...action.payload,
      }
    },
    resetSearch: () => initialState,
  },
  extraReducers: (builder) => {
    builder
      .addCase(runSemanticSearch.pending, (state) => {
        state.status = 'loading'
        state.error = null
      })
      .addCase(runSemanticSearch.fulfilled, (state, action) => {
        state.status = 'succeeded'
        state.hasSearched = true
        state.results = action.payload.results || []
        state.total_returned = action.payload.total_returned ?? state.results.length
        state.model_name = action.payload.model_name || null
        state.model_version = action.payload.model_version || null
        state.vector_dimension = action.payload.vector_dimension ?? null
        state.latency_ms = action.payload.latency_ms ?? null
      })
      .addCase(runSemanticSearch.rejected, (state, action) => {
        state.status = 'failed'
        state.error = action.payload || {
          code: 'SEARCH_ERROR',
          message: 'Failed to execute semantic search.',
          retryable: true,
        }
      })
  },
})

export const { setSearchParams, resetSearch } = semanticSearchSlice.actions
export default semanticSearchSlice.reducer
