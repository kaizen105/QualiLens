import { configureStore } from '@reduxjs/toolkit'
import complaintReducer from './complaintSlice'
import chatReducer from './chatSlice'
import ledgerReducer from './ledgerSlice'
import semanticSearchReducer from './semanticSearchSlice'

export const createAppStore = (preloadedState) =>
  configureStore({
    reducer: {
      complaint: complaintReducer,
      chat: chatReducer,
      ledger: ledgerReducer,
      semanticSearch: semanticSearchReducer,
    },
    preloadedState,
  })

export const store = createAppStore()
