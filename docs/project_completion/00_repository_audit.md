# ArthAI — Phase Zero: Complete Repository Audit

**Audit Date**: 2027-01-01  
**Auditor**: Autonomous Engineering Agent  
**Repository**: `c:\shruti_materials\Projects\ArthAI`

---

## 1. Architecture Overview

ArthAI is a full-stack personal financial operating system for Indian households:
- **Backend**: FastAPI (`backend/app/main.py`), SQLAlchemy 2.0 Async (`asyncpg` for PostgreSQL/Supabase, `aiosqlite` for local unit tests), Pydantic v2, PyJWT, `httpx`, `pypdf`, `reportlab`.
- **Database**: PostgreSQL (Supabase) with SQL migrations in `database/migrations/` (`001` through `005`). Row Level Security (RLS) enforced via `current_setting('app.current_user_id', true)::uuid` in `003_row_level_security.sql`.
- **Frontend**: Next.js 16.2.10 (App Router, React 19, TypeScript, Tailwind CSS v4, Recharts, Framer Motion, Lucide Icons, `@supabase/ssr`).
- **AI & Financial Engines**: Deterministic engines in `backend/app/engine/` (`rules_engine.py`, `financial_diagnosis.py`, `goal_feasibility.py`, `simulation_engine.py`, `action_planning.py`, `cfo_orchestrator.py`, `llm_gateway.py`, `context_builder.py`, `intent_classifier.py`, `knowledge_engine.py`, `ingestion_engine.py`, `memory_engine.py`).

---

## 2. Existing Working Features

1. **Canonical Personal Financial State**: `IncomeSource`, `ExpenseCategory`, `Asset`, `Liability`, `Goal`, `Investment`, `Insurance`, `Subscription`, `FinancialProfile` in `backend/app/models/financials.py`.
2. **Document Intelligence & Human-in-the-Loop Evidence**: `Document`, `CandidateFinancialEntity` (`001_document_intelligence.sql`, `004_candidate_financial_entities.sql`), PDF parsing (`pypdf`), candidate extraction, approval/rejection/reconciliation.
3. **Deterministic Financial Health & Pulse**: `BusinessRuleEngine` (`rules_engine.py`) and `FinancialDiagnosisEngine` (`financial_diagnosis.py`) computing health scores, emergency runway, DTI, savings rate.
4. **Goal & Scenario Simulation**: `GoalFeasibilityEngine` (`goal_feasibility.py`) and `SimulationEngine` (`simulation_engine.py`) supporting `INCOME_CHANGE`, `EXPENSE_CHANGE`, `NEW_LIABILITY`, `ASSET_PURCHASE` without mutating DB.
5. **AI CFO v1**: `CFOOrchestrator` (`cfo_orchestrator.py`) with `CAPABILITY_REGISTRY` (read-only), `IntentClassifier`, `ContextBuilder`, and `LLMGateway` (`llm_gateway.py`) supporting Gemini/Groq/OpenRouter/OpenAI-compatible providers with deterministic fallback.
6. **Economic Intelligence Data Model (Stage F1)**: `backend/app/models/economic.py` + `database/migrations/005_economic_intelligence_data_model.sql` + `backend/tests/test_stage_f1_economic_models.py` (all 7 tables: `external_sources`, `economic_observations`, `inflation_observations`, `cost_index_observations`, `gdp_observations`, `interest_rate_observations`, `tax_rule_versions`).
7. **Frontend App**: Landing, Auth (`/login`, `/register`), `/dashboard`, `/decision-simulation`, `/tax-regime-planner`, `/gold-asset-tracking`, `/learn`, `/notifications`, `/about`, `/careers`, `/contact`, `/privacy`, `/security`, `/onboarding`.

---

## 3. Incomplete Features & Gaps

1. **Phase F2 — Real Economic Data Ingestion**: No source adapters (MoSPI, RBI, CBDT/ITD, IMF/World Bank), no raw source preservation, no ingestion audit log, no scheduled/admin-triggered ingestion pipeline.
2. **Phase F3 — Economic Intelligence & Inflation Engine**: No historical YoY/MoM inflation service, no category-specific inflation model, no spending-weighted personal inflation calculator, no economic regime classifier.
3. **Phase F4 — Financial Forecasting Engine**: No time-varying inflation future cost estimator, no housing/loan affordability holistic model, no retirement corpus/longevity model, no documented `CONSERVATIVE`/`BASE`/`OPTIMISTIC` scenario engine with uncertainty ranges.
4. **Phase F5 — Versioned Indian Taxation Engine**: `tax_rules.json` is a static unversioned JSON blob; `TaxRuleVersion` table exists from F1 but has no seeded/versioned rules, no deterministic tax calculator (slabs, rebate u/s 87A, marginal relief, surcharge, 4% cess, Old vs New regime comparison, FY/AY versioning).
5. **Phase F6 — Complete RAG & Embeddings**: `002_document_rag.sql` enables `pgvector` on `document_chunks`, but there is no production embedding pipeline, no external knowledge corpus ingestion, no hybrid (semantic + lexical + metadata + temporal) retrieval, and no RAG evaluation suite.
6. **Phase F7/F8 — Production LLM & AI CFO v2**: `CFOOrchestrator` does not yet orchestrate economic context, personal inflation, forecasting, tax engine, or RAG retrieval with grounded citations.
7. **Phase F9 — Prediction Validation & Model Governance**: No forecast record persistence or MAE/RMSE/MAPE/Bias evaluation framework.
8. **Phase F10 — Data Quality & Operational Admin**: No admin operational endpoints for source availability, ingestion jobs, RAG/embedding status, or tax-rule version status.
9. **Phase F11 — Frontend Integration**: New intelligence modules (inflation, forecasting, versioned tax, AI CFO v2 sources/explanations) need clean integration into existing pages.

---

## 4. Known Bugs & Test Observations

- **Backend `pytest` baseline**: 26 passed (SQLite/in-memory unit tests: `test_llm_gateway.py`, `test_reasoning.py`, `test_stage_f1_economic_models.py`, etc.), 39 failed due to `socket.gaierror` when attempting to connect to remote Supabase PostgreSQL from inside the sandboxed environment (no network access).
- **Pydantic v2 deprecation warnings**: `backend/app/schemas/financials.py` uses class-based `Config` instead of `ConfigDict` (non-blocking, 18 warnings).
- **PyJWT warning**: Test JWT secret is 29 bytes (< 32 bytes recommended for HS256).

---

## 5. Existing Data Models & Financial Formulas

- **Models**: `backend/app/models/financials.py` (personal tenant-owned) and `backend/app/models/economic.py` (public economic reference data).
- **Formulas**: EMI, DTI, emergency fund months, savings rate, net worth, goal SIP/corpus gap in `rules_engine.py`, `goal_feasibility.py`, `simulation_engine.py`.

---

## 6. Security & Deployment Observations

- **Security**: RLS enforced on personal tables (`003_row_level_security.sql`). `AI CFO` is read-only (`CAPABILITY_REGISTRY`). API keys are server-side in `backend/app/config.py`.
- **Deployment**: `docs/deployment_checklist.md` exists; `PRODUCTION_DEPLOYMENT_GUIDE.md` and `docs/project_completion/` need to be created.

---

## 7. Recommended Implementation Sequence

Follow the Mandate Priority Order:
1. **F1** (Verify & finalize) → **F2** (Economic Data Ingestion) → **F3** (Economic & Inflation Engine) → **F4** (Forecasting & Scenario Engine) → **F5** (Versioned Indian Tax Engine) → **F6** (RAG & Embeddings) → **F7 & F8** (LLM Gateway & AI CFO v2) → **F9** (Prediction Validation & Governance) → **F10** (Operational Admin) → **F11** (Frontend Integration) → **F12 & F13** (Security & E2E Testing) → **F14 & F15** (Deployment Readiness & Documentation).
