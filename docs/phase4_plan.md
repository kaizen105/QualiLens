# Phase 4 Plan: Pharmaceutical QA Grounding and Explainable Complaint Risk Assessment

**Status:** PLAN ONLY — Awaiting approval before modifying any application code, tests, database models, or migrations.  
**Goal:** Replace LLM-invented risk severity (`Minor`/`Major`/`Critical`) and unconstrained free-text `complaint_type` strings with a deterministic, explainable pharmaceutical QA classification taxonomy and preliminary risk triage engine—clearly separating verified source facts, LLM signal proposals, and deterministic QA decision support while keeping human QA review authoritative.

---

## 1. Current-State Findings (Code Inspection)

### A. Extraction Fields & Evidence/Provenance Structures
- **`backend/app/graph/state.py:37-44`:** Phase 3 separates `field_evidence` (Option A verified quotes + `page_number` + `evidence_status`) and `unverified_candidates` (quarantined fields) from `model_interpretations`.
- **`backend/app/graph/extraction_schemas.py:7-19`:** Defines the 11 `SOURCE_FACT_FIELDS` (`complaint_source`, `customer_name`, `product_name`, `product_strength_grade`, `batch_lot_number`, `manufacturing_date`, `expiry_date`, `quantity_affected`, `quantity_unit`, `complaint_date`, `complaint_description`).
- **`backend/app/graph/nodes.py:254-261`:** `suggested_complaint_type` from `ComplaintExtractionEnvelope` is copied into top-level `complaint_type` and `model_interpretations["complaint_type"]`. There is **no** controlled category taxonomy and **no** extraction of structured defect/safety signals (e.g., contamination, sterility breach, mix-up, adverse event).

### B. `risk_assessment` & `completeness` Handling in Graph Nodes
- **`backend/app/graph/nodes.py:345-397` (`risk_assessment_node`):**
  - Invokes the LLM via `RISK_SYSTEM_PROMPT` / `RISK_USER_PROMPT` (`backend/app/graph/prompts.py:107-123`) and validates `RiskAssessmentOutput` (`backend/app/graph/extraction_schemas.py:86-98`).
  - The LLM itself picks `"Minor"`, `"Major"`, or `"Critical"`, writes `recommended_action`, and writes `risk_rationale`. There is **zero** deterministic logic, **zero** scoring rubric, and **zero** explicit accounting for missing traceability fields or conflicting/quarantined evidence.
  - Note: Phase 1 partial-failure fallback (`nodes.py:362-379`) sets `risk_severity="Unavailable"`, `RISK_UNAVAILABLE_ACTION`, and `RISK_UNAVAILABLE_RATIONALE` if the LLM call fails.
- **`backend/app/graph/nodes.py:400-409` & `backend/app/graph/grounding.py:189-208` (`completeness_check_node`):**
  - Deterministically checks only 3 fields (`product_name`, `batch_lot_number`, `complaint_description`). Does not check complainant traceability (`customer_name` / `complaint_source`) or link missing data to risk uncertainty.

### C. Persistence, API Contracts & Frontend Risk Fields
- **`backend/app/models/complaint.py:50-66`:** `Complaint` stores `complaint_type`, `initial_severity` (unused), `priority` (unused), `risk_severity`, `recommended_action`, `risk_rationale`, `completeness_check`, and `date_warnings`.
- **`backend/app/models/schemas.py:50-63` (`ComplaintCreate`):** Accepts `complaint_type`, `initial_severity`, `priority`, `risk_severity` (`Minor | Major | Critical | Unavailable`), `recommended_action`, `risk_rationale`, and `completeness_check`, using `ConfigDict(extra="ignore")`.
- **`backend/app/models/complaint.py:69-91` (`ComplaintAuditLog`):** Append-only audit table recording `actor="system"` creation events; line 74 explicitly disclaims 21 CFR Part 11 electronic-signature compliance. No other regulatory or QA references exist anywhere in `backend/` or `frontend/src/`.
- **`frontend/src/components/ComplaintForm/RiskAssessmentPanel.jsx:9-68` & `ComplaintForm.jsx:150-154`:** Renders read-only `severity`, `action`, and `rationale` inputs. Does not yet display human QA review/override state (frontend UI updates remain in Phase 7).

---

## 2. Proposed QA Workflow & Responsibility Boundaries

```mermaid
flowchart LR
    Facts["1. Verified Source Facts\n(Phase 3 Option A Quotes)"] --> Signals["2. LLM Signal & Category Proposal\n(Inferred Defect Signals + Evidence Quotes)"]
    Facts --> Rubric["3. Deterministic QA Engine\n(Taxonomy + ICH Q9-Informed Rubric)"]
    Signals -->|Validated & Verified| Rubric
    Rubric --> Output["4. Explainable Preliminary Triage\n(Severity + Action + Rationale + Flags)\nreview_status = 'pending_qa_review'"]
    Output --> Human["5. Human QA Specialist / QC Unit\n(Authoritative Review, Override & Disposition)"]
```

### Explicit Responsibility Boundaries
1. **Source Facts (Deterministic Extraction + Option A Verification):** The 11 extracted complaint fields, verified against verbatim source quotes (`field_evidence`).
2. **Model Interpretations (LLM Proposals Only):** The LLM proposes a `suggested_category` (from the controlled taxonomy) and structured boolean defect/safety signals (`qa_signals`) with supporting verbatim quotes from the complaint text. The LLM **no longer assigns** `risk_severity`, `recommended_action`, or final `risk_rationale`.
3. **Deterministic QA Decision Support (`backend/app/qa/`):** Pure Python deterministic code classifies the canonical complaint category, computes the preliminary risk severity (`Minor` / `Major` / `Critical`), constructs the explainable factor breakdown (`qa_assessment`), maps deterministic recommended triage actions, and raises regulatory-review flags.
4. **Human Authority Boundary:** Every output is explicitly marked `review_status = "pending_qa_review"`. The system **never** closes investigations, **never** makes batch disposition decisions (release/reject/quarantine finality/recall), and **never** files regulatory reports automatically. Human QA can optionally record a severity override + reason when saving.

---

## 3. Proposed Complaint Taxonomy & Classification Rules

### Practical Product-Quality Complaint Taxonomy (11 Canonical Categories)
Defined in `backend/app/qa/taxonomy.py` as a strict `Enum` / registry with deterministic keyword & signal rules:

| Canonical Category Code | Label | Typical Defect Examples | Base Risk Tier |
|---|---|---|---|
| `CONTAMINATION_FOREIGN_MATTER` | Contamination / Foreign Matter / Microbial | Particulate matter, visible mold, microbial contamination, foreign object inside dosage form | `Critical` |
| `STERILITY_CONTAINER_CLOSURE` | Sterility / Container-Closure Integrity | Broken sterile vial/blister seal, cracked ampoule, compromised sterility barrier | `Critical` |
| `PRODUCT_MIXUP_MISLABELING` | Product Mix-Up / Mislabeling | Wrong tablet/strength in bottle, mismatched lot/expiry label, wrong leaflet | `Critical` |
| `COUNTERFEIT_TAMPERING` | Suspected Counterfeit / Tampering | Broken tamper-evident seal, altered packaging, suspected diversion | `Critical` |
| `ADVERSE_EVENT_SAFETY` | Adverse Event / Safety Overlap | Patient harm, unexpected reaction, hospitalization, lack of therapeutic effect | `Critical` |
| `STABILITY_POTENCY_DEFECT` | Chemical / Physical Stability or Potency | Discoloration, odor, clumping, precipitation, melting, OOS assay/dissolution | `Major` |
| `PHYSICAL_DOSAGE_DEFECT` | Physical / Dosage-Form Defect | Chipped/broken tablets, empty capsules, leaking non-sterile bottle/dropper | `Major` |
| `PACKAGING_LABEL_LEGIBILITY` | Primary Packaging / Label Legibility | Torn label (correct product), smudged lot/expiry print, minor blister scuff | `Major` |
| `LOGISTICS_TRANSIT_STORAGE` | Secondary Packaging / Transit / Excursion | Crushed outer shipper carton, outer box water damage, shipping temp excursion | `Minor` *(escalates to `Major` if cold-chain excursion or primary pack damaged)* |
| `DOCUMENTATION_INQUIRY` | Documentation / Supply / General Inquiry | Missing CoA, general product question without quality defect | `Minor` |
| `UNCLASSIFIED_REVIEW_REQUIRED` | Unclassified / Needs QA Review | Ambiguous description or conflicting signals | `Major` *(conservative fallback)* |

### Classification Rules & MedDRA Boundary
1. **Deterministic Signal Precedence:** The LLM proposes `proposed_category` and boolean `qa_signals` (each signal backed by a verified quote or verified against `complaint_description`). Deterministic Python rules cross-check `qa_signals` and canonical keywords in verified `complaint_description` so the highest-severity applicable category wins (e.g., `"broken blister seals"` + `"sterility"` -> `STERILITY_CONTAINER_CLOSURE`, never downgraded by LLM phrasing).
2. **MedDRA Relevance & Licensing Boundary:**
   - MedDRA (developed by ICH, maintained by MSSO) is **not** bundled, and QualiLens does **not** assume an MSSO subscription license.
   - While Form FDA 3331a (Field 12) encourages MedDRA terms for Field Alert Reports and MedDRA is standard for Adverse Drug Experiences (ADEs), MedDRA alone is not a complete manufacturing defect / CAPA / packaging taxonomy.
   - When safety/ADE signals appear (`adverse_event_mentioned` or `patient_harm_reported`), QualiLens sets `requires_pharmacovigilance_review = True` and populates a `meddra_coding_note` indicating that qualified PV/medical personnel should apply licensed MedDRA coding if safety reporting applies.

---

## 4. Proposed Deterministic Risk Rubric (`backend/app/qa/risk_rubric.py`)

> **Design Note:** This rubric is a **QualiLens internal preliminary triage design choice** informed by ICH Q9(R1) risk-based principles (minimizing scoring subjectivity and matching review formality to risk). It is **not** an agency-mandated formula.

### Rubric Inputs
1. **Verified Extracted Facts:** `product_name`, `batch_lot_number`, `quantity_affected`, `quantity_unit`, `complaint_description`, `customer_name`, `complaint_source`, `manufacturing_date`, `expiry_date`.
2. **Canonical Category & Verified QA Signals:**
   - `contamination_or_foreign_matter`
   - `sterility_or_closure_compromised`
   - `mixup_or_mislabeling`
   - `tampering_or_counterfeit`
   - `adverse_event_or_patient_harm`
   - `stability_or_physical_change` (e.g., discoloration, odor)
   - `cold_chain_or_storage_excursion`
   - `multi_unit_or_systemic_scope` (e.g., `quantity_affected >= 100` or verified mention of hospital/distributor bulk lot)
3. **Data Quality & Uncertainty Signals:**
   - `missing_critical_traceability`: `product_name is None` or `batch_lot_number is None` or `complaint_description is None`
   - `has_unverified_candidates`: non-empty `unverified_candidates` from Phase 3 Option A
   - `has_date_warnings` or `has_prompt_injection_warning`

### Deterministic Scoring & Escalation Rules
- **Base Severity Tier from Canonical Category:**
  - `Critical` categories (`CONTAMINATION_FOREIGN_MATTER`, `STERILITY_CONTAINER_CLOSURE`, `PRODUCT_MIXUP_MISLABELING`, `COUNTERFEIT_TAMPERING`, `ADVERSE_EVENT_SAFETY`) -> **`Critical`** (score `3`).
  - `Major` categories (`STABILITY_POTENCY_DEFECT`, `PHYSICAL_DOSAGE_DEFECT`, `PACKAGING_LABEL_LEGIBILITY`, `UNCLASSIFIED_REVIEW_REQUIRED`) -> **`Major`** (score `2`).
  - `Minor` categories (`LOGISTICS_TRANSIT_STORAGE`, `DOCUMENTATION_INQUIRY`) -> **`Minor`** (score `1`).
- **Deterministic Escalation Modifiers (Can Escalate, Never Silently Downgrade):**
  1. **Systemic / Bulk Scope Escalation:** If base tier is `Minor` and (`quantity_affected >= 100` or `cold_chain_or_storage_excursion` or `multi_unit_or_systemic_scope`), escalate `Minor -> Major`.
  2. **Conflicting / Unverified Evidence Guard:** If `has_unverified_candidates` or `has_prompt_injection_warning` is True and base tier was `Minor`, escalate `Minor -> Major` and set `requires_manual_qa_verification = True`.
  3. **Missing Data Handling (No Silent Downgrade):** Missing `batch_lot_number`, `quantity_affected`, or `expiry_date` **never** lowers risk. Instead, it sets `uncertainty_level = "high"` (or `"elevated"`), appends explicit items to `missing_data_impacts` (e.g., `"Missing batch_lot_number prevents lot-scope containment"`), and adds a verification step to `recommended_action`.
- **Deterministic Outputs:**
  - `risk_severity`: `"Critical"` | `"Major"` | `"Minor"`
  - `recommended_action`: Deterministically selected from `(risk_severity, category_code, flags)` — e.g.:
    - `Critical` + contamination/sterility/mix-up: `"Escalate to QC Unit immediately; evaluate lot quarantine and 3-day Field Alert Report (21 CFR 314.81) applicability"`
    - `Critical` + adverse event: `"Escalate immediately to Pharmacovigilance & QC Unit for safety and product-quality evaluation"`
    - `Major` + stability/physical: `"Route to QC Unit review under 21 CFR 211.198; evaluate § 211.192 investigation and retain-sample check"`
    - `Minor`: `"Log complaint in QMS file and monitor for recurring batch/product trends"` (plus traceability follow-up suffix if batch missing).
  - `risk_rationale`: Deterministic multi-part explanation citing: (1) assigned category, (2) verified signals & quotes, (3) escalation triggers, (4) missing/conflicting evidence caveats, and (5) `"Preliminary automated triage only; requires human QA review."`
  - `qa_assessment` (structured dictionary): `rubric_version="1.0"`, `category_code`, `category_label`, `risk_severity`, `uncertainty_level`, `contributing_factors`, `missing_data_impacts`, `flags` (`qc_review_required`, `potential_far_evaluation_needed`, `pv_safety_review_needed`, `manual_verification_required`), `meddra_coding_note`, `review_status="pending_qa_review"`, `regulatory_references`.

---

## 5. Authoritative Regulatory & Standards References (Verified)

| Source | Type | Verified Scope / Topic | How QualiLens Uses It (Without Claiming Compliance) |
|---|---|---|---|
| **21 CFR § 211.198** (*Complaint files*, eCFR) | **Binding US CGMP Regulation** | Written procedures; QC unit review of complaints involving possible specification failure; investigation decision under **§ 211.192**; ADE review; written record contents & retention. | Grounds `completeness_check` (product/strength, lot, complainant, nature of complaint) and sets `qc_review_required` advisory flags. |
| **21 CFR § 211.192** (*Production record review*, eCFR) | **Binding US CGMP Regulation** | Thorough investigation of unexplained discrepancies or batch specification failures. | Referenced in `Major`/`Critical` recommended next actions as an evaluation prompt for QC personnel. |
| **21 CFR § 314.81(b)(1)** (*Field Alert Reports*, eCFR) & **Form FDA 3331a** | **Binding US NDA/ANDA Regulation** | 3-working-day FDA reporting for mix-ups, bacteriological contamination, significant chemical/physical deterioration, or distributed-batch specification failures. | Triggers `potential_far_evaluation_needed` advisory flag on relevant `Critical`/`Major` categories so QA evaluates timeliness promptly. |
| **ICH Q9(R1)** (*Quality Risk Management*, 2023) | **Authoritative Guidance (Non-binding)** | Reducing subjectivity in risk scoring; formality commensurate with risk; product availability considerations. | Motivates replacing arbitrary LLM severity text with a deterministic, transparent scoring rubric. |
| **ICH Q10** (*Pharmaceutical Quality System*) | **Authoritative Guidance (Non-binding)** | CAPA, product quality monitoring, and management review across product lifecycle. | Motivates structured defect categorization and auditability across intake workflows. |
| **MedDRA** (ICH / MSSO; referenced in **Form FDA 3331a Field 12**) | **Licensed Terminology Standard** | Standardized coding for adverse drug reactions and quality issue terms. | Referenced *only* via `meddra_coding_note` when ADE/safety overlap is detected; no bundled dictionary or license assumed. |

---

## 6. Proposed Schema & API Changes

1. **Graph State (`backend/app/graph/state.py`):**
   - Add `qa_assessment: Optional[Dict[str, Any]]` and `qa_signals: Optional[Dict[str, Any]]`.
   - Keep `complaint_type` (populated with canonical category label), `risk_severity`, `recommended_action`, `risk_rationale` at top level for 100% compatibility with Phase 2 and `RiskAssessmentPanel.jsx`.
2. **Persistence & Schemas (`complaint.py`, `schemas.py`, `routes.py`, Alembic `0002_phase4_qa_grounding.py`):**
   - Add nullable columns to `complaints`:
     - `qa_assessment` (`JSON`, nullable=True) — persists the deterministic rubric breakdown and regulatory advisory flags.
     - `qa_review_status` (`String(50)`, nullable=False, server_default `"pending_qa_review"`) — tracks human QA review status (`pending_qa_review`, `qa_reviewed`, `qa_overridden`).
     - `qa_reviewer_severity` (`String(50)`, nullable=True) — optional human QA override severity (`Minor`, `Major`, `Critical`).
     - `qa_override_reason` (`String`, nullable=True) — required by Pydantic validator if `qa_reviewer_severity` is supplied!
   - Backward compatibility: All new fields on `ComplaintCreate` and `ComplaintResponse` default cleanly (`qa_review_status` defaults to `"pending_qa_review"`, others `None`), so all existing Phase 2 tests and `ComplaintForm.jsx` payloads continue working with zero breakage.
   - Audit trail: If `qa_reviewer_severity` / `qa_override_reason` are saved, `ComplaintAuditLog` records them in the same atomic transaction.

---

## 7. File-by-File Implementation Plan

1. **`backend/app/qa/__init__.py` (new)** & **`backend/app/qa/taxonomy.py` (new):** Canonical complaint categories, deterministic keyword/signal classifier, and MedDRA/PV boundary helper.
2. **`backend/app/qa/risk_rubric.py` (new):** Deterministic risk evaluation engine (`evaluate_qa_risk(...)`), missing-data/conflict handling, explainable rationale builder, and regulatory advisory flag mapping.
3. **`backend/app/graph/extraction_schemas.py`:** Add `QASignalProposal` schema (`extra="forbid"`) for structured defect/safety signal extraction (replacing LLM risk-severity invention).
4. **`backend/app/graph/prompts.py`:** Update `RISK_SYSTEM_PROMPT` / `RISK_USER_PROMPT` (or rename to `QA_SIGNAL_SYSTEM_PROMPT` while keeping compatibility) so the LLM proposes verified defect/safety signals + canonical category hint instead of inventing `Minor`/`Major`/`Critical`.
5. **`backend/app/graph/state.py`:** Add `qa_signals` and `qa_assessment` fields to `ComplaintState`.
6. **`backend/app/graph/nodes.py`:**
   - Update `risk_assessment_node` to: (a) optionally call LLM for structured `qa_signals` (if LLM fails, fall back cleanly to deterministic text/keyword signals with a warning rather than losing deterministic triage, OR mark signal-extraction partial warning while still running deterministic rubric on verified facts!), and (b) run deterministic `classify_complaint(...)` + `evaluate_qa_risk(...)`!
   - Update `completeness_check_node` in `grounding.py` to include complainant traceability awareness (`customer_name` / `complaint_source`) alongside the 3 critical fields.
7. **`backend/app/models/complaint.py` & `backend/app/models/schemas.py` & `backend/app/api/routes.py`:** Add `qa_assessment`, `qa_review_status`, `qa_reviewer_severity`, `qa_override_reason` (enforcing `qa_override_reason` when `qa_reviewer_severity` is set).
8. **`backend/migrations/versions/0002_phase4_qa_grounding.py` (new):** Safe idempotent Alembic migration adding the 4 nullable/defaulted QA columns to `complaints`.
9. **`backend/tests/test_qa_rubric.py` (new) & `backend/tests/test_qa_pipeline_integration.py` (new):** Comprehensive unit + integration tests (mocked LLM + isolated SQLite DB).
10. **`docs/CHECKLIST.md`:** Update Phase 4 entries after verification.

---

## 8. Test Plan (Mocked LLM & Isolated SQLite DB)

### `backend/tests/test_qa_rubric.py`
1. `test_taxonomy_classifies_critical_contamination_sterility_mixup_counterfeit_adverse_event` — proves deterministic classification across all critical categories and verifies `potential_far_evaluation_needed` / `pv_safety_review_needed` / `meddra_coding_note`.
2. `test_taxonomy_prevents_llm_downgrade_when_verified_text_has_critical_signal` — proves deterministic rules override an understated LLM category proposal (e.g., `"broken sterile seals"` cannot stay `LOGISTICS_TRANSIT_STORAGE`).
3. `test_risk_rubric_boundaries_minor_major_critical` — proves exact deterministic tier assignment and scope escalation (`quantity_affected >= 100` or cold-chain excursion escalates `Minor -> Major`).
4. `test_missing_traceability_never_downgrades_risk_and_records_impact` — proves missing `batch_lot_number` sets `uncertainty_level="high"`, adds `missing_data_impacts`, and includes follow-up in `recommended_action`.
5. `test_conflicting_or_unverified_evidence_prevents_minor_tier_and_flags_manual_review` — proves quarantined `unverified_candidates` or prompt-injection warnings escalate `Minor -> Major` and set `manual_verification_required=True`.
6. `test_rubric_explanation_cites_verified_factors_and_human_review_disclaimer` — proves `risk_rationale` and `qa_assessment` explain every factor and set `review_status="pending_qa_review"`.
7. `test_invalid_or_unsupported_qa_inputs_handled_safely` — proves empty/unknown signals or malformed signal dicts fall back safely to `UNCLASSIFIED_REVIEW_REQUIRED` (`Major`) without crashing.

### `backend/tests/test_qa_pipeline_integration.py` (MOCKED LLM + Isolated SQLite)
8. `test_graph_runs_deterministic_qa_scoring_end_to_end_MOCKED` — proves `complaint_graph.invoke` separates verified facts, LLM signal proposals, and deterministic `qa_assessment`.
9. `test_graph_llm_signal_failure_still_computes_deterministic_fallback_rubric_with_warning_MOCKED` — proves if signal LLM fails post-extraction, deterministic keyword/fact scoring still runs with a warning (or clearly flags signal-LLM unavailability).
10. `test_save_complaint_with_human_qa_override_requires_reason_and_audits_MOCKED_DB` — proves `qa_reviewer_severity` without `qa_override_reason` returns `422`; with reason returns `200` and logs audit entries.
11. `test_alembic_0002_migration_upgrades_cleanly_MOCKED_DB` — proves `0001 -> 0002` upgrade preserves existing rows and adds the 4 QA columns.

---

## 9. Compatibility, Migration & Rollback Risks

| Risk | Mitigation |
|---|---|
| **Breaking Phase 2 `/save` or Phase 3 tests** | Keep `risk_severity`, `recommended_action`, `risk_rationale`, `complaint_type` as top-level fields with exact compatible types (`Minor|Major|Critical|Unavailable`), and make new QA columns optional/defaulted in `ComplaintCreate`. |
| **Alembic `0002` migration on existing SQLite/Postgres DB** | Inspect columns before `add_column`; provide clean `downgrade()` dropping only the 4 added columns. |
| **Over-claiming regulatory compliance in strings/docs** | Every regulatory note uses advisory phrasing (*"evaluate applicability under..."*, *"preliminary decision support only"*); zero compliance claims. |

---

## 10. Explicit Out-of-Scope Items

- Embeddings, `pgvector`, semantic search, Dagster orchestration, 50,000-record synthetic data (Phase 5)
- Evaluation benchmarks & trend/analytics dashboards (Phase 6)
- Frontend UI changes to render `qa_assessment` / override controls (Phase 7)
- Authentication, RBAC, e-signatures, or deployment hardening (Phase 8)
- Automated batch disposition, investigation closure, or automated FDA FAR submission.

---

## 11. Decisions Requiring Your Approval

1. **DB persistence of QA fields in Phase 4:** Confirm adding `qa_assessment`, `qa_review_status`, `qa_reviewer_severity`, and `qa_override_reason` to `complaints` via Alembic migration `0002` in Phase 4 (optional/nullable so Phase 2 callers stay 100% compatible).
2. **Post-extraction signal LLM failure behavior:** If extraction succeeds and the optional LLM signal-extraction step fails, should `risk_assessment_node` (a) run the deterministic rubric using verified extracted text/keywords alone and append a warning that LLM signal enrichment was unavailable, or (b) mark `risk_severity="Unavailable"` as in Phase 1? *(Recommendation: **(a)** — deterministic fallback on verified text with an explicit warning gives QA immediate deterministic triage while staying honest about the degraded LLM step.)*
3. **Human override validation:** Confirm requiring a non-empty `qa_override_reason` (`422` if omitted) whenever `qa_reviewer_severity` is provided on `POST /save`.
