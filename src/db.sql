DROP TYPE IF EXISTS action_status;
DROP TYPE IF EXISTS solve_method;

-- ActionStatus
CREATE TYPE action_status AS ENUM (
    'SUCCESS', 'BUILDING', 'TESTING', 'BUILD_PENDING',
    'TEST_PENDING', 'BUILD_FAILED', 'TEST_FAILED'
);

CREATE TYPE solve_method AS ENUM (
    'TESTS', 'SUS'
);

CREATE TABLE action_history (
    -- id + status
    id TEXT PRIMARY KEY,
    status action_status NOT NULL,

    -- commit
    commit_hash TEXT NOT NULL,
    commit_name TEXT NOT NULL,
    commit_author TEXT NOT NULL,
    run_id TEXT NOT NULL,

    -- time
    start_time INTEGER NOT NULL,
    end_time INTEGER,
    status_start INTEGER,
    status_duration JSONB DEFAULT '{}'
);

CREATE TABLE dev_logs (
    action_id TEXT PRIMARY KEY REFERENCES action_history(id) ON DELETE CASCADE,
    build_log TEXT DEFAULT '',
    test_log TEXT DEFAULT ''
);

CREATE TABLE attack_history (
    team_name TEXT PRIMARY KEY,
    start_time INTEGER NOT NULL,
    last_update INTEGER NOT NULL,
    last_remote_update INTEGER DEFAULT -1,
    last_workflow_update INTEGER DEFAULT -1,
    num_crashes INTEGER DEFAULT 0
);

CREATE TABLE attack_logs (
    team_name TEXT PRIMARY KEY REFERENCES attack_history(team_name) ON DELETE CASCADE,
    remote_log TEXT DEFAULT '',
    workflow_log TEXT DEFAULT ''
);

CREATE TABLE sus_history (
    team_name TEXT PRIMARY KEY REFERENCES attack_history(team_name) ON DELETE CASCADE,
    state JSON DEFAULT '[]',
    design_path TEXT DEFAULT '',
    last_update INTEGER NOT NULL
);

CREATE TABLE sus_logs (
    id SERIAL PRIMARY KEY,
    team_name TEXT REFERENCES attack_history(team_name) ON DELETE CASCADE,
    timestamp INTEGER NOT NULL,
    host_bytes TEXT NOT NULL,
    peer_bytes TEXT NOT NULL,
    stacktrace TEXT NOT NULL
);

CREATE TABLE solved_challenges (
    team_name TEXT PRIMARY KEY REFERENCES attack_history(team_name) ON DELETE CASCADE,
    challenge_id INTEGER NOT NULL,
    method solve_method NOT NULL,
    flag TEXT NOT NULL
);