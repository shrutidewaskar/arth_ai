# ArthAI — Stage F1: Economic Intelligence Data Model

## 1. Existing Architecture Inspected

Prior to adding new tables, the backend architecture was inspected thoroughly:
- **Backend Stack**: FastAPI, SQLAlchemy Async, PostgreSQL (Supabase), Alembic/SQL migrations in `database/migrations/`.
- **Existing Models**: All existing models in `backend/app/models/financials.py` (`IncomeSource`, `ExpenseCategory`, `Asset`, `Liability`, `Goal`, `Investment`, `Insurance`, `Subscription`, `Document`, `CandidateFinancialEntity`, `AIMemory`, `Conversation`, `Message`, `AIInsight`, `DecisionSimulation`) represent **tenant-owned personal financial data** bound to `user_id`.
- **Existing Document Provenance**: Migration `001_document_intelligence.sql` and `004_candidate_financial_entities.sql` establish document provenance (`document_id`, `source_page`, `confidence`, `suggested_data`).
- **pgvector Extension**: Already enabled in Migration `002_document_rag.sql` on `document_chunks`.
- **Tax Rules State**: Stored as a static, unversioned JSON blob in `backend/app/knowledge/tax_rules.json` and consumed by `backend/app/engine/knowledge_engine.py`.
- **Row Level Security (RLS)**: Migration `003_row_level_security.sql` enforces strict tenant isolation on personal financial tables using `current_setting('app.current_user_id', true)::uuid`.

---

## 2. Models Discovered vs. Created

- **Discovered**: No external economic observation or institutional source registry existed prior to Stage F1.
- **Created**:
  1. `ExternalSource` (`external_sources`)
  2. `EconomicObservation` (`economic_observations`)
  3. `InflationObservation` (`inflation_observations`)
  4. `CostIndexObservation` (`cost_index_observations`)
  5. `GDPObservation` (`gdp_observations`)
  6. `InterestRateObservation` (`interest_rate_observations`)
  7. `TaxRuleVersion` (`tax_rule_versions`)

---

## 3. Schema Summary

### A. `external_sources`
Tracks the primary institutional origin and authority tier of external data.
- **Fields**:
  - `id`: UUID (Primary Key)
  - `name`: VARCHAR(255) UNIQUE NOT NULL (e.g., "MoSPI", "Reserve Bank of India")
  - `organization`: VARCHAR(255) NOT NULL
  - `source_type`: `SourceType` Enum (`OFFICIAL_GOVERNMENT`, `REGULATOR`, `INTERNATIONAL_ORGANIZATION`, `INSTITUTIONAL_RESEARCH`, `MARKET_DATA`, `NEWS`, `SECONDARY_RESEARCH`, `OTHER`)
  - `url`: VARCHAR(1024)
  - `country`: VARCHAR(10) DEFAULT 'IND'
  - `reliability_tier`: `ReliabilityTier` Enum (`TIER_1_OFFICIAL`, `TIER_2_INSTITUTIONAL`, `TIER_3_SECONDARY`, `TIER_4_UNVERIFIED`)
  - `metadata_info`: JSONB
  - `created_at`, `updated_at`: TIMESTAMP WITH TIME ZONE

### B. `economic_observations`
Generic time-series observation table for broad macroeconomic metrics (unemployment, forex reserves, trade deficit, etc.).
- **Fields**:
  - `id`: UUID (Primary Key)
  - `source_id`: UUID REFERENCES `external_sources(id)` ON DELETE RESTRICT
  - `indicator`: VARCHAR(100) (e.g. `cpi_headline`, `forex_reserves`)
  - `value`: NUMERIC(18, 6)
  - `unit`: VARCHAR(50) (`PERCENTAGE`, `INR_CRORE`, `USD_MILLION`)
  - `geography`: VARCHAR(100) DEFAULT 'IN'
  - `frequency`: VARCHAR(50) (`MONTHLY`, `QUARTERLY`, `ANNUAL`, `DAILY`)
  - `observation_period`: VARCHAR(50) (e.g. `2026-08`, `2024-Q3`)
  - `published_at`: TIMESTAMP WITH TIME ZONE
  - `retrieved_at`: TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
  - `status`: `ObservationStatus` Enum (`PROVISIONAL`, `FINAL`, `REVISED`, `ESTIMATE`)
  - `revision_number`: INT DEFAULT 0
  - `effective_from`, `effective_to`: TIMESTAMP WITH TIME ZONE
  - `methodology`: TEXT
  - `source_reference`: VARCHAR(512)
  - `created_at`, `updated_at`: TIMESTAMP WITH TIME ZONE

### C. `inflation_observations`
Dedicated table for category-level and headline consumer price inflation metrics.
- **Fields**:
  - `id`: UUID (Primary Key)
  - `source_id`: UUID REFERENCES `external_sources(id)` ON DELETE RESTRICT
  - `category`: `InflationCategory` Enum (`GENERAL`, `FOOD`, `HOUSING`, `HEALTHCARE`, `EDUCATION`, `TRANSPORT`, `FUEL`, `CLOTHING`, `HOUSEHOLD_GOODS`, `PERSONAL_CARE`, `RECREATION`, `OTHER`)
  - `subcategory`: VARCHAR(150) (e.g. "Primary Education", "Hospitalization")
  - `inflation_rate`: NUMERIC(8, 4) (YoY % change)
  - `index_value`: NUMERIC(12, 4) (CPI index points)
  - `base_year`: VARCHAR(20) DEFAULT '2012=100' / '2024=100'
  - `basket_version`: VARCHAR(50)
  - `geography`: VARCHAR(100) DEFAULT 'IN'
  - `sector`: `InflationSector` Enum (`COMBINED`, `RURAL`, `URBAN`)
  - `period`: VARCHAR(50) (e.g. `2026-08`)
  - `is_provisional`: BOOLEAN DEFAULT FALSE
  - `published_at`: TIMESTAMP WITH TIME ZONE
  - `retrieved_at`: TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
  - `effective_from`, `effective_to`: TIMESTAMP WITH TIME ZONE
  - `data_quality`: VARCHAR(50) DEFAULT 'OFFICIAL_FINAL'
  - `source_reference`: VARCHAR(512)

### D. `cost_index_observations`
Independent itemized life-cost indices distinct from generalized basket CPI.
- **Fields**:
  - `id`: UUID (Primary Key)
  - `source_id`: UUID REFERENCES `external_sources(id)` ON DELETE RESTRICT
  - `category`: VARCHAR(100) (`EDUCATION`, `HEALTHCARE`, `HOUSING_RENT`, `VEHICLES`, etc.)
  - `item`: VARCHAR(255) (e.g. "Tier-1 Engineering Degree Tuition", "Metro 2BHK Rent Index")
  - `geography`: VARCHAR(100) DEFAULT 'IN'
  - `value`: NUMERIC(18, 4)
  - `unit`: VARCHAR(50) (`INR_PER_YEAR`, `INR_PER_MONTH`, `INDEX_POINTS`)
  - `period`: VARCHAR(50)
  - `frequency`: VARCHAR(50) DEFAULT 'ANNUAL'
  - `methodology`: TEXT
  - `data_quality`: VARCHAR(50) DEFAULT 'VERIFIED'
  - `published_at`, `retrieved_at`: TIMESTAMP WITH TIME ZONE
  - `source_reference`: VARCHAR(512)

### E. `gdp_observations`
National accounts and economic output series with explicit real/nominal demarcation.
- **Fields**:
  - `id`: UUID (Primary Key)
  - `source_id`: UUID REFERENCES `external_sources(id)` ON DELETE RESTRICT
  - `metric`: `GDPMetric` Enum (`REAL_GDP_GROWTH`, `NOMINAL_GDP_GROWTH`, `GDP`, `GVA`, `PFCE`, etc.)
  - `value`: NUMERIC(18, 4)
  - `unit`: VARCHAR(50) (`PERCENTAGE_YOY`, `INR_CRORE`)
  - `real_or_nominal`: VARCHAR(20) DEFAULT 'REAL' (`REAL`, `NOMINAL`)
  - `seasonally_adjusted`: BOOLEAN DEFAULT FALSE
  - `geography`: VARCHAR(100) DEFAULT 'IN'
  - `period`: VARCHAR(50) (e.g. `Q1 FY2026-27`)
  - `frequency`: VARCHAR(50) DEFAULT 'QUARTERLY'
  - `estimate_stage`: `GDPEstimateStage` Enum (`FIRST_ADVANCE_ESTIMATE`, `SECOND_ADVANCE_ESTIMATE`, `PROVISIONAL_ESTIMATE`, `FIRST_REVISED_ESTIMATE`, `FINAL`)
  - `published_at`, `retrieved_at`: TIMESTAMP WITH TIME ZONE
  - `revision_number`: INT DEFAULT 0
  - `data_quality`: VARCHAR(50) DEFAULT 'OFFICIAL'
  - `source_reference`: VARCHAR(512)

### F. `interest_rate_observations`
Central bank policy benchmarks, sovereign yields, and statutory small savings rates.
- **Fields**:
  - `id`: UUID (Primary Key)
  - `source_id`: UUID REFERENCES `external_sources(id)` ON DELETE RESTRICT
  - `rate_type`: `RateType` Enum (`RBI_REPO`, `RBI_SDF`, `RBI_MSFR`, `RBI_CRR`, `GOI_10Y_BOND_YIELD`, `PPF_RATE`, `EPF_RATE`, `SUKANYA_SAMRIDDHI_RATE`, `MARKET_INTEREST_RATE`)
  - `rate`: NUMERIC(8, 4)
  - `unit`: VARCHAR(50) DEFAULT 'PERCENTAGE_PER_ANNUM'
  - `institution`: VARCHAR(255) DEFAULT 'Reserve Bank of India'
  - `instrument`: VARCHAR(255)
  - `effective_from`: TIMESTAMP WITH TIME ZONE
  - `effective_to`: TIMESTAMP WITH TIME ZONE
  - `announcement_date`: TIMESTAMP WITH TIME ZONE
  - `published_at`, `retrieved_at`: TIMESTAMP WITH TIME ZONE
  - `source_reference`: VARCHAR(512)

### G. `tax_rule_versions`
Versioned statutory tax rules, slab schedules, and deduction limits.
- **Fields**:
  - `id`: UUID (Primary Key)
  - `tax_year`: VARCHAR(20) (e.g. `FY 2025-26`)
  - `assessment_year`: VARCHAR(20) (e.g. `AY 2026-27`)
  - `regime`: `TaxRegime` Enum (`NEW`, `OLD`, `UNIVERSAL`)
  - `section`: VARCHAR(100) (`115BAC`, `80C`, `STANDARD_DEDUCTION`)
  - `subsection`: VARCHAR(100)
  - `rule_type`: `TaxRuleType` Enum (`TAX_SLABS`, `DEDUCTION_LIMIT`, `TAX_REBATE`, etc.)
  - `parameter`: VARCHAR(100) (`SLAB_RATES`, `MAX_LIMIT`)
  - `value`: JSONB (structured slab bounds and rates)
  - `unit`: VARCHAR(50) (`INR`, `PERCENTAGE`, `SLAB_SCHEDULE`)
  - `conditions`: JSONB
  - `effective_from`, `effective_to`: TIMESTAMP WITH TIME ZONE
  - `source_id`: UUID REFERENCES `external_sources(id)` ON DELETE RESTRICT
  - `source_reference`: VARCHAR(512)
  - `version`: VARCHAR(50) DEFAULT '1.0'
  - `status`: `TaxRuleStatus` Enum (`ACTIVE`, `SUPERSEDED`, `DRAFT`, `REPEALED`)

---

## 4. Migration Name & Execution

- **Migration File**: [`database/migrations/005_economic_intelligence_data_model.sql`](file:///c:/shruti_materials/Projects/ArthAI/database/migrations/005_economic_intelligence_data_model.sql)
- **Status**: **Applied and Verified in Database** via `backend/apply_migration_005.py`.
- **Database Tables Verified**:
  - `external_sources`
  - `economic_observations`
  - `inflation_observations`
  - `cost_index_observations`
  - `gdp_observations`
  - `interest_rate_observations`
  - `tax_rule_versions`

---

## 5. Provenance Design

Every single observation model contains:
1. `source_id`: Foreign key reference to `external_sources(id)` with `ON DELETE RESTRICT` (ensures sources cannot be orphaned).
2. `source_reference`: Human-auditable citation string (table number, release identifier, gazette notification).
3. `published_at` vs. `retrieved_at`: Separation between when the source released the data and when ArthAI ingested it.

---

## 6. Temporal Design

The temporal model strictly separates:
- `observation_period`: The real-world timeframe described by the data (e.g., `2026-08`, `Q1 FY2026-27`).
- `published_at`: The official release timestamp by the issuing authority (e.g. 14 September 2026).
- `retrieved_at`: When ArthAI's ingestion pipeline retrieved the observation (e.g. 21 September 2026).
- `effective_from` & `effective_to`: The legal or temporal validity interval during which the rule or rate applies.

---

## 7. RLS & Security Decisions

- **Public Reference Data Reasoning**:
  - Macroeconomic data, inflation rates, repo rates, and statutory tax laws are **not personal tenant data**. They are public reference data shared globally across all user calculations.
  - Adding a `user_id` column to these tables would be conceptually flawed.
- **Policy Enforcement**:
  - All 7 tables have Row Level Security enabled (`ENABLE ROW LEVEL SECURITY; FORCE ROW LEVEL SECURITY;`).
  - **Read Policy**: `FOR SELECT USING (true)` permits global read access for authenticated and public query execution.
  - **Write Policy**: No open public/user INSERT/UPDATE/DELETE policy is defined. Only internal service roles or database administrators can mutate reference data.
- **Zero Impact on Tenant Isolation**:
  - Personal financial tables (`income_sources`, `liabilities`, `assets`, `candidate_financial_entities`) remain strictly isolated by `current_setting('app.current_user_id', true)::uuid`.

---

## 8. Tax-Rule Migration Decision

- **Current State**: The existing tax calculation engine uses `backend/app/knowledge/tax_rules.json` loaded via `backend/app/engine/knowledge_engine.py`.
- **Stage F1 Decision**: In accordance with the non-breaking guidelines, existing engine behavior remains untouched in Stage F1. The `tax_rule_versions` table is now ready in the database to receive structured, versioned tax rules in Stage F2.

---

## 9. Test Results

- **Test Suite**: `backend/tests/test_stage_f1_economic_models.py`
- **Results**: **13 / 13 tests passed** (0 failures, 0 errors).
  - Tested: model creation, required fields, enum validation, foreign key linkages, distinct temporal timestamps, provisional flags, revision tracking, GDP real/nominal, interest rate instruments, tax rule versioning, and non-tenant scope verification.

---

## 10. Files Created & Modified

- **Created**:
  - `backend/app/models/economic.py` (SQLAlchemy models and enums)
  - `backend/app/models/__init__.py` (Package exports)
  - `backend/app/schemas/economic.py` (Pydantic v2 schemas and validation)
  - `database/migrations/005_economic_intelligence_data_model.sql` (Database migration DDL + RLS)
  - `backend/apply_migration_005.py` (Migration execution and verification script)
  - `backend/tests/test_stage_f1_economic_models.py` (Comprehensive test suite)
  - `stageF1_economic_data_model.md` (Stage F1 documentation)
- **Modified**:
  - `frontend/src/lib/supabase/proxy.ts` (Fast-path and timeout-guarded middleware for Vercel Edge stability)

---

## 11. Explicit Non-Goals (Preserved)

- No fake or synthetic economic records inserted into the database.
- No forecasting engine logic built.
- No RAG embeddings or vector search built.
- No LLM integration connected to macro data.
- No frontend UI built.

---

## 12. Risks & Open Questions for Stage F2 (Data Ingestion)

1. **Ingestion Adapters**: Different sources release in different formats (MoSPI PDF press releases vs. RBI DBIE data warehouse vs. CBDT gazette notifications).
2. **Provisional vs. Final Transition**: Ingestion must implement an append-only revision increment (`revision_number += 1`, `status = 'REVISED'`) rather than in-place overwrites.
3. **Admin Ingestion Auth**: An internal API key or service role must be used for automated ingestion jobs so write endpoints remain strictly private.
