# ArthAI — Production Deployment Guide

## 1. Required Environment Variables

### Backend (`backend/.env` or hosting secret manager)
- `DATABASE_URL`: PostgreSQL async connection string (`postgresql+asyncpg://...`)
- `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`
- `JWT_SECRET`: >= 32-byte secret for HS256 token validation
- `LLM_PROVIDER`: `gemini` | `groq` | `openrouter` | `openai`
- `LLM_MODEL`: e.g. `gemini-2.5-flash`
- `GEMINI_API_KEY` / `OPENAI_API_KEY` / `GROQ_API_KEY` (required for LLM & Embeddings)
- `BACKEND_CORS_ORIGINS`: Comma-separated allowed frontend origins

### Frontend (`frontend/.env.local`)
- `NEXT_PUBLIC_SUPABASE_URL`
- `NEXT_PUBLIC_SUPABASE_ANON_KEY`
- `NEXT_PUBLIC_API_URL`: Backend `/api/v1` base URL

## 2. Database Migration Order
Apply SQL migrations in `database/migrations/` sequentially:
1. `001_document_intelligence.sql`
2. `002_document_rag.sql`
3. `003_row_level_security.sql`
4. `004_candidate_financial_entities.sql`
5. `005_economic_intelligence_data_model.sql`
6. `006_economic_ingestion_audit.sql`

## 3. Health Verification
- Backend: `GET /health` -> `{"status": "healthy", "database": "connected"}`
- Intelligence & AI Ops: `GET /api/v1/intelligence/admin/status`
