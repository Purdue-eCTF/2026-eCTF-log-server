from asyncio import Queue

from fastapi import Request

from .datatypes import (
    SSEActionInitialState,
    SSEActionResponse,
    SSEAttackInitialState,
    SSEAttackResponse,
    SSEDBResponse,
    SSEInitialStateResponse,
)
from .db import get_action_data, get_attack_data, get_initial_db_state

DB_QUEUE: dict[Request, Queue] = {}
ACTION_QUEUE: dict[str, dict[Request, Queue]] = {}
ATTACK_QUEUE: dict[str, dict[Request, Queue]] = {}


def push_db_message(message: SSEDBResponse):
    data = message.model_dump_json()
    for queue in DB_QUEUE.values():
        queue.put_nowait(data)


def push_action_message(message: SSEActionResponse, id: str):
    if id not in ACTION_QUEUE:
        return
    data = message.model_dump_json()
    for queue in ACTION_QUEUE[id].values():
        queue.put_nowait(data)


def push_attack_message(message: SSEAttackResponse, id: str):
    if id not in ATTACK_QUEUE:
        return
    data = message.model_dump_json()
    for queue in ATTACK_QUEUE[id].values():
        queue.put_nowait(data)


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


async def subscribe_action(request: Request, action_id: str):
    if action_id not in ACTION_QUEUE:
        ACTION_QUEUE[action_id] = {}
    queue = Queue()
    ACTION_QUEUE[action_id][request] = queue
    action_data = await get_action_data(action_id)
    if action_data is None:
        del ACTION_QUEUE[action_id][request]
        if len(ACTION_QUEUE[action_id]) == 0:
            del ACTION_QUEUE[action_id]
        return
    yield {"data": SSEActionInitialState(data=action_data).model_dump_json()}
    while True:
        if await request.is_disconnected():
            break

        message = await queue.get()
        # print(f"Sending SSE log message for {action_id}: {message}")
        yield {"data": message}

    del ACTION_QUEUE[action_id][request]
    if len(ACTION_QUEUE[action_id]) == 0:
        del ACTION_QUEUE[action_id]


async def subscribe_attack(request: Request, action_id: str):
    if action_id not in ATTACK_QUEUE:
        ATTACK_QUEUE[action_id] = {}
    queue = Queue()
    ATTACK_QUEUE[action_id][request] = queue
    attack_data = await get_attack_data(action_id)
    if attack_data is None:
        del ATTACK_QUEUE[action_id][request]
        if len(ATTACK_QUEUE[action_id]) == 0:
            del ATTACK_QUEUE[action_id]
        return
    yield {"data": SSEAttackInitialState(data=attack_data).model_dump_json()}
    while True:
        if await request.is_disconnected():
            break

        message = await queue.get()
        # print(f"Sending SSE attack log message for {action_id}: {message}")
        yield {"data": message}

    del ATTACK_QUEUE[action_id][request]
    if len(ATTACK_QUEUE[action_id]) == 0:
        del ATTACK_QUEUE[action_id]
