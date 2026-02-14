from typing import Literal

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


def append_logs(id: str, log: bytes, type: Literal["BUILD", "TEST"]):
    from .sse import push_log_message

    push_log_message(
        SSELogUpdateResponse(data=SSELogUpdateData(data=log, type=type)),
        id=id,
    )

    # TODO: push to db, add new line while adding to db


# TODO
def get_initial_db_state() -> DBState: ...
