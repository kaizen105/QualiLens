import { createSlice, nanoid } from '@reduxjs/toolkit'

const createInitialMessage = () => ({
  id: 'initial',
  sender: 'ai',
  text: 'Ready to process new complaints. Paste raw complaint text or upload a .pdf, .txt, or .eml file. Extracted facts require verbatim source quotes; missing or unverified fields are quarantined for manual QA verification.',
  warnings: [],
  error: null,
  timestamp: Date.now(),
})

const initialState = {
  messages: [createInitialMessage()],
  isProcessing: false,
  lastFailedInput: null, // { type: 'text' | 'file', text?, fileName? }
}

export const chatSlice = createSlice({
  name: 'chat',
  initialState,
  reducers: {
    addMessage: {
      reducer: (state, action) => {
        state.messages.push(action.payload)
      },
      prepare: ({ sender, text, warnings = [], error = null, fileName = null }) => ({
        payload: {
          id: nanoid(),
          sender,
          text,
          warnings,
          error,
          fileName,
          timestamp: Date.now(),
        },
      }),
    },
    setProcessing: (state, action) => {
      state.isProcessing = action.payload
    },
    setLastFailedInput: (state, action) => {
      state.lastFailedInput = action.payload
    },
    clearMessages: (state) => {
      state.messages = [createInitialMessage()]
      state.isProcessing = false
      state.lastFailedInput = null
    },
  },
})

export const { addMessage, setProcessing, setLastFailedInput, clearMessages } = chatSlice.actions
export default chatSlice.reducer
