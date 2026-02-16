import json
import time
from typing import Literal

import asyncpg

from .config import DB_HOST, DB_NAME, DB_PASS, DB_PORT, DB_USER
from .datatypes import (
    ActionResult,
    ActionStatus,
    ActionUpdate,
    AttackResult,
    AttackUpdate,
    BoardQueueStatus,
    Commit,
    DBState,
    DBStats,
    LogData,
    SolveMethod,
    SSEActionUpdateResponse,
    SSEBoardUpdateResponse,
    SSELogUpdateData,
    SSELogUpdateResponse,
    SSEStatsUpdateResponse,
)

PROVISION_STATUS = BoardQueueStatus(boards=[], queue=[])
conn: asyncpg.Connection | None = None


async def init_db():
    global conn
    conn = await asyncpg.connect(
        user=DB_USER, password=DB_PASS, database=DB_NAME, host=DB_HOST, port=DB_PORT
    )


def record_to_action_result(record: asyncpg.Record) -> ActionResult:
    return ActionResult(
        id=record["id"],
        status=record["status"],
        commit=Commit(
            hash=record["commit_hash"],
            name=record["commit_name"],
            author=record["commit_author"],
            runId=record["run_id"],
        ),
        start=record["start_time"],
        end=record["end_time"],
        statusStart=record["status_start"],
        statusDurations=json.loads(record["status_duration"]),
    )


def record_to_attack_result(record: asyncpg.Record) -> AttackResult:
    return AttackResult(
        teamName=record["team_name"],
        start=record["start_time"],
        end=record["end_time"],
        log=record["log"],
    )


async def fetch_action(id: str) -> ActionResult | None:
    if conn is None:
        return None
    record = await conn.fetchrow("SELECT * FROM action_history WHERE id = $1;", id)
    if record is None:
        return None

    return record_to_action_result(record)


async def commit_action(action: ActionResult):
    if conn is None:
        return
    await conn.execute(
        """
        INSERT INTO action_history (id, status, commit_hash, commit_name, commit_author, run_id, start_time, end_time, status_start, status_duration)
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
        ON CONFLICT (id) DO UPDATE SET
            status = EXCLUDED.status,
            commit_hash = EXCLUDED.commit_hash,
            commit_name = EXCLUDED.commit_name,
            commit_author = EXCLUDED.commit_author,
            run_id = EXCLUDED.run_id,
            start_time = EXCLUDED.start_time,
            end_time = EXCLUDED.end_time,
            status_start = EXCLUDED.status_start,
            status_duration = EXCLUDED.status_duration;
        """,
        action.id,
        action.status,
        action.commit.hash,
        action.commit.name,
        action.commit.author,
        action.commit.runId,
        action.start,
        action.end,
        action.statusStart,
        json.dumps(action.statusDurations),
    )


async def push_stats_update():
    from .sse import push_db_message

    stats = await get_db_stats()
    push_db_message(SSEStatsUpdateResponse(data=stats))


def update_provision_status(status: BoardQueueStatus):
    from .sse import push_db_message

    push_db_message(SSEBoardUpdateResponse(data=status))
    global PROVISION_STATUS
    PROVISION_STATUS = status


def is_end_status(status: ActionStatus) -> bool:
    return status in ["BUILD_FAILED", "TEST_FAILED", "SUCCESS"]


async def update_attack_status(attack: AttackUpdate):
    if conn is None:
        return
    sql = """
    INSERT INTO attack_history (team_name, start_time)
    VALUES ($1, $2)
    ON CONFLICT (team_name) DO UPDATE SET
        start_time = EXCLUDED.start_time;
    """
    try:
        await conn.execute(sql, attack.team_name, int(time.time()))
        await push_stats_update()
    except Exception as e:
        print(f"Error updating attack status for team {attack.team_name}: {e}")


async def update_action_statuses(actions: list[ActionUpdate]):
    if conn is None:
        return
    from .sse import push_db_message

    updates: list[ActionResult] = []
    now = int(time.time())

    for action in actions:
        changed = False
        state = await fetch_action(action.commit.runId)
        # Action rerun
        if state is None or (
            is_end_status(state.status) and not is_end_status(action.status)
        ):
            state = ActionResult(
                id=action.commit.runId,
                status=action.status,
                commit=action.commit,
                start=action.start,
                end=None,
                statusStart=action.start,
                statusDurations={},
            )
            # clear logs
            await conn.execute(
                "DELETE FROM logs WHERE action_id = $1;", action.commit.runId
            )
            changed = True
        if state.status != action.status:
            status_duration = now - state.statusStart
            state.statusStart = now
            state.statusDurations[state.status] = status_duration
            state.status = action.status
            changed = True
        if is_end_status(action.status):
            state.end = now
        if not changed:
            continue
        await commit_action(state)
        updates.append(state)
    push_db_message(SSEActionUpdateResponse(data=updates))
    await push_stats_update()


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
        INSERT INTO dev_logs (action_id, {column_name})
        VALUES ($1, $2)
        ON CONFLICT (action_id)
        DO UPDATE SET {column_name} = dev_logs.{column_name} || $2;
    """  # does this add new line ?

    try:
        await conn.execute(sql, id, log_text)
    except Exception as e:
        print(f"Error appending logs for {id}: {e}")


async def get_db_stats() -> DBStats:
    return DBStats(
        totalActions=await get_num_actions(),
        totalAttacks=await get_num_attacks(),
        autoSolveMap=await get_auto_solve_map(),
    )


async def update_flag_solve_method(
    team_name: str, challenge_id: str, solve_method: SolveMethod
):
    if conn is None:
        return
    sql = """
    INSERT INTO attack_history (team_name, challenge_id, solve_method)
    VALUES ($1, $2, $3)
    ON CONFLICT (team_name, challenge_id) DO UPDATE SET solve_method = EXCLUDED.solve_method;
    """
    try:
        await conn.execute(sql, team_name, challenge_id, solve_method)
        await push_stats_update()
    except Exception as e:
        print(
            f"Error updating flag solve method for team {team_name} and challenge {challenge_id}: {e}"
        )


async def get_num_attacks() -> int:
    if conn is None:
        return 0

    sql = "SELECT COUNT(*) FROM attack_history;"
    try:
        result = await conn.fetchval(sql)
        return result if result is not None else 0
    except Exception as e:
        print(f"Error fetching number of attacks: {e}")
        return 0


async def get_num_actions() -> int:
    if conn is None:
        return 0

    sql = "SELECT COUNT(*) FROM action_history;"
    try:
        result = await conn.fetchval(sql)
        return result if result is not None else 0
    except Exception as e:
        print(f"Error fetching number of actions: {e}")
        return 0


async def get_auto_solve_map() -> dict[str, SolveMethod]:
    if conn is None:
        return {}

    sql = "SELECT challenge_id, solve_method FROM solved_challenges;"
    try:
        rows = await conn.fetch(sql)
        return {row["challenge_id"]: row["solve_method"] for row in rows}
    except Exception as e:
        print(f"Error fetching auto solve map: {e}")
        return {}


async def paginate(
    filter_cond: str,
    page_size: int,
    page: int,
    filter_value: str | None,
    table: str,
    id_field: str,
    id: str | None = None,
) -> tuple[list[asyncpg.Record], int, int]:
    if conn is None:
        return ([], 1, 1)
    try:
        if id is not None:
            # find page containing the id
            order_num = await conn.fetchval(
                f"""
                SELECT COUNT(*) FROM {table}
                WHERE start_time >= (SELECT start_time FROM {table} WHERE {id_field} = $1);
                """,
                id,
            )
            if order_num is None:
                raise Exception(f"ID {id} not found in {table}")
            page = (order_num - 1) // page_size + 1
            sql = f"""
            SELECT * FROM {table}
            ORDER BY start_time DESC
            LIMIT $2 OFFSET $3;
            """
            records = await conn.fetch(
                sql, filter_value, page_size, (page - 1) * page_size
            )
        else:
            sql = f"""
            SELECT * FROM {table}
            WHERE {filter_cond}
            ORDER BY start_time DESC
            LIMIT $2 OFFSET $3;
            """
            safe_filter = (
                filter_value.replace("%", "\\%").replace("_", "\\_")
                if filter_value
                else None
            )
            filter_value = f"%{safe_filter}%" if safe_filter else "%"
            records = await conn.fetch(
                sql, filter_value, page_size, (page - 1) * page_size
            )
        total_records = await conn.fetchval(
            f"""
            SELECT COUNT(*) FROM {table}
            WHERE {filter_cond};
            """,
            filter_value,
        )
        if total_records is None:
            raise Exception("Failed to fetch total record count")
        total_pages = (total_records + page_size - 1) // page_size
        return records, max(1, min(page, total_pages)), total_pages
    except Exception as e:
        print(f"Error paginating {table}: {e}")
        return ([], 1, 1)


async def get_paginated_actions(
    page_size: int = 10, page: int = 1, filter: str | None = None, id: str | None = None
) -> tuple[list[ActionResult], int, int]:
    records, current_page, total_pages = await paginate(
        filter_cond="commit_name ILIKE $1 OR commit_author ILIKE $1 OR commit_hash ILIKE $1 or run_id ILIKE $1",
        page_size=page_size,
        page=page,
        filter_value=filter,
        table="action_history",
        id=id,
        id_field="id",
    )
    actions = [record_to_action_result(record) for record in records]
    return actions, current_page, total_pages


async def get_paginated_attacks(
    page_size: int = 10, page: int = 1, filter: str | None = None, id: str | None = None
) -> tuple[list[AttackResult], int, int]:
    records, current_page, total_pages = await paginate(
        filter_cond="team_name ILIKE $1",
        page_size=page_size,
        page=page,
        filter_value=filter,
        table="attack_history",
        id=id,
        id_field="team_name",
    )
    attacks = [record_to_attack_result(record) for record in records]
    return attacks, current_page, total_pages


async def get_actions_after_id(id: str, limit: int = 10) -> list[ActionResult]:
    if conn is None:
        return []

    sql = """
    SELECT * FROM action_history
    WHERE start_time < (SELECT start_time FROM action_history WHERE id = $1)
    ORDER BY start_time DESC;
    LIMIT $2;
    """
    try:
        records = await conn.fetch(sql, id, limit)
        return [record_to_action_result(record) for record in records]
    except Exception as e:
        print(f"Error fetching actions after id {id}: {e}")
    return []


async def get_attacks_after_id(id: str, limit: int = 10) -> list[AttackResult]:
    if conn is None:
        return []

    sql = """
    SELECT * FROM attack_history
    WHERE start_time < (SELECT start_time FROM attack_history WHERE team_name = $1)
    ORDER BY start_time DESC;
    LIMIT $2;
    """
    try:
        records = await conn.fetch(sql, id, limit)
        return [record_to_attack_result(record) for record in records]
    except Exception as e:
        print(f"Error fetching attacks after id {id}: {e}")
    return []


async def get_initial_db_state() -> DBState:
    return DBState(
        actions=(await get_paginated_actions())[0],
        attacks=(await get_paginated_attacks())[0],
        boards=PROVISION_STATUS,
        stats=await get_db_stats(),
    )


async def get_logs_for_action(id: str) -> LogData:
    if conn is None:
        return LogData(buildLog="", testLog="")
    sql = "SELECT build_log, test_log FROM dev_logs WHERE action_id = $1;"
    try:
        record = await conn.fetchrow(sql, id)
        if record is None:
            return LogData(buildLog="", testLog="")
        return LogData(buildLog=record["build_log"], testLog=record["test_log"])
    except Exception as e:
        print(f"Error fetching logs for {id}: {e}")
        return LogData(buildLog="", testLog="")
