import { createSlice, nanoid } from '@reduxjs/toolkit'

const generateInitialState = () => ({
  session_id: nanoid(),
  id: null,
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
  },
  status: 'draft', // 'draft' | 'saving' | 'saved'
})

const initialState = generateInitialState()

/**
 * Complaint Slice
 * 
 * Manages the single active complaint being constructed.
 * We reset back to `initialState` when a complaint is successfully saved.
 */
export const complaintSlice = createSlice({
  name: 'complaint',
  initialState,
  reducers: {
    // Merges new fields into the active complaint (e.g. from AI extraction)
    setComplaintFields: (state, action) => {
      state.activeComplaint = {
        ...state.activeComplaint,
        ...action.payload
      }
    },
    // Resets the entire slice to a clean slate
    resetComplaint: (state) => {
      const freshState = generateInitialState()
      state.session_id = freshState.session_id
      state.id = freshState.id
      state.activeComplaint = freshState.activeComplaint
      state.status = 'draft'
    },
    // Updates the overall lifecycle status
    setStatus: (state, action) => {
      state.status = action.payload
    }
  }
})

export const { setComplaintFields, resetComplaint, setStatus } = complaintSlice.actions
export default complaintSlice.reducer
