import { createSlice, nanoid } from '@reduxjs/toolkit'

const initialMessage = {
  id: 'initial',
  sender: 'ai',
  text: 'Ready to process new complaints. You can paste the raw email from the customer, or upload a PDF of the complaint report. I will extract the data and run the initial risk assessment.',
  timestamp: Date.now()
}

const initialState = {
  messages: [initialMessage],
  isProcessing: false,
}

/**
 * Chat Slice
 * 
 * Manages the AI copilot chat message history and loading state.
 * Chat is in-memory only and intentionally discarded upon form reset.
 */
export const chatSlice = createSlice({
  name: 'chat',
  initialState,
  reducers: {
    // Appends a new message to the thread
    addMessage: {
      reducer: (state, action) => {
        state.messages.push(action.payload)
      },
      // Prepare allows us to generate IDs and timestamps automatically
      prepare: ({ sender, text }) => {
        return {
          payload: {
            id: nanoid(),
            sender,
            text,
            timestamp: Date.now()
          }
        }
      }
    },
    // Toggles the "AI is thinking..." state
    setProcessing: (state, action) => {
      state.isProcessing = action.payload
    },
    // Clears history and puts back the initial greeting
    clearMessages: (state) => {
      state.messages = [initialMessage]
    }
  }
})

export const { addMessage, setProcessing, clearMessages } = chatSlice.actions
export default chatSlice.reducer
