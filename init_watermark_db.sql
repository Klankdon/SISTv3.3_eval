-- Create the main tracking schema table
CREATE TABLE IF NOT EXISTS watermark_logs (
    id SERIAL PRIMARY KEY,
    tracking_id VARCHAR(64) UNIQUE NOT NULL,
    source_filename VARCHAR(255),
    source_sha256 VARCHAR(64) NOT NULL,
    watermark_filename VARCHAR(255),
    applied_density NUMERIC(5,4) DEFAULT 0.1000,
    baked_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS system_metadata (
    key VARCHAR(50) PRIMARY KEY,
    value VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Index the source file hash for lightning-fast lookups during extraction sweeps
CREATE INDEX IF NOT EXISTS idx_source_sha256 ON watermark_logs(source_sha256);
