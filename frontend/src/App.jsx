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
    <div className="min-h-screen bg-[var(--ql-bg-app)] text-[var(--ql-text-main)] bg-[radial-gradient(ellipse_at_top,_rgba(99,102,241,0.07),_transparent_55%)]">
      {/* Top Anchored Workstation Header */}
      <header className="bg-[var(--ql-bg-header)] border-b border-[var(--ql-border-subtle)] shadow-[0_8px_24px_-18px_rgba(2,6,23,0.95)]">
        <div className="max-w-7xl mx-auto px-4 py-3.5 md:px-8 flex flex-col md:flex-row md:items-center md:justify-between gap-3.5">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2.5">
              <div className="w-8 h-8 rounded-lg bg-indigo-500/15 border border-indigo-400/35 flex items-center justify-center shrink-0">
                <Shield className="w-4.5 h-4.5 text-indigo-300" aria-hidden="true" />
              </div>
              <h1 className="text-lg font-bold text-slate-50 tracking-tight">QualiLens</h1>
              <span className="text-[11px] font-medium px-2 py-0.5 rounded-md bg-[#172033] text-indigo-300 border border-[#263449] tracking-wide">
                QA Decision Support
              </span>
            </div>
            <p className="text-xs text-[var(--ql-text-secondary)] mt-1.5 leading-relaxed">
              AI proposes structured fields and triage signals; verified quotes and human QA review govern.
            </p>
          </div>

          <nav
            aria-label="Workspace Sections"
            className="flex flex-wrap items-center gap-1.5 bg-[#0D1424] p-1 rounded-lg border border-[#263449]"
          >
            {navItems.map(({ id, label, Icon }) => {
              const isActive = activeTab === id
              return (
                <button
                  key={id}
                  type="button"
                  aria-current={isActive ? 'page' : undefined}
                  onClick={() => handleSelectTab(id)}
                  className={`inline-flex items-center gap-2 px-3 py-1.5 text-xs sm:text-sm font-medium rounded-md border transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#818CF8] focus-visible:ring-offset-2 focus-visible:ring-offset-[#080D1A] ${
                    isActive
                      ? 'bg-indigo-500/18 text-indigo-200 border-indigo-400/45 shadow-[inset_0_1px_0_rgba(165,180,252,0.12)]'
                      : 'bg-transparent text-slate-300 border-transparent hover:bg-[#172033] hover:text-slate-100 hover:border-[#263449]'
                  }`}
                >
                  <Icon
                    className={`w-4 h-4 shrink-0 ${isActive ? 'text-indigo-300' : 'text-slate-400'}`}
                    aria-hidden="true"
                  />
                  <span>{label}</span>
                </button>
              )
            })}
          </nav>
        </div>
      </header>

      {/* Active View */}
      <main className="max-w-7xl mx-auto px-4 py-4 md:px-8 md:py-5">
        {activeTab === 'intake' && (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-stretch">
            <div className="lg:col-span-7 min-w-0">
              <ComplaintForm onOpenSavedComplaint={handleOpenComplaintInLedger} />
            </div>
            <div className="lg:col-span-5 min-w-0 flex flex-col">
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
  )
}
