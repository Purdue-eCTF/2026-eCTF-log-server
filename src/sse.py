from asyncio import Queue

from fastapi import Request

from .datatypes import (
    SSEDBReponse,
    SSEInitialStateResponse,
    SSELogInitialStateResponse,
    SSELogUpdateResponse,
)
from .db import get_initial_db_state, get_logs_for_job

DB_QUEUE: dict[Request, Queue] = {}
LOG_QUEUE: dict[str, dict[Request, Queue]] = {}


def push_db_message(message: SSEDBReponse):
    data = message.model_dump_json()
    for queue in DB_QUEUE.values():
        queue.put_nowait(data)


def push_log_message(message: SSELogUpdateResponse, id: str):
    if id not in LOG_QUEUE:
        return
    for queue in LOG_QUEUE[id].values():
        queue.put_nowait(message)


async def subscribe_db(request: Request):
    queue = Queue()
    DB_QUEUE[request] = queue

    yield {
        "data": SSEInitialStateResponse(
            data=await get_initial_db_state()
        ).model_dump_json()
    }
    while True:
        if await request.is_disconnected():
            break

        message = await queue.get()
        # print(f"Sending SSE message: {message}")
        yield {"data": message}

    del DB_QUEUE[request]


async def subscribe_logs(request: Request, id: str):
    if id not in LOG_QUEUE:
        LOG_QUEUE[id] = {}
    queue = Queue()
    LOG_QUEUE[id][request] = queue
    yield {
        "data": SSELogInitialStateResponse(
            data=await get_logs_for_job(id)
        ).model_dump_json()
    }
    while True:
        if await request.is_disconnected():
            break

        message = await queue.get()
        # print(f"Sending SSE log message for {id}: {message}")
        yield {"data": message}

    del LOG_QUEUE[id][request]
    if len(LOG_QUEUE[id]) == 0:
        del LOG_QUEUE[id]
