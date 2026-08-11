import React from 'react'
import { useSelector, useDispatch } from 'react-redux'
import { BotMessageSquare, Loader2 } from 'lucide-react'
import ChatMessage from './ChatMessage'
import ChatInputBar from './ChatInputBar'
import { addMessage, setProcessing } from '../../store/chatSlice'
import { setComplaintFields } from '../../store/complaintSlice'

/**
 * CopilotChat (Right Panel)
 * 
 * Wired to Redux. Manages chat history and sends API calls.
 */
export default function CopilotChat() {
  const dispatch = useDispatch()
  const messages = useSelector(state => state.chat.messages)
  const isProcessing = useSelector(state => state.chat.isProcessing)
  const sessionId = useSelector(state => state.complaint.session_id)
  const currentState = useSelector(state => state.complaint.activeComplaint)

  const handleSendMessage = async (text) => {
    dispatch(addMessage({ sender: 'user', text }))
    dispatch(setProcessing(true))
    
    try {
      const formData = new FormData();
      formData.append("session_id", sessionId);
      formData.append("text", text);
      formData.append("current_state_json", JSON.stringify(currentState));

      const response = await fetch(`${import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'}/api/complaints/message`, {
        method: 'POST',
        body: formData
      });
      
      if (!response.ok) throw new Error("Failed to process message");
      
      const data = await response.json();
      
      // Update form fields with real extracted data
      dispatch(setComplaintFields(data.state));
      
      // Display the AI's natural language reply
      dispatch(addMessage({ sender: 'ai', text: data.chat_reply || "Processed successfully." }));
    } catch (error) {
      console.error(error);
      dispatch(addMessage({ sender: 'ai', text: "Sorry, there was an error processing your request." }));
    } finally {
      dispatch(setProcessing(false));
    }
  }

  const handleFileUpload = async (file) => {
    dispatch(addMessage({ sender: 'user', text: `[Uploaded: ${file.name}]` }))
    dispatch(setProcessing(true))
    
    try {
      const formData = new FormData();
      formData.append("session_id", sessionId);
      formData.append("file", file);
      formData.append("current_state_json", JSON.stringify(currentState));

      const response = await fetch(`${import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'}/api/complaints/message`, {
        method: 'POST',
        body: formData
      });
      
      if (!response.ok) throw new Error("Failed to process document");
      
      const data = await response.json();
      dispatch(setComplaintFields(data.state));
      dispatch(addMessage({ sender: 'ai', text: data.chat_reply || "Document processed successfully." }));
    } catch (error) {
      console.error(error);
      dispatch(addMessage({ sender: 'ai', text: "Sorry, there was an error processing the document." }));
    } finally {
      dispatch(setProcessing(false));
    }
  }

  return (
    <div className="bg-white rounded-xl shadow-sm border border-gray-100 flex flex-col h-full max-h-[calc(100vh-8rem)] overflow-hidden">
      
      {/* Header */}
      <div className="px-6 py-4 border-b border-gray-100 flex items-center justify-between shrink-0">
        <div className="flex flex-col">
          <div className="flex items-center gap-2">
            <BotMessageSquare className="w-5 h-5 text-indigo-600" />
            <h2 className="text-lg font-bold text-gray-800">AIVOA Copilot</h2>
          </div>
          <p className="text-xs text-gray-500 mt-1">Drop complaint files or paste text below.</p>
        </div>
        <div className="w-2 h-2 rounded-full bg-green-500"></div>
      </div>

      {/* Scrollable Message List */}
      <div className="flex-1 overflow-y-auto p-4 bg-gray-50/50 min-h-0">
        {messages.map((msg) => (
          <ChatMessage key={msg.id} role={msg.sender} content={msg.text} />
        ))}
        {isProcessing && (
          <div className="flex w-full justify-start mb-4 items-end gap-2">
            <div className="flex-shrink-0 w-8 h-8 rounded-full bg-indigo-50 flex items-center justify-center mb-1">
              <BotMessageSquare className="w-4 h-4 text-indigo-600" />
            </div>
            <div className="bg-white border border-gray-100 rounded-2xl rounded-bl-sm p-4 shadow-sm w-64">
              <div className="text-sm font-medium text-gray-700 mb-2">
                {messages[messages.length - 1]?.text?.startsWith('[Uploaded: ') 
                  ? "Extracting document data..." 
                  : "Analyzing input..."}
              </div>
              <div className="w-full bg-gray-200 rounded-full h-1.5 mb-1 overflow-hidden">
                <div className="bg-indigo-600 h-1.5 rounded-full w-2/3 animate-pulse"></div>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Chat Input */}
      <ChatInputBar onSend={handleSendMessage} onUpload={handleFileUpload} disabled={isProcessing} />

      {/* Footer */}
      <div className="text-center py-2 bg-white shrink-0">
        <p className="text-[10px] font-bold text-gray-300 tracking-widest">POWERED BY LANGGRAPH</p>
      </div>
    </div>
  )
}
