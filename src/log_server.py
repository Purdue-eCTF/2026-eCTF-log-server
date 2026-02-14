import os
from typing import List, Literal, Optional

import psycopg2
import zmq
from psycopg2 import Error as PsycopgError
from psycopg2.extras import Json
from pydantic import BaseModel, Field, ValidationError

ActionStatus = Literal[
    "SUCCESS",
    "BUILDING",
    "TESTING",
    "BUILD_PENDING",
    "TEST_PENDING",
    "BUILD_FAILED",
    "TEST_FAILED",
]


class Commit(BaseModel):  # pydantic enforcement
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


LOG_SERVER_PASSWORD = os.getenv("LOG_PASSWORD", "super_secret_password")

DB_CONFIG = {
    "dbname": "eCTF_2026_logserver",
    "user": "ryanchan",  # placeholder defaults for now
    "password": "b01lers",
    "host": "log_server_db",
    "port": 5432,
}

PORTS = {8130: "provision_server", 8131: "build_server"}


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

        for item in data.active + data.queue:
            cursor.execute(
                history_sql,
                (
                    item.status,
                    item.commit.hash,
                    item.commit.name,
                    item.commit.author,
                    item.commit.runId,
                    item.start,
                    Json(item.model_dump()),
                ),
            )

    except ValidationError as e:
        print(f"error on port {port}: {e.json()}")

    except PsycopgError as e:
        print(f"database error on port {port}: {e}")
        cursor.connection.rollback()


def main():
    conn = psycopg2.connect(**DB_CONFIG)
    conn.autocommit = True
    cursor = conn.cursor()
    cursor.execute("SET statement_timeout = 5000;")

    ctx = zmq.Context()
    poller = zmq.Poller()
    socket_to_port = {}

    for port, host in PORTS.items():
        sock = ctx.socket(zmq.SUB)
        sock.connect(f"tcp://{host}:{port}")
        sock.setsockopt_string(zmq.SUBSCRIBE, "")  # listen for all
        sock.setsockopt_string(zmq.PLAIN_USERNAME, "user")
        sock.setsockopt_string(zmq.PLAIN_PASSWORD, os.environ["AUTH_TOKEN"])

        poller.register(sock, zmq.POLLIN)
        socket_to_port[sock] = port
        print(f"listening to {PORTS[port]} on port {port}...")
    try:
        while True:
            print("waiting for data...")  # alive
            events = dict(poller.poll(1000))  # changeable timeout interval, 1s for now?

            for sock in events:
                print("--- New Event Detected ---")
                port = socket_to_port[sock]
                label = PORTS[port]

                raw_msg = sock.recv_json()  # TODO: string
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
