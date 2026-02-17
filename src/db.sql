DROP TABLE IF EXISTS logsc;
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
    last_update INTEGER,
    log TEXT DEFAULT ''
);

CREATE TABLE solved_challenges (
    team_name TEXT PRIMARY KEY REFERENCES attack_history(team_name) ON DELETE CASCADE,
    challenge_id INTEGER NOT NULL,
    method solve_method NOT NULL,
    flag TEXT NOT NULL
);