import React, { useCallback, useEffect, useState } from 'react'
import { useDispatch } from 'react-redux'
import { Database, FilePlus2, Search, Shield } from 'lucide-react'
import ComplaintForm from './components/ComplaintForm/ComplaintForm'
import CopilotChat from './components/CopilotChat/CopilotChat'
import ComplaintLedgerView from './components/Ledger/ComplaintLedgerView'
import SemanticSearchView from './components/Search/SemanticSearchView'
import {
  fetchComplaintAuditLogs,
  fetchComplaintDetail,
  selectComplaintId,
} from './store/ledgerSlice'
import { runSemanticSearch, setSearchParams } from './store/semanticSearchSlice'

function parseHashRoute(hashStr) {
  const clean = (hashStr || '').replace(/^#\/?/, '').trim()
  if (!clean || clean === 'intake') return { tab: 'intake', complaintId: null }
  if (clean === 'search') return { tab: 'search', complaintId: null }
  if (clean === 'ledger') return { tab: 'ledger', complaintId: null }
  if (clean.startsWith('ledger/')) {
    const id = clean.slice('ledger/'.length).trim()
    return { tab: 'ledger', complaintId: id || null }
  }
  return { tab: 'intake', complaintId: null }
}

export default function App() {
  const dispatch = useDispatch()
  const initialRoute = parseHashRoute(typeof window !== 'undefined' ? window.location.hash : '')
  const [activeTab, setActiveTab] = useState(initialRoute.tab)

  const syncHash = useCallback((nextTab, complaintId = null) => {
    if (typeof window === 'undefined') return
    const targetHash =
      nextTab === 'ledger' && complaintId
        ? `#ledger/${complaintId}`
        : `#${nextTab}`
    if (window.location.hash !== targetHash) {
      window.location.hash = targetHash
    }
  }, [])

  useEffect(() => {
    if (initialRoute.tab === 'ledger' && initialRoute.complaintId) {
      dispatch(fetchComplaintDetail(initialRoute.complaintId))
      dispatch(fetchComplaintAuditLogs(initialRoute.complaintId))
    }
  }, [dispatch, initialRoute.complaintId, initialRoute.tab])

  useEffect(() => {
    const onHashChange = () => {
      const parsed = parseHashRoute(window.location.hash)
      setActiveTab(parsed.tab)
      if (parsed.tab === 'ledger') {
        if (parsed.complaintId) {
          dispatch(fetchComplaintDetail(parsed.complaintId))
          dispatch(fetchComplaintAuditLogs(parsed.complaintId))
        } else {
          dispatch(selectComplaintId(null))
        }
      }
    }
    window.addEventListener('hashchange', onHashChange)
    return () => window.removeEventListener('hashchange', onHashChange)
  }, [dispatch])

  const handleSelectTab = (tab) => {
    setActiveTab(tab)
    if (tab === 'ledger') {
      dispatch(selectComplaintId(null))
    }
    syncHash(tab, null)
  }

  const handleOpenComplaintInLedger = (complaintId) => {
    setActiveTab('ledger')
    dispatch(fetchComplaintDetail(complaintId))
    dispatch(fetchComplaintAuditLogs(complaintId))
    syncHash('ledger', complaintId)
  }

  const handleFindSimilarFromDetail = (complaint) => {
    const queryParts = [complaint.product_name, complaint.complaint_description].filter(Boolean)
    const query = queryParts.join(' — ').slice(0, 500)
    const nextParams = {
      query,
      top_k: 10,
      product_name: '',
      batch_lot_number: '',
      status: '',
      include_synthetic: Boolean(complaint.is_synthetic),
    }
    dispatch(setSearchParams(nextParams))
    setActiveTab('search')
    syncHash('search')
    if (query.length >= 2) {
      dispatch(runSemanticSearch(nextParams))
    }
  }

  const navItems = [
    { id: 'intake', label: 'Intake & Copilot', Icon: FilePlus2 },
    { id: 'ledger', label: 'QMS Complaint Ledger', Icon: Database },
    { id: 'search', label: 'Semantic Retrieval', Icon: Search },
  ]

  return (
    <div className="min-h-screen bg-gray-100 text-gray-900">
      <div className="max-w-7xl mx-auto px-4 py-4 md:px-8 md:py-6 space-y-5">
        {/* Top Header & Navigation */}
        <header className="bg-white border border-gray-200 rounded-xl px-5 py-4 shadow-sm flex flex-col md:flex-row md:items-center md:justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <Shield className="w-6 h-6 text-indigo-800" aria-hidden="true" />
              <h1 className="text-xl font-bold text-gray-900 tracking-tight">QualiLens</h1>
              <span className="text-xs font-medium px-2 py-0.5 rounded bg-indigo-50 text-indigo-800 border border-indigo-200">
                QA Decision Support
              </span>
            </div>
            <p className="text-xs text-gray-500 mt-1">
              AI proposes structured fields and triage signals; verified quotes and human QA review govern.
            </p>
          </div>

          <nav aria-label="Workspace Sections" className="flex flex-wrap gap-2">
            {navItems.map(({ id, label, Icon }) => {
              const isActive = activeTab === id
              return (
                <button
                  key={id}
                  type="button"
                  aria-current={isActive ? 'page' : undefined}
                  onClick={() => handleSelectTab(id)}
                  className={`inline-flex items-center gap-2 px-3.5 py-2 text-sm font-semibold rounded-lg transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 ${
                    isActive
                      ? 'bg-indigo-800 text-white shadow-sm'
                      : 'bg-gray-100 text-gray-700 hover:bg-gray-200'
                  }`}
                >
                  <Icon className="w-4 h-4" aria-hidden="true" />
                  <span>{label}</span>
                </button>
              )
            })}
          </nav>
        </header>

        {/* Active View */}
        <main>
          {activeTab === 'intake' && (
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-stretch">
              <div className="lg:col-span-7">
                <ComplaintForm onOpenSavedComplaint={handleOpenComplaintInLedger} />
              </div>
              <div className="lg:col-span-5 flex flex-col">
                <CopilotChat />
              </div>
            </div>
          )}

          {activeTab === 'ledger' && (
            <ComplaintLedgerView
              onOpenComplaintHash={(cid) => syncHash('ledger', cid)}
              onFindSimilar={handleFindSimilarFromDetail}
            />
          )}

          {activeTab === 'search' && (
            <SemanticSearchView onOpenComplaint={handleOpenComplaintInLedger} />
          )}
        </main>
      </div>
    </div>
  )
}
