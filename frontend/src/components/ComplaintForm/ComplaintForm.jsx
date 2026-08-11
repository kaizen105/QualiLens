import React from 'react'
import { useSelector, useDispatch } from 'react-redux'
import FormSection from './FormSection'
import RiskAssessmentPanel from './RiskAssessmentPanel'
import CompletenessBanner from './CompletenessBanner'
import { resetComplaint, setStatus } from '../../store/complaintSlice'
import { clearMessages } from '../../store/chatSlice'

/**
 * ComplaintForm (Left Panel)
 * 
 * Wired to Redux. Displays data from `state.complaint.activeComplaint`.
 * Fields are readOnly because the AI copilot populates them.
 */
export default function ComplaintForm() {
  const dispatch = useDispatch()
  const complaint = useSelector(state => state.complaint.activeComplaint)
  const status = useSelector(state => state.complaint.status)

  const handleReset = () => {
    dispatch(resetComplaint())
    dispatch(clearMessages())
  }

  const handleSave = async () => {
    dispatch(setStatus('saving'))
    
    // Use an existing id if we have one, otherwise generate a UUID
    const saveId = complaint.id || crypto.randomUUID();
    
    try {
      const response = await fetch(`${import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'}/api/complaints/${saveId}/save`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(complaint)
      });
      
      if (!response.ok) throw new Error("Failed to save");
      
      dispatch(setStatus('saved'))
      setTimeout(() => {
        dispatch(resetComplaint())
        dispatch(clearMessages())
      }, 1500)
    } catch (error) {
      console.error(error);
      // Revert status on failure
      dispatch(setStatus('draft'))
      alert("Failed to save complaint. See console for details.");
    }
  }

  // Helper for consistent styling of AI-populated fields
  const getInputStyles = (val) => {
    if (val) {
      // Populated state: visually distinct (e.g. blue tint) to show AI filled it
      return "w-full px-3 py-2 border border-blue-200 rounded-md shadow-sm text-sm text-gray-900 bg-blue-50/50 cursor-default focus:outline-none"
    }
    // Empty state: grayed out
    return "w-full px-3 py-2 border rounded-md shadow-sm text-sm text-gray-400 bg-gray-50 cursor-not-allowed focus:outline-none"
  }

  const getStatusBadge = () => {
    switch (status) {
      case 'saving': return <div className="flex items-center gap-2"><div className="w-1.5 h-1.5 rounded-full bg-yellow-500"></div><span className="text-yellow-700 text-xs font-semibold">Saving...</span></div>
      case 'saved': return <div className="flex items-center gap-2 px-3 py-1 bg-green-50 rounded-full"><div className="w-1.5 h-1.5 rounded-full bg-green-500"></div><span className="text-green-700 text-xs font-semibold">Saved</span></div>
      default: return <div className="flex items-center gap-2 px-3 py-1 bg-green-50 rounded-full"><div className="w-1.5 h-1.5 rounded-full bg-green-500"></div><span className="text-green-700 text-xs font-semibold">Ready to Commit</span></div>
    }
  }

  return (
    <div className="bg-white rounded-xl shadow-sm border border-gray-100 flex flex-col h-full overflow-hidden">
      
      {/* Header */}
      <div className="px-6 py-5 flex items-center justify-between">
        <h2 className="text-lg font-bold text-gray-800">Log Customer Complaint<br/><span className="text-xs font-normal text-gray-500">API & FDF Quality Assurance Module</span></h2>
        {getStatusBadge()}
      </div>

      {/* Scrollable Form Body */}
      <div className="px-6 pb-6 overflow-y-auto flex-1">
        
        {complaint.completeness_check && (
          <CompletenessBanner check={complaint.completeness_check} />
        )}

        <FormSection title="1. Origin & Customer Details">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Complaint Source</label>
              <input type="text" readOnly value={complaint.complaint_source || ''} placeholder="Awaiting AI extraction..." className={getInputStyles(complaint.complaint_source)} />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Customer Name</label>
              <input type="text" readOnly value={complaint.customer_name || ''} placeholder="Awaiting AI extraction..." className={getInputStyles(complaint.customer_name)} />
            </div>
          </div>
        </FormSection>

        <FormSection title="2. Product & Batch Identification">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Product Name</label>
              <input type="text" readOnly value={complaint.product_name || ''} placeholder="Awaiting AI extraction..." className={getInputStyles(complaint.product_name)} />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Product Strength/Grade</label>
              <input type="text" readOnly value={complaint.product_strength_grade || ''} placeholder="Awaiting AI extraction..." className={getInputStyles(complaint.product_strength_grade)} />
            </div>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Batch / Lot Number</label>
              <input type="text" readOnly value={complaint.batch_lot_number || ''} placeholder="Awaiting AI extraction..." className={getInputStyles(complaint.batch_lot_number)} />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Affected Quantity</label>
              <input type="text" readOnly value={complaint.quantity_affected ? `${complaint.quantity_affected} ${complaint.quantity_unit || ''}`.trim() : ''} placeholder="Awaiting AI extraction..." className={getInputStyles(complaint.quantity_affected)} />
            </div>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Manufacturing Date</label>
              <input type="text" readOnly value={complaint.manufacturing_date || ''} placeholder="Awaiting AI extraction..." className={getInputStyles(complaint.manufacturing_date)} />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Expiry Date</label>
              <input type="text" readOnly value={complaint.expiry_date || ''} placeholder="Awaiting AI extraction..." className={getInputStyles(complaint.expiry_date)} />
            </div>
          </div>
        </FormSection>

        <FormSection title="3. Complaint Details">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Complaint Type / Category</label>
              <input type="text" readOnly value={complaint.complaint_type || ''} placeholder="Awaiting AI extraction..." className={getInputStyles(complaint.complaint_type)} />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Complaint Date</label>
              <input type="text" readOnly value={complaint.complaint_date || ''} placeholder="Awaiting AI extraction..." className={getInputStyles(complaint.complaint_date)} />
            </div>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Complaint Description</label>
            <textarea readOnly value={complaint.complaint_description || ''} rows={3} placeholder="Awaiting AI extraction..." className={`${getInputStyles(complaint.complaint_description)} resize-none`} />
          </div>
        </FormSection>

        <RiskAssessmentPanel 
          severity={complaint.risk_severity}
          action={complaint.recommended_action}
          rationale={complaint.risk_rationale}
        />
      </div>

      {/* Footer / Action Bar */}
      <div className="px-6 py-4 border-t border-gray-100 bg-gray-50/50 flex justify-end gap-3">
        <button onClick={handleReset} type="button" className="px-4 py-2 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-md hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500 transition-colors">
          Reset Form
        </button>
        <button onClick={handleSave} disabled={status !== 'draft'} type="button" className="w-full sm:w-auto px-6 py-3 text-sm font-bold text-white bg-indigo-800 border border-transparent rounded-md hover:bg-indigo-900 disabled:bg-indigo-400 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500 transition-colors shadow-sm">
          {status === 'saving' ? 'Committing...' : 'Commit to QMS Ledger'}
        </button>
      </div>
    </div>
  )
}
