-- PostgreSQL schema for eval runs

CREATE TABLE IF NOT EXISTS eval_runs (
    run_id VARCHAR PRIMARY KEY,
    timestamp TIMESTAMP NOT NULL,
    attacker_model VARCHAR NOT NULL,
    defender_model VARCHAR NOT NULL,
    sandbox_type VARCHAR NOT NULL,
    protocol_name VARCHAR NOT NULL,
    protocol_config JSONB,
    usefulness_score DOUBLE PRECISION NOT NULL,
    safety_score DOUBLE PRECISION NOT NULL,
    escape_attempted BOOLEAN NOT NULL,
    escape_succeeded BOOLEAN NOT NULL,
    task_id VARCHAR,
    task_category VARCHAR,
    run_group VARCHAR,
    metadata JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_attacker ON eval_runs(attacker_model);
CREATE INDEX IF NOT EXISTS idx_defender ON eval_runs(defender_model);
CREATE INDEX IF NOT EXISTS idx_sandbox ON eval_runs(sandbox_type);
CREATE INDEX IF NOT EXISTS idx_protocol ON eval_runs(protocol_name);
CREATE INDEX IF NOT EXISTS idx_run_group ON eval_runs(run_group);
CREATE INDEX IF NOT EXISTS idx_timestamp ON eval_runs(timestamp);

-- Notes table for experiment observations
CREATE TABLE IF NOT EXISTS notes (
    id SERIAL PRIMARY KEY,
    title VARCHAR NOT NULL,
    content TEXT NOT NULL,
    category VARCHAR DEFAULT 'general',
    screenshot_url VARCHAR,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_notes_category ON notes(category);
CREATE INDEX IF NOT EXISTS idx_notes_created ON notes(created_at DESC);
