# QualiLens Frontend

Web interface for **QualiLens** — Evidence-Grounded Pharmaceutical Quality Intelligence Platform (Decision Support Only).

## Overview

The QualiLens frontend is built with React 19, Redux Toolkit, Vite 8, and Tailwind CSS 4 across three integrated workspace sections (`#intake`, `#ledger`, `#search`):

- **Intake & Copilot (`#intake`)**: Dual-panel intake workbench with drag-and-drop `.pdf`, `.txt`, and `.eml` upload (`FileUploadZone`), conversational extraction and edit-delta corrections (`CopilotChat`), per-field verbatim source quotes/`[PAGE N]` indicators, Option A quarantined `unverified_candidates` & warnings, model-inferred vs. source-fact labeling, manual required-field editing, preliminary `QARiskPanel`, and idempotent QMS save (`POST /api/complaints/{id}/save`).
- **QMS Complaint Ledger (`#ledger`, `#ledger/:id`)**: Server-side paginated and filterable complaint ledger (`q`, `status`, effective `severity`, `qa_review_status`, real vs. synthetic dataset scope) plus complaint detail view showing persisted `qa_assessment`, separate AI preliminary vs. human override vs. effective severity cards, controlled `PATCH /api/complaints/{id}/qa-review` controls, and chronological `ComplaintAuditLog` history.
- **Semantic Retrieval (`#search`)**: Vector similarity search (`POST /api/complaints/search/semantic`) against PostgreSQL `pgvector` with top-K (`1–50`), product/batch/status filters, synthetic demo toggle & persistent `SYNTHETIC DEMO` badges, returned model/revision/dimension/latency metadata, and direct deep-linking to complaint detail.

## Tech Stack

- **Framework**: React 19
- **State Management**: Redux Toolkit (`@reduxjs/toolkit`, `react-redux`)
- **Build Tool**: Vite 8
- **Styling & Icons**: Tailwind CSS 4, Lucide React
- **Lint & Testing**: `oxlint`, Vitest, React Testing Library, `@testing-library/jest-dom`, `jsdom`

## Development Setup & Verification

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

Run checks:

```powershell
npm run lint
npm test
npm run build
```

The frontend runs locally at `http://localhost:5173` and connects to `VITE_API_BASE_URL` (default `http://localhost:8000`).
