import json
import asyncpg
from typing import Literal
from .config import DB_HOST, DB_NAME, DB_USER, DB_PASS, DB_PORT

from .datatypes import (
    ActionResult,
    BoardQueueStatus,
    DBState,
    SSEBoardUpdateResponse,
    SSELogUpdateData,
    SSELogUpdateResponse,
)

PROVISION_STATUS = BoardQueueStatus(boards=[], queue=[])


def update_provision_status(status: BoardQueueStatus):
    from .sse import push_db_message

    push_db_message(SSEBoardUpdateResponse(data=status))
    global PROVISION_STATUS
    PROVISION_STATUS = status


def update_action_statuses(actions: list[ActionResult]):
    from .sse import push_db_message

    for action in actions:
        # TODO: update db, set statusStart, end, statusDurations, increment total jobs
        # also push a job update + stats update (since total jobs changed) message to db sse
        # push_db_message(SSEJobUpdateResponse(data=...))
        ...


async def append_logs(id: str, log: bytes, type: Literal["BUILD", "TEST"]):
    from .sse import push_log_message

    push_log_message(
        SSELogUpdateResponse(data=SSELogUpdateData(data=log, type=type)),
        id=id,
    )

    # TODO: push to db, add new line while adding to db
    log_text = log.decode(errors='replace')
    column_name = "build_log" if type == "BUILD" else "test_log"

    sql = f"""
        INSERT INTO logs (action_id, {column_name})
        VALUES ($1, $2)
        ON CONFLICT (action_id)
        DO UPDATE SET {column_name} = logs.{column_name} || $2;
    """

    conn = await asyncpg.connect(
        user=DB_USER, 
        password=DB_PASS, 
        database=DB_NAME, 
        host=DB_HOST,
        port=DB_PORT
    )
    try:
        await conn.execute(sql, id, log_text)
    finally:
        await conn.close()


# TODO
def get_initial_db_state() -> DBState: ...
