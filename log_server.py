import zmq
import psycopg2
from psycopg2.extras import Json
from psycopg2 import Error as PsycopgError
from pydantic import BaseModel, ValidationError, Field
from typing import List, Literal

ActionStatus = Literal[
    'SUCCESS', 'BUILDING', 'TESTING', 'BUILD_PENDING',
    'TEST_PENDING', 'BUILD_FAILED', 'TEST_FAILED'
]

class Commit(BaseModel):
    hash: str
    name: str
    author: str
    runId: str

class ActionResult(BaseModel):
    status: ActionStatus
    commit: Commit
    start: int

class BuildStatusUpdateReq(BaseModel):
    active: List[ActionResult] = Field(default_factory=list)
    queue: List[ActionResult] = Field(default_factory=list)

DB_CONFIG = {
    "dbname": "eCTF_2026_logserver",
    "user": "ryanchan",
    "password": "b01lers",
    "host": "localhost",
    "port": 5432 # default
}

PORTS = {
    8130: "provision_logs",
    8131: "build_logs"
}

def update_database(cursor, port, label, payload):
    try:
        data = BuildStatusUpdateReq(**payload)

        snapshot_sql = """
                       INSERT INTO current_state (source_port, \
                                                  source_label, \
                                                  active_actions, \
                                                  queued_actions)
                       VALUES (%s, %s, %s, %s) ON CONFLICT (source_port) DO \
                       UPDATE SET
                           active_actions = EXCLUDED.active_actions, \
                           queued_actions = EXCLUDED.queued_actions, \
                           updated_at = CURRENT_TIMESTAMP; \
                       """

        active_json = Json([a.model_dump() for a in data.active])
        queued_json = Json([a.model_dump() for a in data.queue])

        cursor.execute(snapshot_sql, (port, label, active_json, queued_json))

        history_sql = """
                      INSERT INTO action_history (status, \
                                                  commit_hash, \
                                                  commit_name, \
                                                  commit_author, \
                                                  run_id, \
                                                  start_time, \
                                                  raw_data)
                      VALUES (%s, %s, %s, %s, %s, %s, %s) ON CONFLICT (run_id) DO \
                      UPDATE SET
                          status = EXCLUDED.status; \
                      """

        for item in (data.active + data.queue):
            cursor.execute(history_sql, (
                item.status,
                item.commit.hash,
                item.commit.name,
                item.commit.author,
                item.commit.runId,
                item.start,
                Json(item.model_dump())
            ))

    except ValidationError as e:
        print(f"error on port {port}: {e.json()}")

    except PsycopgError as e:
        print(f"database error on port {port}: {e}")
        cursor.connection.rollback()


def main():
    conn = psycopg2.connect(**DB_CONFIG)
    conn.autocommit = True
    cursor = conn.cursor()
    cursor.execute("SET statement_timeout = 5000;")  # 5 seconds

    ctx = zmq.Context()
    poller = zmq.Poller()
    socket_to_port = {}

    for port in PORTS:
        sock = ctx.socket(zmq.PULL)
        sock.bind(f"tcp://*:{port}")
        poller.register(sock, zmq.POLLIN)
        socket_to_port[sock] = port
        print(f"listening for {PORTS[port]} on port {port}")

    try:
        while True:
            print("waiting for data...") # i'm alive
            events = dict(poller.poll(1000)) # changeable timeout interval, 1s for now?

            for sock in events:
                print("--- New Event Detected ---")
                port = socket_to_port[sock]
                label = PORTS[port]

                raw_msg = sock.recv_json()
                print(f"1. Successfully received JSON: {raw_msg}")

                update_database(cursor, port, label, raw_msg)
                print("2. Database update function finished")
                conn.commit()
                print(f"record updated from {label}")

    except KeyboardInterrupt:
        print("\nkeyboard interrupt, exiting")
    finally:
        cursor.close()
        conn.close()
        ctx.term()


if __name__ == "__main__":
    main()