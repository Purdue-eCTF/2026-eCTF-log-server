-- deletes data if exists
DROP TABLE IF EXISTS action_history;
DROP TABLE IF EXISTS logsc;
DROP TYPE IF EXISTS action_status;
DROP TYPE IF EXISTS method;

-- ActionStatus
CREATE TYPE action_status AS ENUM (
    'SUCCESS', 'BUILDING', 'TESTING', 'BUILD_PENDING',
    'TEST_PENDING', 'BUILD_FAILED', 'TEST_FAILED'
);

CREATE TYPE method AS ENUM (
    'TESTS', 'SUS'
);

CREATE TABLE action_history (
    -- id + status
    id TEXT PRIMARY KEY,
    status action_status NOT NULL,

    -- commit
    commit_hash TEXT NOT NULL,
    commit_name TEXT,
    commit_author TEXT,
    run_id TEXT,

    -- time
    start_time INTEGER NOT NULL,
    end_time INTEGER,
    status_start INTEGER,
    status_duration JSONB DEFAULT '{}',

    recorded_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE logs (
    action_id TEXT PRIMARY KEY REFERENCES action_history(id) ON DELETE CASCADE,
    build_log TEXT DEFAULT '',
    test_log TEXT DEFAULT ''
)

CREATE TABLE flags {
    challenge_id TEXT PRIMARY KEY,
    solve_method method NOT NULL
}