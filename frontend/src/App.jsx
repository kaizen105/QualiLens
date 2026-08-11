import React from 'react'
import ComplaintForm from './components/ComplaintForm/ComplaintForm'
import CopilotChat from './components/CopilotChat/CopilotChat'

function App() {
  return (
    <div className="min-h-screen bg-gray-100 p-4 md:p-8">
      {/* Container for the 2-column layout */}
      <div className="max-w-7xl mx-auto h-[calc(100vh-4rem)]">
        
        {/* App Title Header */}
        <header className="mb-6">
          <h1 className="text-2xl font-bold text-gray-900 tracking-tight">AIVOA Complaint Management System</h1>
          <p className="text-sm text-gray-500">Intelligent QA Intake & Triage</p>
        </header>

        {/* 2-Column Grid */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 h-full pb-8">
          
          {/* Left Panel: Form */}
          <div className="h-full lg:col-span-7">
            <ComplaintForm />
          </div>

          {/* Right Panel: Chat */}
          <div className="flex flex-col lg:h-[calc(100vh-8rem)] lg:col-span-5">
            <CopilotChat />
          </div>

        </div>
      </div>
    </div>
  )
}

export default App
