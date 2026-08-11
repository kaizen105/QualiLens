import { configureStore } from '@reduxjs/toolkit'
import complaintReducer from './complaintSlice'
import chatReducer from './chatSlice'

/**
 * Main Redux Store
 * 
 * Configures the global state tree by combining our feature slices.
 */
export const store = configureStore({
  reducer: {
    complaint: complaintReducer,
    chat: chatReducer,
  },
})
