-- deletes data if exists, could prob be removed later
DROP TABLE IF EXISTS action_history;
DROP TABLE IF EXISTS current_state;
DROP TYPE IF EXISTS action_status;

-- enum gaming
CREATE TYPE action_status AS ENUM (
    'SUCCESS', 'BUILDING', 'TESTING', 'BUILD_PENDING',
    'TEST_PENDING', 'BUILD_FAILED', 'TEST_FAILED'
);

-- what's currently running/queued?
CREATE TABLE current_state (
    source_port INTEGER PRIMARY KEY,
    source_label TEXT,
    active_actions JSONB DEFAULT '[]'::jsonb,
    queued_actions JSONB DEFAULT '[]'::jsonb,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- past jobs
CREATE TABLE action_history (
    id SERIAL PRIMARY KEY,
    status action_status,
    commit_hash TEXT,
    commit_name TEXT,
    commit_author TEXT,
    run_id TEXT UNIQUE,
    start_time BIGINT, -- epoch s
    raw_data JSONB,
    recorded_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);