-- Main tracking ledger
CREATE TABLE IF NOT EXISTS watermark_logs (
    id SERIAL PRIMARY KEY,
    tracking_id VARCHAR(64) UNIQUE NOT NULL,
    source_filename VARCHAR(255),
    source_sha256 CHAR(64) NOT NULL,
    watermark_filename VARCHAR(255),
    applied_density NUMERIC(5,4) DEFAULT 0.0020,
    baked_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- Cluster state & evaluation gate metadata
CREATE TABLE IF NOT EXISTS system_metadata (
    key VARCHAR(50) PRIMARY KEY,
    value VARCHAR(255) NOT NULL,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- Index source file hashes for lookup sweeps
CREATE INDEX IF NOT EXISTS idx_source_sha256 ON watermark_logs(source_sha256);
