import json
import time
from typing import Literal

import asyncpg

from .config import DB_HOST, DB_NAME, DB_PASS, DB_PORT, DB_USER
from .datatypes import (
    ActionData,
    ActionResult,
    ActionStatus,
    ActionUpdate,
    AttackData,
    AttackResult,
    AttackUpdate,
    BoardQueueStatus,
    Commit,
    DBState,
    DBStats,
    SolveResult,
    SSEActionLogData,
    SSEActionUpdateLogs,
    SSEActionUpdateResponse,
    SSEAttackUpdateLog,
    SSEBoardUpdateResponse,
    SSEStatsUpdateResponse,
)

PROVISION_STATUS = BoardQueueStatus(boards=[], queue=[])


async def connect() -> asyncpg.Connection:
    return await asyncpg.connect(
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
        team=record["team_name"],
        start=record["start_time"],
        lastUpdate=record["last_update"],
    )


async def fetch_action(id: str) -> ActionResult | None:
    conn = await connect()
    record = await conn.fetchrow("SELECT * FROM action_history WHERE id = $1;", id)
    if record is None:
        return None

    return record_to_action_result(record)


async def commit_action(conn: asyncpg.Connection, action: ActionResult):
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
    conn = await connect()
    sql = """
    INSERT INTO attack_history (team_name, start_time, logs, last_update)
    VALUES ($1, $2, $3, $4)
    ON CONFLICT (team_name) DO UPDATE SET
        start_time = EXCLUDED.start_time,
        logs = EXCLUDED.logs,
        last_update = EXCLUDED.last_update;
    """
    try:
        await conn.execute(sql, attack.team, int(time.time()), "", int(time.time()))
        await push_stats_update()
    except Exception as e:
        print(f"Error updating attack status for team {attack.team}: {e}")


async def update_action_statuses(actions: list[ActionUpdate]):
    from .sse import push_db_message

    conn = await connect()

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
            # clear logs if exists
            try:
                await conn.execute(
                    "DELETE FROM dev_logs WHERE action_id = $1;", action.commit.runId
                )
            except Exception as e:
                print(f"Error clearing logs for {action.commit.runId}: {e}")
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
        await commit_action(conn, state)
        updates.append(state)
    push_db_message(SSEActionUpdateResponse(data=updates))
    await push_stats_update()


async def append_action_logs(id: str, log: bytes, type: Literal["BUILD", "TEST"]):
    from .sse import push_action_message

    conn = await connect()

    push_action_message(
        SSEActionUpdateLogs(data=SSEActionLogData(data=log, type=type)),
        id=id,
    )

    log_text = log.decode(errors="replace")
    column_name = "build_log" if type == "BUILD" else "test_log"

    sql = f"""
        INSERT INTO dev_logs (action_id, {column_name})
        VALUES ($1, $2)
        ON CONFLICT (action_id)
        DO UPDATE SET {column_name} = dev_logs.{column_name} || $2;
    """

    try:
        await conn.execute(sql, id, log_text)
    except Exception as e:
        print(f"Error appending logs for {id}: {e}")


async def append_attack_logs(id: str, log: bytes):
    from .sse import push_attack_message

    conn = await connect()

    push_attack_message(
        SSEAttackUpdateLog(data=log),
        id=id,
    )

    # TODO: push to db, add new line while adding to db
    log_text = log.decode(errors="replace")
    sql = """
        INSERT INTO attack_history (team_name, log, last_update)
        VALUES ($1, $2, $3)
        ON CONFLICT (team_name)
        DO UPDATE SET log = attack_history.log || $2, last_update = EXCLUDED.last_update;
    """

    try:
        await conn.execute(sql, id, log_text, int(time.time()))
    except Exception as e:
        print(f"Error appending logs for {id}: {e}")


async def get_db_stats() -> DBStats:
    return DBStats(
        totalActions=await get_num_actions(),
        totalAttacks=await get_num_attacks(),
    )


async def update_solve(update: SolveResult):
    conn = await connect()
    sql = """
    INSERT INTO solved_challenges (team_name, challenge_id, method, flag)
    VALUES ($1, $2, $3, $4)
    ON CONFLICT (team_name, challenge_id) DO UPDATE SET method = EXCLUDED.method, flag = EXCLUDED.flag;
    """
    try:
        await conn.execute(
            sql, update.team, update.challengeId, update.method, update.flag
        )
        await push_stats_update()
    except Exception as e:
        print(f"Error updating flag solve {update}: {e}")


async def get_num_attacks() -> int:
    conn = await connect()
    sql = "SELECT COUNT(*) FROM attack_history;"
    try:
        result = await conn.fetchval(sql)
        return result if result is not None else 0
    except Exception as e:
        print(f"Error fetching number of attacks: {e}")
        return 0


async def get_num_actions() -> int:
    conn = await connect()
    sql = "SELECT COUNT(*) FROM action_history;"
    try:
        result = await conn.fetchval(sql)
        return result if result is not None else 0
    except Exception as e:
        print(f"Error fetching number of actions: {e}")
        return 0


async def get_solves() -> list[SolveResult]:
    conn = await connect()
    sql = "SELECT team_name, challenge_id, method, flag FROM solved_challenges;"
    try:
        records = await conn.fetch(sql)
        return [
            SolveResult(
                team=record["team_name"],
                challengeId=record["challenge_id"],
                method=record["method"],
                flag=record["flag"],
            )
            for record in records
        ]
    except Exception as e:
        print(f"Error fetching solves: {e}")
        return []


async def paginate(
    filter_cond: str,
    page_size: int,
    page: int,
    filter_value: str | None,
    table: str,
    id_field: str,
    id: str | None = None,
) -> tuple[list[asyncpg.Record], int, int]:
    conn = await connect()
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
            LIMIT $1 OFFSET $2;
            """
            records = await conn.fetch(sql, page_size, (page - 1) * page_size)
            total_records = await conn.fetchval(f"SELECT COUNT(*) FROM {table};")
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
    conn = await connect()
    sql = """
    SELECT * FROM action_history
    WHERE start_time < (SELECT start_time FROM action_history WHERE id = $1)
    ORDER BY start_time DESC
    LIMIT $2;
    """
    try:
        records = await conn.fetch(sql, id, limit)
        return [record_to_action_result(record) for record in records]
    except Exception as e:
        print(f"Error fetching actions after id {id}: {e}")
    return []


async def get_attacks_after_id(id: str, limit: int = 10) -> list[AttackResult]:
    conn = await connect()
    sql = """
    SELECT * FROM attack_history
    WHERE start_time < (SELECT start_time FROM attack_history WHERE team_name = $1)
    ORDER BY start_time DESC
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
        solves=await get_solves(),
    )


async def get_action_data(id: str) -> ActionData:
    conn = await connect()
    sql = "SELECT build_log, test_log FROM dev_logs WHERE action_id = $1;"
    try:
        record = await conn.fetchrow(sql, id)
        if record is None:
            return ActionData(buildLog="", testLog="")
        return ActionData(buildLog=record["build_log"], testLog=record["test_log"])
    except Exception as e:
        print(f"Error fetching logs for {id}: {e}")
        return ActionData(buildLog="", testLog="")


async def get_attack_data(id: str) -> AttackData:
    conn = await connect()
    sql = "SELECT log FROM attack_logs WHERE attack_id = $1;"
    try:
        record = await conn.fetchrow(sql, id)
        if record is None:
            return AttackData(log="")
        return AttackData(log=record["log"])
    except Exception as e:
        print(f"Error fetching logs for {id}: {e}")
        return AttackData(log="")
