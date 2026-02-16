from typing import Literal

import asyncpg

from .config import DB_HOST, DB_NAME, DB_PASS, DB_PORT, DB_USER
from .datatypes import (
    ActionResult,
    BoardQueueStatus,
    DBState,
    DBStats,
    LogData,
    SolveMethod,
    SSEBoardUpdateResponse,
    SSELogUpdateData,
    SSELogUpdateResponse,
)

PROVISION_STATUS = BoardQueueStatus(boards=[], queue=[])
conn: asyncpg.Connection | None = None


async def init_db():
    global conn
    conn = await asyncpg.connect(
        user=DB_USER, password=DB_PASS, database=DB_NAME, host=DB_HOST, port=DB_PORT
    )


def update_provision_status(status: BoardQueueStatus):
    from .sse import push_db_message

    push_db_message(SSEBoardUpdateResponse(data=status))
    global PROVISION_STATUS
    PROVISION_STATUS = status


async def update_action_statuses(actions: list[ActionResult]):
    from .sse import push_db_message

    for action in actions:
        # TODO: update db, set statusStart, end, statusDurations, increment total jobs
        # also push a job update + stats update (since total jobs changed) message to db sse
        # push_db_message(SSEJobUpdateResponse(data=...))
        # add edge case where if the action is restarted, we remove end time
        ...


async def append_logs(id: str, log: bytes, type: Literal["BUILD", "TEST"]):
    if conn is None:
        return

    from .sse import push_log_message

    push_log_message(
        SSELogUpdateResponse(data=SSELogUpdateData(data=log, type=type)),
        id=id,
    )

    # TODO: push to db, add new line while adding to db
    log_text = log.decode(errors="replace")
    column_name = "build_log" if type == "BUILD" else "test_log"

    sql = f"""
        INSERT INTO logs (action_id, {column_name})
        VALUES ($1, $2)
        ON CONFLICT (action_id)
        DO UPDATE SET {column_name} = logs.{column_name} || $2;
    """  # does this add new line ?

    try:
        await conn.execute(sql, id, log_text)
    except Exception as e:
        print(f"Error appending logs for {id}: {e}")


# TODO
async def update_flag_solve_method(challenge_id: str, solve_method: SolveMethod): ...


async def get_num_jobs() -> int:
    if conn is None:
        return 0

    sql = "SELECT COUNT(*) FROM action_history;"
    try:
        result = await conn.fetchval(sql)
        return result if result is not None else 0
    except Exception as e:
        print(f"Error fetching number of jobs: {e}")
        return 0


async def get_auto_solve_map() -> dict[str, SolveMethod]:
    if conn is None:
        return {}

    sql = "SELECT challenge_id, solve_method FROM flags;"
    try:
        rows = await conn.fetch(sql)
        return {row["challenge_id"]: row["solve_method"] for row in rows}
    except Exception as e:
        print(f"Error fetching auto solve map: {e}")
        return {}


async def get_paginated_jobs(
    limit: int = 10, filter: str | None = None
) -> tuple[list[ActionResult], int, int]:
    """
    Fetch a page of jobs with a query
    If page is out of bounds, return empty list and clamp the page number to the valid range
    """
    ...  # TODO
    return ([], 1, 1)  # jobs, current_page, total_pages


async def get_jobs_after_id(id: str) -> list[ActionResult]:
    """
    Fetch jobs after a given id, sorted by start time
    Throw an error if the id is not found
    """
    ...  # TODO
    return []


async def get_initial_db_state() -> DBState:
    return DBState(
        jobs=(await get_paginated_jobs())[0],
        boards=PROVISION_STATUS,
        stats=DBStats(
            totalJobs=await get_num_jobs(), autoSolveMap=await get_auto_solve_map()
        ),
    )


# TODO
async def get_logs_for_job(id: str) -> LogData: ...


async def list_db():
    q = """
    SELECT *
    FROM information_schema.tables"""
    if conn is None:
        print("No database connection")
        return
    result = await conn.fetch(q)
    for row in result:
        print(row["table_name"])
