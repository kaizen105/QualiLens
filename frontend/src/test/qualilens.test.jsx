import React from 'react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Provider } from 'react-redux'
import App from '../App'
import { createAppStore } from '../store/store'

function renderWithStore(preloadedState = undefined) {
  const store = createAppStore(preloadedState)
  const utils = render(
    <Provider store={store}>
      <App />
    </Provider>
  )
  return { store, ...utils }
}

function makeJsonResponse(body, status = 200) {
  return Promise.resolve({
    ok: status >= 200 && status < 300,
    status,
    statusText: status === 200 ? 'OK' : 'Error',
    json: async () => body,
  })
}

describe('QualiLens Phase 6 Frontend Workflows (MOCKED_API)', () => {
  beforeEach(() => {
    window.location.hash = ''
    vi.restoreAllMocks()
  })

  it('displays verified quotes, quarantines unverified candidates, surfaces structured errors, and reuses draft UUID on save retry', async () => {
    const user = userEvent.setup({ delay: null })
    let messageAttempt = 0
    const savedUrls = []

    const fetchMock = vi.fn(async (url, _init = {}) => {
      if (String(url).includes('/api/complaints/message')) {
        messageAttempt += 1
        if (messageAttempt === 1) {
          return makeJsonResponse(
            {
              detail: {
                code: 'LLM_UNAVAILABLE',
                message: 'AI service is temporarily unavailable.',
                retryable: true,
              },
            },
            503
          )
        }
        return makeJsonResponse({
          state: {
            product_name: 'Amoxicillin Capsules',
            batch_lot_number: null,
            complaint_description: 'Cracked outer blister pack observed on delivery.',
            complaint_type: 'Secondary Packaging / Transit / Cold-Chain Excursion',
            risk_severity: 'Major',
            recommended_action: 'Route to QC Unit review.',
            risk_rationale: 'Missing batch requires traceability follow-up.',
            completeness_check: {
              is_complete: false,
              missing_fields: ['batch_lot_number'],
              note: 'Missing critical traceability fields: batch_lot_number.',
            },
            field_evidence: {
              product_name: {
                value: 'Amoxicillin Capsules',
                evidence_quote: 'Amoxicillin Capsules blister',
                page_number: 2,
                evidence_status: 'verified',
              },
              batch_lot_number: {
                value: null,
                candidate_value: 'LOT-UNVERIFIED',
                evidence_quote: 'LOT-UNVERIFIED',
                page_number: 2,
                evidence_status: 'unverified_quote',
              },
            },
            unverified_candidates: {
              batch_lot_number: {
                candidate_value: 'LOT-UNVERIFIED',
                evidence_quote: 'LOT-UNVERIFIED',
                page_number: 2,
                reason: 'unverified_quote',
              },
            },
            model_interpretations: {
              complaint_type: {
                value: 'Secondary Packaging / Transit / Cold-Chain Excursion',
                source: 'llm_inferred',
              },
            },
            qa_assessment: {
              rubric_version: '1.0',
              category_code: 'PACKAGING_TRANSIT',
              category_label: 'Secondary Packaging / Transit / Cold-Chain Excursion',
              risk_severity: 'Major',
              uncertainty_level: 'high',
              signal_source: 'deterministic_plus_validated_llm_signals',
              contributing_factors: ['Base tier Minor; unverified batch escalated to Major.'],
              missing_data_impacts: ['Missing verified batch_lot_number.'],
              flags: { qc_review_required: true, manual_verification_required: true },
            },
          },
          chat_reply: 'Extracted product and defect description; batch candidate was quarantined.',
          warnings: ["Quarantined 'batch_lot_number': evidence quote did not match the source text."],
        })
      }

      if (String(url).includes('/save')) {
        savedUrls.push(String(url))
        if (savedUrls.length === 1) {
          return makeJsonResponse(
            { detail: { code: 'DATABASE_UNAVAILABLE', message: 'DB busy', retryable: true } },
            503
          )
        }
        return makeJsonResponse({
          id: savedUrls[0].split('/api/complaints/')[1].split('/save')[0],
          status: 'saved',
          product_name: 'Amoxicillin Capsules',
          complaint_description: 'Cracked outer blister pack observed on delivery.',
          risk_severity: 'Major',
          effective_severity: 'Major',
          qa_review_status: 'pending_qa_review',
          date_warnings: { complaint_date: "Preserved unparseable text 'Spring 2026'" },
        })
      }

      return makeJsonResponse({ items: [], total: 0, limit: 25, offset: 0 })
    })

    vi.stubGlobal('fetch', fetchMock)
    renderWithStore()

    // First copilot message fails with 503 + Retry button
    const chatInput = screen.getByLabelText(/Complaint text or correction instruction/i)
    await user.type(chatInput, 'Amoxicillin blister cracked')
    await user.click(screen.getByLabelText(/Send message to QualiLens Copilot/i))

    await waitFor(() => {
      expect(screen.getAllByText(/AI service is temporarily unavailable\./i).length).toBeGreaterThan(0)
      expect(screen.getAllByText('LLM_UNAVAILABLE').length).toBeGreaterThan(0)
    })

    // Click Retry -> succeeds with verified quote, quarantined batch, and warning
    await user.click(screen.getByRole('button', { name: /Retry/i }))

    await waitFor(() => {
      expect(screen.getByDisplayValue('Amoxicillin Capsules')).toBeInTheDocument()
      expect(screen.getByText(/Quarantined Candidates & Extraction Warnings/i)).toBeInTheDocument()
      expect(screen.getAllByText('LOT-UNVERIFIED').length).toBeGreaterThan(0)
      expect(screen.getByText(/Verified Source Quote · p\.2/i)).toBeInTheDocument()
      expect(screen.getByText('Model-Inferred')).toBeInTheDocument()
    })

    // Ensure quarantined batch_lot_number was NOT populated into the form input
    const batchInput = screen.getByLabelText(/Batch \/ Lot Number/i)
    expect(batchInput.value).toBe('')

    // Save attempt #1 fails with 503; retry reuses the exact same draft UUID
    await user.click(screen.getByRole('button', { name: /Commit to QMS Ledger/i }))
    await waitFor(() => {
      expect(screen.getByText('DATABASE_UNAVAILABLE')).toBeInTheDocument()
    })

    await user.click(screen.getByRole('button', { name: /Retry/i }))
    await waitFor(() => {
      expect(screen.getByText(/Saved to QMS Ledger/i)).toBeInTheDocument()
      expect(screen.getByText(/Preserved date warnings/i)).toBeInTheDocument()
    })

    expect(savedUrls.length).toBe(2)
    expect(savedUrls[0]).toBe(savedUrls[1])
  })

  it('handles ledger filters, synthetic badges, non-persisted provenance disclosure, and QA override validation/PATCH', async () => {
    const user = userEvent.setup({ delay: null })
    const cid = '11111111-2222-3333-4444-555555555555'
    let complaintRecord = {
      id: cid,
      status: 'saved',
      product_name: 'Synthetic Sterile Vial Product X',
      batch_lot_number: 'SYN-ANOM-VIAL-07',
      complaint_description: 'Broken sterile vial seal and particulate.',
      complaint_type: 'Contamination / Foreign Matter / Microbial',
      risk_severity: 'Major',
      recommended_action: 'Route to QC Unit.',
      risk_rationale: 'Preliminary Major.',
      qa_assessment: {
        rubric_version: '1.0',
        category_code: 'CONTAMINATION',
        category_label: 'Contamination / Foreign Matter / Microbial',
        uncertainty_level: 'elevated',
        contributing_factors: ['Particulate signal matched.'],
        missing_data_impacts: [],
        flags: { qc_review_required: true, potential_far_evaluation_needed: true },
        signal_source: 'deterministic_plus_validated_llm_signals',
      },
      qa_review_status: 'pending_qa_review',
      qa_reviewer_severity: null,
      qa_override_reason: null,
      effective_severity: 'Major',
      is_synthetic: true,
      synthetic_record_id: 'SYN-42-048313',
    }

    let auditLogs = [
      {
        id: 'a1',
        complaint_id: cid,
        field_name: 'status',
        old_value: null,
        new_value: 'saved',
        changed_at: '2026-11-26T20:00:00',
        actor: 'system',
      },
    ]

    const listRequests = []
    const fetchMock = vi.fn(async (url, init = {}) => {
      const sUrl = String(url)
      if (sUrl.includes('/api/complaints?')) {
        listRequests.push(sUrl)
        return makeJsonResponse({ items: [complaintRecord], total: 1, limit: 25, offset: 0 })
      }
      if (sUrl.endsWith(`/api/complaints/${cid}/audit`)) {
        return makeJsonResponse(auditLogs)
      }
      if (sUrl.endsWith(`/api/complaints/${cid}/qa-review`) && init.method === 'PATCH') {
        const body = JSON.parse(init.body)
        complaintRecord = {
          ...complaintRecord,
          qa_review_status: body.qa_review_status,
          qa_reviewer_severity: body.qa_reviewer_severity,
          qa_override_reason: body.qa_override_reason,
          effective_severity: body.qa_reviewer_severity || complaintRecord.risk_severity,
        }
        auditLogs = [
          ...auditLogs,
          {
            id: 'a2',
            complaint_id: cid,
            field_name: 'qa_reviewer_severity',
            old_value: null,
            new_value: body.qa_reviewer_severity,
            changed_at: '2026-11-26T20:05:00',
            actor: 'qa_reviewer_unauthenticated',
          },
        ]
        return makeJsonResponse(complaintRecord)
      }
      if (sUrl.endsWith(`/api/complaints/${cid}`)) {
        return makeJsonResponse(complaintRecord)
      }
      return makeJsonResponse({}, 404)
    })

    vi.stubGlobal('fetch', fetchMock)
    renderWithStore()

    // Navigate to QMS Complaint Ledger
    await user.click(screen.getByRole('button', { name: /QMS Complaint Ledger/i }))

    await waitFor(() => {
      expect(screen.getAllByText('Synthetic Sterile Vial Product X').length).toBeGreaterThan(0)
      expect(screen.getAllByText(/SYNTHETIC DEMO · SYN-42-048313/i).length).toBeGreaterThan(0)
    })

    // Filter by effective severity=Critical triggers server query param before pagination
    await user.selectOptions(screen.getByLabelText(/Effective Severity/i), 'Critical')
    await waitFor(() => {
      expect(listRequests.some((u) => u.includes('severity=Critical'))).toBe(true)
    })

    // Open record detail
    await user.click(screen.getAllByRole('button', { name: /Inspect \/ Review/i })[0])

    await waitFor(() => {
      expect(screen.getByText(/Provenance Scope Notice:/i)).toBeInTheDocument()
      expect(screen.getByText(/Synthetic Benchmark Record/i)).toBeInTheDocument()
      expect(screen.getByText('Authoritative: Preliminary Rubric Tier')).toBeInTheDocument()
    })

    // Attempt override without override reason -> blocked client-side
    await user.selectOptions(screen.getByLabelText(/QA Review Action \/ Status/i), 'qa_overridden')
    await user.selectOptions(screen.getByLabelText(/Human Reviewer Override Severity/i), 'Critical')
    await user.click(screen.getByRole('button', { name: /Submit QA Review Decision/i }))

    expect(
      screen.getByText(/A non-empty override reason is required whenever reviewer severity is supplied/i)
    ).toBeInTheDocument()

    // Enter reason and submit PATCH -> updates Effective Severity while preserving AI Preliminary
    await user.type(
      screen.getByLabelText(/Override Reason/i),
      'Broken sterile glass requires immediate critical quarantine.'
    )
    await user.click(screen.getByRole('button', { name: /Submit QA Review Decision/i }))

    await waitFor(() => {
      expect(screen.getByText(/QA review decision saved and recorded in the audit timeline/i)).toBeInTheDocument()
      expect(screen.getByText('Authoritative: Human QA Override')).toBeInTheDocument()
      expect(screen.getByText('Override: Critical')).toBeInTheDocument()
      expect(screen.getAllByText('qa_reviewer_unauthenticated').length).toBeGreaterThanOrEqual(1)
    })
  })

  it('validates and executes semantic complaint search and displays similarity, model provenance, and synthetic badges', async () => {
    const user = userEvent.setup({ delay: null })
    const matchId = '99999999-aaaa-bbbb-cccc-111111111111'

    const fetchMock = vi.fn(async (url, init = {}) => {
      if (String(url).includes('/api/complaints/search/semantic')) {
        const body = JSON.parse(init.body)
        expect(body.top_k).toBe(5)
        return makeJsonResponse({
          results: [
            {
              complaint_id: matchId,
              similarity_score: 0.540814,
              product_name: 'Synthetic Sterile Vial Product X',
              batch_lot_number: 'SYN-ANOM-VIAL-07',
              complaint_type: 'Contamination / Foreign Matter / Microbial',
              risk_severity: 'Critical',
              effective_severity: 'Critical',
              complaint_description: 'Broken sterile vial seal and foreign particulate.',
              is_synthetic: true,
              synthetic_record_id: 'SYN-42-048313',
              model_name: 'sentence-transformers/all-MiniLM-L6-v2',
              model_version: '1110a243fdf4706b3f48f1d95db1a4f5529b4d41',
            },
          ],
          total_returned: 1,
          model_name: 'sentence-transformers/all-MiniLM-L6-v2',
          model_version: '1110a243fdf4706b3f48f1d95db1a4f5529b4d41',
          vector_dimension: 384,
          latency_ms: 42.15,
        })
      }
      return makeJsonResponse({}, 404)
    })

    vi.stubGlobal('fetch', fetchMock)
    renderWithStore()

    await user.click(screen.getByRole('button', { name: /Semantic Retrieval/i }))

    // Empty query rejected before API call
    await user.click(screen.getByRole('button', { name: /Search Similar Complaints/i }))
    expect(screen.getByText(/Enter a search query with at least 2 characters/i)).toBeInTheDocument()

    // Execute valid query with top_k=5
    await user.type(
      screen.getByLabelText(/Natural-Language Defect \/ Narrative Query/i),
      'cracked glass vial particulate'
    )
    const topKInput = screen.getByLabelText(/Top-K Results/i)
    fireEvent.change(topKInput, { target: { value: '5' } })
    await user.click(screen.getByRole('button', { name: /Search Similar Complaints/i }))

    await waitFor(() => {
      expect(screen.getByText(/Similarity 54\.1%/i)).toBeInTheDocument()
      expect(screen.getByText(/42\.15 ms/i)).toBeInTheDocument()
      expect(screen.getByText(/SYNTHETIC DEMO · SYN-42-048313/i)).toBeInTheDocument()
    })
  })
})
