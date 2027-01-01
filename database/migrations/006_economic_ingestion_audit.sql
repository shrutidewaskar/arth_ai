-- Migration 006: Economic Data Ingestion Audit & Raw Source Preservation
-- Tracks every ingestion run, raw source payload/hash, validation status, and revision detection.

CREATE TABLE IF NOT EXISTS ingestion_runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_id UUID REFERENCES external_sources(id) ON DELETE SET NULL,
    adapter_name VARCHAR(100) NOT NULL,
    trigger_type VARCHAR(50) NOT NULL DEFAULT 'MANUAL', -- SCHEDULED, MANUAL, ADMIN
    status VARCHAR(50) NOT NULL DEFAULT 'RUNNING', -- RUNNING, COMPLETED, PARTIAL, FAILED
    records_fetched INT NOT NULL DEFAULT 0,
    records_inserted INT NOT NULL DEFAULT 0,
    records_updated INT NOT NULL DEFAULT 0,
    records_skipped_duplicate INT NOT NULL DEFAULT 0,
    records_quarantined INT NOT NULL DEFAULT 0,
    error_summary TEXT,
    started_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP WITH TIME ZONE
);

CREATE INDEX IF NOT EXISTS idx_ingestion_runs_adapter_started ON ingestion_runs(adapter_name, started_at DESC);

CREATE TABLE IF NOT EXISTS raw_source_records (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    ingestion_run_id UUID NOT NULL REFERENCES ingestion_runs(id) ON DELETE CASCADE,
    source_id UUID REFERENCES external_sources(id) ON DELETE SET NULL,
    original_url VARCHAR(1024) NOT NULL,
    source_document_id VARCHAR(255),
    content_hash VARCHAR(64) NOT NULL,
    content_type VARCHAR(100) NOT NULL DEFAULT 'application/json',
    raw_payload TEXT,
    published_at TIMESTAMP WITH TIME ZONE,
    retrieved_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    parsing_status VARCHAR(50) NOT NULL DEFAULT 'PENDING', -- PENDING, PARSED, FAILED
    ingestion_status VARCHAR(50) NOT NULL DEFAULT 'PENDING', -- PENDING, PERSISTED, QUARANTINED, DUPLICATE
    validation_errors JSONB,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_raw_source_records_hash ON raw_source_records(content_hash);
CREATE INDEX IF NOT EXISTS idx_raw_source_records_run ON raw_source_records(ingestion_run_id);

-- Public read-only for operational status if needed, or restricted to service_role
ALTER TABLE ingestion_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE raw_source_records ENABLE ROW LEVEL SECURITY;
