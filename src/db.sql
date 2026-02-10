-- deletes data if exists
DROP TABLE IF EXISTS action_history;
DROP TABLE IF EXISTS current_state;
DROP TYPE IF EXISTS action_status;

CREATE TYPE action_status AS ENUM (
    'SUCCESS', 'BUILDING', 'TESTING', 'BUILD_PENDING',
    'TEST_PENDING', 'BUILD_FAILED', 'TEST_FAILED'
);

CREATE TABLE action_history (
    id TEXT PRIMARY KEY,
    status action_status,
    commit_hash TEXT,
    commit_name TEXT,
    commit_author TEXT,
    start_time DOUBLE PRECISION, -- epoch s
    raw_data TEXT,
    recorded_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);